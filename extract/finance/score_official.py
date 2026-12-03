#!/usr/bin/env python3
"""Score Harbor extraction jobs against official cantonal datasets (LU LUSTAT GEFIS, AG Statistik Aargau, BE eBericht).

Usage:
    uv run --with openpyxl python3 extract/finance/score_official.py <job_dir> [official_dir]

Defaults `official_dir` to `$DATA_DIR/official`.
"""

import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from contextlib import suppress
from pathlib import Path


def load_lu_full(path: Path) -> dict[str, dict]:
    res: dict[tuple[int, int], float] = defaultdict(float)
    exp: dict[tuple[int, int], float] = defaultdict(float)
    rev: dict[tuple[int, int], float] = defaultdict(float)
    nat: dict[tuple[int, int, str], float] = defaultdict(float)
    fn: dict[tuple[int, int, str], float] = defaultdict(float)
    bal: dict[tuple[int, int, str], float] = defaultdict(float)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if not r["saldo"]:
                continue
            gnr = int(r["gnr"])
            y = int(r["jahr"])
            val = float(r["saldo"])
            part = r["erhebungsteil"]
            art = r["art_nr"]
            fkt = r["fkt_nr"]
            if art in ("9000", "9001"):
                res[(gnr, y)] += val
            if part == "Erfolgsrechnung":
                if art.startswith("3"):
                    exp[(gnr, y)] += val
                elif art.startswith("4"):
                    rev[(gnr, y)] += val
                if len(art) >= 2 and art[:2].isdigit():
                    nat[(gnr, y, f"n{art[:2]}")] += val
                if fkt and fkt[0].isdigit():
                    if art.startswith("3"):
                        fn[(gnr, y, f"f{fkt[0]}_exp")] += val
                        fn[(gnr, y, f"f{fkt[0]}_net")] += val
                    elif art.startswith("4"):
                        fn[(gnr, y, f"f{fkt[0]}_rev")] += val
                        fn[(gnr, y, f"f{fkt[0]}_net")] -= val
            elif part == "Bilanz":
                if art.startswith("10"):
                    bal[(gnr, y, "assets_financial")] += val
                    bal[(gnr, y, "balance_total")] += val
                elif art.startswith("14"):
                    bal[(gnr, y, "assets_admin")] += val
                    bal[(gnr, y, "balance_total")] += val
                elif art.startswith("20"):
                    bal[(gnr, y, "liabilities")] += val
                elif art.startswith("29"):
                    bal[(gnr, y, "equity")] += val
    return {
        "result": dict(res),
        "expense": dict(exp),
        "revenue": dict(rev),
        "nature": dict(nat),
        "function": dict(fn),
        "balance": dict(bal),
    }


def load_aargau(directory: Path) -> dict[tuple[int, int], float]:
    """{(bfs_id, year): result} from Statistik Aargau T11 sheets, in francs (incl. special funds)."""
    import openpyxl

    out: dict[tuple[int, int], float] = {}
    for path in sorted(directory.glob("*.xlsx")):
        sheet = openpyxl.load_workbook(path, read_only=True, data_only=True)["T11"]
        rows = list(sheet.iter_rows(values_only=True))
        m = re.search(r"\b(20\d\d)\b", str(rows[0][1]))
        if not m:
            continue
        year = int(m.group(1))
        header = next(i for i, r in enumerate(rows) if "Gemeinde" in r)
        column = next(
            j
            for j, c in enumerate(rows[header])
            if c and "gesamtergebniserfolgsrechnung" in re.sub(r"[\s-]", "", str(c)).lower()
        )
        for r in rows[header + 1 :]:
            name = str(r[2] or "")
            commune = isinstance(r[1], int) and not name.startswith(("Kanton", "Bezirk"))
            if commune and isinstance(r[column], (int, float)):
                out[(r[1], year)] = round(r[column] * 1000, 2)
    return out


def load_bern(path: Path) -> dict[tuple[int, int], float]:
    """{(bfs_id, year): result per inhabitant} from Bern eBericht workbook."""
    import openpyxl

    out: dict[tuple[int, int], float] = {}
    for sheet in openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets:
        m = re.search(r"(20\d\d)", sheet.title)
        if not m:
            continue
        year = int(m.group(1))
        for r in sheet.iter_rows(min_row=4, values_only=True):
            if isinstance(r[0], (int, float)) and isinstance(r[3], (int, float)):
                out[(int(r[0]), year)] = float(r[3])
    return out


def load_rows_by_task(job_dir: Path) -> dict[str, tuple[list[dict], dict]]:
    out = {}
    for td in sorted(job_dir.glob("*__*")):
        task_name = td.name.split("__")[0]
        cands = list(td.glob("**/rows.jsonl"))
        rows = []
        if cands:
            for ln in cands[0].read_text().splitlines():
                if ln.strip():
                    with suppress(json.JSONDecodeError):
                        rows.append(json.loads(ln))
        reward_f = td / "verifier" / "reward.json"
        reward = json.loads(reward_f.read_text()) if reward_f.exists() else {}
        out[task_name] = (rows, reward)
    return out


def classify(ours: float, off: float) -> str:
    if abs(ours - off) <= 1.5:
        return "exact"
    if abs(ours - off) <= max(500.0, 0.01 * abs(off)):
        return "within_1pct"
    if (
        ours
        and off
        and (ours > 0) != (off > 0)
        and abs(abs(ours) - abs(off)) <= max(1.5, 0.01 * abs(off))
    ):
        return "sign_flipped"
    for f in (1000.0, 0.001):
        if abs(ours * f - off) <= max(1.5, 0.005 * abs(off)):
            return "unit_off"
    return "differs"


def score_group(
    label: str,
    bfs: int,
    rows: list[dict],
    lu_acc: dict[str, dict],
    lu_bud: dict[str, dict],
    ag_acc: dict[tuple[int, int], float],
    be_acc: dict[tuple[int, int], float],
) -> None:
    by_yk: dict[tuple[int, str], list[dict]] = defaultdict(list)
    also_whole: dict[tuple[int, str], tuple[float, str]] = {}
    for r in rows:
        if "gap" in r or "fig" not in r:
            continue
        by_yk[(r["year"], r["kind"])].append(r)
        if r.get("scope", "total") in (None, "total"):
            for item in r.get("also") or []:
                if isinstance(item, list) and len(item) >= 3 and isinstance(item[2], (int, float)):
                    also_whole.setdefault((item[0], item[1]), (item[2], r.get("doc", "")))

    all_yk = sorted(set(by_yk) | set(also_whole))
    print(f"\n=== {label} (bfs={bfs}, {len(rows)} lines, {len(by_yk)} year-kinds) ===")
    verdicts: Counter = Counter()
    tot_ok = tot_bad = 0
    nat_ok = nat_bad = 0
    fn_ok = fn_bad = 0
    bal_ok = bal_bad = 0

    for y, k in all_yk:
        rlist = by_yk.get((y, k), [])
        whole = [
            r
            for r in rlist
            if r.get("scope", "total") in (None, "total") and "result" in r.get("fig", {})
        ]
        whole.sort(key=lambda r: (0 if r.get("own", True) else 1, -len(r.get("fig", {}))))
        if whole:
            best = whole[0]
            res_val = best["fig"]["result"][0]
            res_src = f"doc={best.get('doc')} own={best.get('own', True)}"
            res_lbl = best["fig"]["result"][3][:35]
        elif (y, k) in also_whole:
            res_val, adoc = also_whole[(y, k)]
            res_src = f"also({adoc})"
            res_lbl = "comparison column"
        else:
            best = rlist[0] if rlist else {}
            res_val = None
            res_src = f"doc={best.get('doc')}"
            res_lbl = ""

        if (bfs, y) in ag_acc and k == "accounts":
            off = ag_acc[(bfs, y)]
            if res_val is not None:
                v = classify(res_val, off)
                verdicts[("AG", k, v)] += 1
                mark = "OK" if v in ("exact", "within_1pct") else f"!! {v}"
                print(
                    f"  {y} {k:8s} [AG] {res_src:18s} ours={res_val:>12.2f} off={off:>12.2f}  {mark}  ({res_lbl})"
                )
            else:
                verdicts[("AG", k, "missing_whole")] += 1
                rg = best.get("fig", {}).get("result_general") if rlist else None
                print(
                    f"  {y} {k:8s} [AG] {res_src:18s} NO whole result (res_gen={rg[0] if rg else None}, off={off:.2f})"
                )

        if (bfs, y) in be_acc and k == "accounts" and res_val is not None:
            off_pc = be_acc[(bfs, y)]
            same_sign = (res_val > 0) == (off_pc > 0) or (res_val == 0 and off_pc == 0)
            v = "sign_ok" if same_sign else "sign_flipped"
            verdicts[("BE", k, v)] += 1
            print(
                f"  {y} {k:8s} [BE] {res_src:18s} ours={res_val:>12.2f} off/cap={off_pc:>8.1f}  {v}  ({res_lbl})"
            )

        lu = lu_acc if k == "accounts" else lu_bud
        if (bfs, y) in lu["result"]:
            off = lu["result"][(bfs, y)]
            if res_val is not None:
                v = classify(res_val, off)
                verdicts[("LU", k, v)] += 1
                mark = "OK" if v in ("exact", "within_1pct") else f"!! {v}"
                print(
                    f"  {y} {k:8s} [LU] {res_src:18s} ours={res_val:>12.2f} off={off:>12.2f}  {mark}  ({res_lbl})"
                )
            else:
                verdicts[("LU", k, "missing_result")] += 1
                print(f"  {y} {k:8s} [LU] {res_src:18s} NO result (off={off:.2f})")

            seen_keys: dict[str, float] = {}
            for r in rlist:
                if r.get("scope", "total") not in (None, "total"):
                    continue
                for fk, fv in r.get("fig", {}).items():
                    seen_keys.setdefault(fk, fv[0])
            for fk, val in seen_keys.items():
                if fk in ("expense", "revenue") and (bfs, y) in lu[fk]:
                    off_t = abs(lu[fk][(bfs, y)])
                    if abs(abs(val) - off_t) <= max(2.0, 0.002 * off_t):
                        tot_ok += 1
                    else:
                        tot_bad += 1
                elif fk.startswith("n") and len(fk) == 3 and fk[1:].isdigit():
                    off_n = abs(lu["nature"].get((bfs, y, fk), 0.0))
                    if abs(abs(val) - off_n) <= max(2.0, 0.002 * off_n):
                        nat_ok += 1
                    else:
                        nat_bad += 1
                elif fk.startswith("f") and ("_exp" in fk or "_rev" in fk or "_net" in fk):
                    off_f = lu["function"].get((bfs, y, fk), 0.0)
                    cmp_ok = (
                        abs(val - off_f) <= max(2.0, 0.002 * abs(off_f))
                        if "_net" in fk
                        else abs(abs(val) - abs(off_f)) <= max(2.0, 0.002 * abs(off_f))
                    )
                    if cmp_ok:
                        fn_ok += 1
                    else:
                        fn_bad += 1
                elif (
                    fk
                    in (
                        "assets_financial",
                        "assets_admin",
                        "balance_total",
                        "liabilities",
                        "equity",
                    )
                    and (bfs, y, fk) in lu["balance"]
                ):
                    off_b = abs(lu["balance"][(bfs, y, fk)])
                    if abs(abs(val) - off_b) <= max(2.0, 0.002 * off_b):
                        bal_ok += 1
                    else:
                        bal_bad += 1

    print(
        f"  Summary: verdicts={dict(verdicts)} | LU exp/rev={tot_ok}/{tot_ok + tot_bad} | "
        f"LU nature={nat_ok}/{nat_ok + nat_bad} | LU function={fn_ok}/{fn_ok + fn_bad} | "
        f"LU balance={bal_ok}/{bal_ok + bal_bad}"
    )


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    job_dir = Path(sys.argv[1])
    if len(sys.argv) >= 3:
        off_dir = Path(sys.argv[2])
    else:
        data_env = os.environ.get("DATA_DIR")
        if data_env:
            base = Path(data_env)
        else:
            from opencommune.config import settings

            base = settings.data_dir
        off_dir = base / "official"
        if not off_dir.is_dir() and (base / "legacy" / "official").is_dir():
            off_dir = base / "legacy" / "official"

    empty_lu = {
        "result": {},
        "expense": {},
        "revenue": {},
        "nature": {},
        "function": {},
        "balance": {},
    }
    lu_acc = load_lu_full(off_dir / "LU-jr.csv") if (off_dir / "LU-jr.csv").exists() else empty_lu
    lu_bud = load_lu_full(off_dir / "LU-bg.csv") if (off_dir / "LU-bg.csv").exists() else empty_lu
    ag_acc = load_aargau(off_dir / "AG") if (off_dir / "AG").is_dir() else {}
    be_acc = (
        load_bern(off_dir / "BE" / "rechnungsergebnis.xlsx")
        if (off_dir / "BE" / "rechnungsergebnis.xlsx").exists()
        else {}
    )
    tasks = load_rows_by_task(job_dir)

    split_groups: dict[int, list[dict]] = defaultdict(list)
    for tname, (rows, reward) in sorted(tasks.items()):
        bfs = int(tname.split("-")[0])
        if "-" in tname and not tname.endswith("-whole"):
            split_groups[bfs].extend(rows)
        score_group(
            f"{tname} (problems={reward.get('problems')}, figs={reward.get('figures')})",
            bfs,
            rows,
            lu_acc,
            lu_bud,
            ag_acc,
            be_acc,
        )

    for bfs, rows in sorted(split_groups.items()):
        score_group(f"{bfs}-SPLIT-MERGED", bfs, rows, lu_acc, lu_bud, ag_acc, be_acc)


if __name__ == "__main__":
    main()
