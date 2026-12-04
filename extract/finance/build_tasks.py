"""Build isolated Harbor finance extraction tasks (v4: pre-rendered upright text, zero search heuristics).

Usage:
    uv run python extract/finance/build_tasks.py \\
        <set name> <core|deep> [--split-above=30] [--max-years=8] [--span=5] [--overlap=1] \\
        [--canton=LU,AG] [--workers=6] [--skip-existing] [--out=DIR] [--suffix=STR] [<bfs id>...]

Reads paths from `opencommune.config` (with optional `SERVING_DB`, `RAW_DATA_DIR`, `TEXT_DB` overrides).
For each task, pre-renders every page of each PDF into `/workspace/text/<id>.txt`
(upright column-preserving layout for text pages, formatted OCR text from `text.db` when
available for scanned/garbled pages, embedded PDF bookmarks at top, zero truncation,
zero keyword filtering) and bind-mounts ONLY that task's PDFs read-only via hardlinks.
Tasks are always written outside git (default: `<RAW_DATA_DIR>/../runs/harbor-finance/tasks/<set name>`,
so hardlinks stay on the same filesystem as the raw PDFs and never touch DATA_DIR).
"""

import hashlib
import html
import json
import multiprocessing
import os
import re
import shutil
import sqlite3
import statistics
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

import pymupdf

HERE = Path(__file__).parent

CORE = [
    "expense",
    "revenue",
    "result",
    "result_general",
    "invest_out",
    "invest_in",
    "invest_net",
    "self_financing",
    "financing_result",
    "tax_rate",
]
# The stages of an HRM2 income statement, named by content: "operating" and "operativ" are false
# friends across the languages (German "Operatives Ergebnis" is stages 1 + 2, Italian "Risultato
# operativo" stage 1).
STAGED = ["stage_activity", "stage_finance", "stage_ordinary", "stage_extraordinary"]
NATURE = [f"n{n}" for n in range(30, 50)]
FUNCTIONS = [f"f{n}_{side}" for n in range(10) for side in ("exp", "rev", "net")]
BALANCE = [
    "assets_financial",
    "assets_admin",
    "balance_total",
    "liabilities",
    "equity",
    "net_debt",
]
KEYS = {
    "core": CORE,
    "deep": CORE + STAGED + NATURE + FUNCTIONS + BALANCE,
}

IMAGE = os.environ.get("FIN_IMAGE", "tractanda-fin:13")

TASK_TOML = """version = "1.0"
artifacts = [{{ source = "/workspace" }}]

[metadata]
benchmark = "tractanda-financials-v4"
bfs_id = {bfs}
commune = "{name}"
canton = "{canton}"
variant = "{variant}"
documents = {documents}

[environment]
workdir = "/workspace"
build_timeout_sec = 900.0
cpus = 2
memory_mb = 4096
# The agent reaches the model API only.
network_mode = "allowlist"
allowed_hosts = [{hosts}]

[agent]
timeout_sec = 3600.0

[verifier]
timeout_sec = 600.0
"""

COMPOSE = """# ONLY this task's PDFs (hardlinked read-only). Never exposes other communes.
services:
  main:
    volumes:
      - type: bind
        source: "{task_raw}"
        target: /data/raw
        read_only: true
"""


def resolve_paths() -> tuple[Path, Path, Path | None]:
    """Resolve (serving_db, raw_dir, text_db) from env overrides or opencommune.config."""
    from opencommune.config import settings

    serving_env = os.environ.get("SERVING_DB")
    raw_env = os.environ.get("RAW_DATA_DIR")
    text_env = os.environ.get("TEXT_DB")
    serving_db = Path(serving_env) if serving_env else settings.serving_db
    raw_dir = Path(raw_env) if raw_env else settings.raw_dir
    if text_env == "":
        text_db: Path | None = None
    else:
        cand = Path(text_env) if text_env else settings.text_db
        text_db = cand if cand.exists() else None
    return serving_db, raw_dir, text_db


class _HtmlTableRenderer(HTMLParser):
    """Turn PaddleOCR HTML tables into compact, column-separated plain text lines."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []
        self._buf: list[str] = []
        self._in_table = False
        self._in_cell = False
        self._row: list[str] = []
        self._cell: list[str] = []

    def _flush_buf(self) -> None:
        text = "".join(self._buf).strip()
        self._buf.clear()
        if text:
            self.lines.extend(ln.rstrip() for ln in text.splitlines())

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "table":
            self._flush_buf()
            self._in_table = True
        elif t == "tr" and self._in_table:
            self._row = []
        elif t in ("td", "th") and self._in_table:
            self._in_cell = True
            self._cell = []
        elif t == "br":
            (self._cell if self._in_cell else self._buf).append(" " if self._in_cell else "\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._in_cell:
            self._row.append(" ".join("".join(self._cell).split()))
            self._in_cell = False
        elif t == "tr" and self._in_table:
            if any(self._row):
                self.lines.append("  |  ".join(self._row).rstrip())
            self._row = []
        elif t == "table" and self._in_table:
            self._in_table = False

    def handle_data(self, data: str) -> None:
        (self._cell if self._in_cell else self._buf).append(data)

    def render(self) -> str:
        self._flush_buf()
        return "\n".join(self.lines).strip()


def format_ocr_text(raw: str) -> str:
    """Strip verbose HTML table markup from OCR output while preserving row/column layout."""
    if "<table" not in raw.lower():
        return html.unescape(raw).strip()
    parser = _HtmlTableRenderer()
    parser.feed(raw)
    parser.close()
    return parser.render()


def load_ocr_pages(
    text_db: sqlite3.Connection | None, shas: list[str]
) -> dict[str, dict[int, str]]:
    """Return {sha256: {page: ocr_text}} from text.db, newest OCR run winning per page."""
    if text_db is None or not shas:
        return {}
    out: dict[str, dict[int, str]] = {}
    marks = ",".join("?" * len(shas))
    rows = text_db.execute(
        f"""select p.sha256, p.page, p.text
            from pages p join runs r on r.name = p.run
            where r.kind = 'ocr' and p.status = 'ok' and p.text is not null
              and p.sha256 in ({marks})
            order by r.created asc""",
        shas,
    ).fetchall()
    for sha, page, text in rows:
        formatted = format_ocr_text(text)
        if formatted:
            out.setdefault(sha, {})[page] = formatted
    return out


def page_status(page: pymupdf.Page) -> str:
    from opencommune.scope import garbled

    raw = page.get_text()
    text = "".join(raw.split())
    if len(text) < 80:
        return "sparse"
    bad = sum(1 for ch in text if ord(ch) < 32 or ch == "\ufffd" or "\ue000" <= ch <= "\uf8ff")
    return "garbled" if bad > 0.15 * len(text) or garbled(raw) else "text"


def dominant_direction(page: pymupdf.Page) -> tuple[int, int]:
    weight: Counter[tuple[int, int]] = Counter()
    for block in page.get_text("dict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for line in block.get("lines", []):
            key = (round(line["dir"][0]), round(line["dir"][1]))
            weight[key] += sum(len(s["text"]) for s in line["spans"])
    return weight.most_common(1)[0][0] if weight else (1, 0)


def layout_page(page: pymupdf.Page) -> list[str]:
    """Upright column-preserving plain text for one PDF page."""
    c, s = dominant_direction(page)
    words = []
    for x0, y0, x1, y1, text, *_ in page.get_text("words"):
        xs = (c * x0 + s * y0, c * x1 + s * y1)
        ys = (-s * x0 + c * y0, -s * x1 + c * y1)
        words.append((min(xs), max(xs), (ys[0] + ys[1]) / 2, abs(ys[1] - ys[0]), text))
    if not words:
        return []
    height = statistics.median(w[3] for w in words) or 8
    words.sort(key=lambda w: w[2])
    rows, row, level = [], [], None
    for w in words:
        if level is not None and w[2] - level > 0.6 * height:
            rows.append(sorted(row))
            row = []
        row.append(w)
        level = w[2] if len(row) == 1 else (level * (len(row) - 1) + w[2]) / len(row)
    rows.append(sorted(row))
    widths = [(w[1] - w[0]) / len(w[4]) for r in rows for w in r if w[4]]
    cw = min(max(statistics.median(widths), 2.5), 9)
    left = min(w[0] for r in rows for w in r)
    out = []
    for r in rows:
        line = ""
        for x0, _, _, _, text in r:
            col = max(int((x0 - left) / cw), len(line) + 1 if line else 0)
            line = line.ljust(col) + text
        out.append(line)
    width = max(map(len, out))
    grid = [line.ljust(width) for line in out]
    keep, run = [], 0
    for j in range(width):
        run = run + 1 if all(line[j] == " " for line in grid) else 0
        keep.append(run <= 2)
    return ["".join(ch for ch, k in zip(line, keep, strict=True) if k).rstrip() for line in grid]


def render_pdf_text(
    pdf_path: Path, doc_id: str, out_path: Path, ocr_pages: dict[int, str] | None = None
) -> tuple[int, int, int]:
    """Dump every page of pdf_path to out_path; return (text_pages, ocr_pages, raw_scan_pages)."""
    doc = pymupdf.open(pdf_path)
    parts: list[str] = []
    bm = doc.get_toc()
    if bm:
        parts.append("=== BOOKMARKS ===")
        for lvl, title, pg in bm:
            parts.append(f"p{pg}\t{'  ' * max(0, lvl - 1)}{title.strip()}")
        parts.append("")
    text_n = ocr_n = scan_n = 0
    for n, page in enumerate(doc, 1):
        st = page_status(page)
        if st == "text":
            text_n += 1
            parts.append(f"=== PAGE {n} ===")
            parts.extend(layout_page(page))
        elif ocr_pages and n in ocr_pages:
            ocr_n += 1
            parts.append(
                f"=== PAGE {n} === [ocr: verify dense/ambiguous tables with `pdf-png {doc_id} {n}`]"
            )
            parts.append(ocr_pages[n])
        else:
            scan_n += 1
            parts.append(f"=== PAGE {n} === [{st}: inspect with `pdf-png {doc_id} {n}`]")
            if st == "sparse":
                extra = layout_page(page)
                if extra:
                    parts.extend(extra)
    doc.close()
    out_path.write_text("\n".join(parts) + "\n")
    return text_n, ocr_n, scan_n


def doc_years(doc: dict) -> list[int]:
    return sorted({int(y) for y in re.findall(r"(?:19|20)\d\d", doc["years"] or "")})


def documents(db: sqlite3.Connection, raw_dir: Path, bfs: int) -> list[dict]:
    rows = db.execute(
        """select d.sha256, d.title, d.years, d.page_count, x.type, x.first_page, x.last_page
           from documents d join document_communes dc on dc.sha256 = d.sha256
           join sections x on x.sha256 = d.sha256
           where dc.bfs_id = ? and x.type in ('budget', 'accounts')
             and coalesce(dc.source_url, '') not like ?
           order by d.sha256, x.position""",
        (bfs, os.environ.get("EXCLUDE_URL_LIKE", "<none>")),
    ).fetchall()
    docs: dict[str, dict] = {}
    for sha, title, years, pages, kind, first, last in rows:
        if not (raw_dir / f"{sha}.pdf").exists():
            continue
        d = docs.setdefault(
            sha,
            {
                "sha256": sha,
                "title": title or "",
                "years": years or "",
                "pages": pages,
                "sections": {},
            },
        )
        d["sections"].setdefault(kind, []).append([first, last])
    ordered = sorted(
        docs.values(),
        key=lambda d: (
            min(re.findall(r"\d{4}", d["years"]) or ["9999"]),
            sorted(d["sections"])[0],
            d["sha256"],
        ),
    )
    for n, d in enumerate(ordered, 1):
        d["id"] = f"d{n:02d}"
    return ordered


def partition(
    docs: list[dict], split_above: int, max_years: int, span: int, overlap: int
) -> dict[str, list[dict]]:
    """Split if len(docs) > split_above or distinct years > max_years, into windows of `span`
    years. A window also holds the documents of `overlap` years on each side, as context only: it
    extracts its own years (`.meta/years.json`), so each year is read by one task, and the
    comparison columns of the next year's documents can still fill a year at the window's edge."""
    all_years = sorted({y for d in docs for y in doc_years(d)})
    need_split = (split_above and len(docs) > split_above) or (
        max_years and len(all_years) > max_years
    )
    if not need_split or not all_years:
        return {"": docs}
    lo, hi = all_years[0], all_years[-1]
    starts = list(range((lo // span) * span, hi + 1, span))
    groups: dict[str, list[dict]] = {}
    undated = [d for d in docs if not doc_years(d)]
    for i, s in enumerate(starts):
        e = s + span - 1
        w_lo = s - overlap if i > 0 else s
        w_hi = e + overlap if i < len(starts) - 1 else e
        bucket = [d for d in docs if any(w_lo <= y <= w_hi for y in doc_years(d))]
        if i == len(starts) - 1 and undated:
            bucket = bucket + undated
        if bucket:
            renumbered = []
            for n, d in enumerate(bucket, 1):
                c = dict(d)
                c["id"] = f"d{n:02d}"
                renumbered.append(c)
            groups[f"-{s}_{e}"] = renumbered
    return groups


def canton_bfs_ids(db: sqlite3.Connection, cantons: list[str]) -> list[int]:
    """Return sorted BFS IDs in the given cantons that have at least one budget/accounts section."""
    codes = sorted({c.strip().upper() for c in cantons if c.strip()})
    if not codes:
        return []
    marks = ",".join("?" * len(codes))
    rows = db.execute(
        f"""select distinct c.bfs_id
            from communes c
            join document_communes dc on dc.bfs_id = c.bfs_id
            join sections x on x.sha256 = dc.sha256
            where c.canton in ({marks}) and x.type in ('budget', 'accounts')
            order by c.bfs_id""",
        codes,
    ).fetchall()
    return [int(r[0]) for r in rows]


def build_commune(cfg: dict) -> list[str]:
    """Build all task windows for one commune; safe to invoke inside a worker process."""
    bfs: int = cfg["bfs"]
    serving_db = Path(cfg["serving_db"])
    raw_dir = Path(cfg["raw_dir"])
    text_db_path = Path(cfg["text_db"]) if cfg["text_db"] else None
    tasks_root = Path(cfg["tasks_root"])
    name: str = cfg["name"]
    variant: str = cfg["variant"]
    split_above: int = cfg["split_above"]
    max_years: int = cfg["max_years"]
    span: int = cfg["span"]
    overlap: int = cfg["overlap"]
    extra_suffix: str = cfg["extra_suffix"]
    skip_existing: bool = cfg["skip_existing"]
    instruction: str = cfg["instruction"]
    keys_text: str = cfg["keys_text"]
    hosts: str = cfg["hosts"]
    run_meta: str = cfg["run_meta"]

    db = sqlite3.connect(f"file:{serving_db}?mode=ro", uri=True)
    text_db = sqlite3.connect(f"file:{text_db_path}?mode=ro", uri=True) if text_db_path else None
    lines: list[str] = []
    try:
        commune, canton = db.execute(
            "select name, canton from communes where bfs_id = ?", (bfs,)
        ).fetchone()
        all_docs = documents(db, raw_dir, bfs)
        if not all_docs:
            return lines
        ocr_by_sha = load_ocr_pages(text_db, [d["sha256"] for d in all_docs])
        for suffix, docs in sorted(
            partition(all_docs, split_above, max_years, span, overlap).items()
        ):
            full_suffix = suffix or extra_suffix
            task = tasks_root / name / f"{bfs}{full_suffix}"
            if task.exists():
                if skip_existing:
                    lines.append(
                        f"{bfs}{full_suffix:12s} {commune:22s} ({canton}) skipped (exists)"
                    )
                    continue
                shutil.rmtree(task)
            ws = task / "environment/workspace"
            (ws / ".meta").mkdir(parents=True)
            (ws / "text").mkdir(parents=True)
            task_raw = task / "environment/raw"
            task_raw.mkdir(parents=True)
            (task / "tests").mkdir()

            tsv = ["id\tyears\tkind\tpages\ttext_pages\tocr_pages\tscan_pages\ttitle"]
            total_bytes = 0
            for d in docs:
                src = raw_dir / f"{d['sha256']}.pdf"
                dst = task_raw / f"{d['sha256']}.pdf"
                if not dst.exists():
                    os.link(src, dst)
                txt_path = ws / "text" / f"{d['id']}.txt"
                tn, on, sn = render_pdf_text(src, d["id"], txt_path, ocr_by_sha.get(d["sha256"]))
                total_bytes += txt_path.stat().st_size
                kinds = ",".join(
                    f"{k[0].upper()}{a}-{b}" for k, spans in d["sections"].items() for a, b in spans
                )
                tsv.append(
                    f"{d['id']}\t{d['years'] or '?'}\t{kinds}\t{d['pages']}\t{tn}\t{on}\t{sn}\t{d['title'][:80]}"
                )

            (ws / "docs.tsv").write_text("\n".join(tsv) + "\n")
            (ws / ".meta/docs.json").write_text(json.dumps(docs, ensure_ascii=False))
            (ws / ".meta/keys.json").write_text(json.dumps(KEYS[variant]))
            (ws / ".meta/run.json").write_text(run_meta)
            window = re.fullmatch(r"-(\d{4})_(\d{4})", suffix)
            years_note = ""
            if window:
                first, last = int(window.group(1)), int(window.group(2))
                (ws / ".meta/years.json").write_text(json.dumps({"from": first, "to": last}))
                years_note = (
                    f"\n\nThis task covers the years {first} to {last}. The documents of the "
                    "neighbouring years are here as context only (comparison columns, checks): "
                    f"write rows and gaps for {first} to {last} only; other tasks cover the other years."
                )
            (task / "task.toml").write_text(
                TASK_TOML.format(
                    bfs=bfs,
                    name=commune + full_suffix,
                    canton=canton,
                    variant=variant,
                    documents=len(docs),
                    hosts=hosts,
                )
            )
            (task / "instruction.md").write_text(
                instruction.replace("{commune}", f"{commune} ({canton})")
                .replace("{years}", years_note)
                .replace("{keys}", keys_text)
            )
            (task / "environment/Dockerfile").write_text(
                f"FROM {IMAGE}\nCOPY workspace/ /workspace/\nWORKDIR /workspace\n"
            )
            (task / "environment/docker-compose.yaml").write_text(
                COMPOSE.format(task_raw=task_raw.resolve())
            )
            test = task / "tests/test.sh"
            test.write_text(
                "#!/bin/bash\nset -euo pipefail\nmkdir -p /logs/verifier\ncheck-rows --json /logs/verifier\n"
            )
            test.chmod(0o755)
            lines.append(
                f"{bfs}{full_suffix:12s} {commune:22s} ({canton}) {len(docs):3d} docs, {total_bytes / 1024:.0f} KB text"
            )
    finally:
        db.close()
        if text_db is not None:
            text_db.close()
    return lines


def main() -> None:
    args = sys.argv[1:]
    if len(args) < 3:
        sys.exit(__doc__)
    name, variant, *rest = args
    if variant not in KEYS:
        sys.exit(f"unknown variant {variant!r}; expected one of {', '.join(KEYS)}")
    split_above, max_years, span, overlap, extra_suffix = 30, 8, 5, 1, ""
    workers, skip_existing = 1, False
    cantons: list[str] = []
    out_dir: Path | None = None
    ids: list[int] = []
    for a in rest:
        if a.startswith("--split-above="):
            split_above = int(a.split("=", 1)[1])
        elif a.startswith("--max-years="):
            max_years = int(a.split("=", 1)[1])
        elif a.startswith("--span="):
            span = int(a.split("=", 1)[1])
        elif a.startswith("--overlap="):
            overlap = int(a.split("=", 1)[1])
        elif a.startswith("--suffix="):
            extra_suffix = a.split("=", 1)[1]
        elif a.startswith("--out="):
            out_dir = Path(a.split("=", 1)[1])
        elif a.startswith("--canton="):
            cantons.extend(a.split("=", 1)[1].split(","))
        elif a.startswith("--workers="):
            workers = max(1, int(a.split("=", 1)[1]))
        elif a == "--skip-existing":
            skip_existing = True
        else:
            ids.append(int(a))

    serving_db, raw_dir, text_db_path = resolve_paths()
    tasks_root = out_dir or (raw_dir.resolve().parent / "runs" / "harbor-finance" / "tasks")
    if cantons:
        db = sqlite3.connect(f"file:{serving_db}?mode=ro", uri=True)
        try:
            ids.extend(canton_bfs_ids(db, cantons))
        finally:
            db.close()
    ids = list(dict.fromkeys(ids))
    if not ids:
        sys.exit("no communes selected; pass BFS IDs or --canton=...")

    instruction = (HERE / "instruction.md").read_text()
    keys_text = (HERE / f"keys-{variant}.md").read_text()
    # The prompt version names what the agent was given and checked against: the instruction, the
    # keys and the checker. The import keys every figure by it, as classification keys answers.
    from opencommune.release import code_commit

    checker = (HERE / "image/check_rows.py").read_bytes()
    digest = hashlib.sha256(instruction.encode() + keys_text.encode() + checker).hexdigest()
    run_meta = json.dumps(
        {
            "prompt_version": f"finance-{variant}-{digest[:12]}",
            "git_commit": code_commit(),
            "image": IMAGE,
            "variant": variant,
        }
    )
    hosts = ", ".join(
        f'"{h}"' for h in os.environ.get("ALLOWED_HOSTS", "api.anthropic.com").split(",")
    )
    jobs = [
        {
            "bfs": bfs,
            "serving_db": str(serving_db),
            "raw_dir": str(raw_dir),
            "text_db": str(text_db_path) if text_db_path else None,
            "tasks_root": str(tasks_root),
            "name": name,
            "variant": variant,
            "split_above": split_above,
            "max_years": max_years,
            "span": span,
            "overlap": overlap,
            "extra_suffix": extra_suffix,
            "skip_existing": skip_existing,
            "instruction": instruction,
            "keys_text": keys_text,
            "hosts": hosts,
            "run_meta": run_meta,
        }
        for bfs in ids
    ]

    if workers > 1 and len(jobs) > 1:
        ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=workers, mp_context=ctx) as pool:
            for lines in pool.map(build_commune, jobs):
                for line in lines:
                    print(line, flush=True)
    else:
        for job in jobs:
            for line in build_commune(job):
                print(line, flush=True)


if __name__ == "__main__":
    main()
