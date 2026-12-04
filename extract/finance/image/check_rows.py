#!/usr/bin/env python3
"""Deterministic validator for /workspace/rows.jsonl: schema, verbatim grounding, accounting identities, coverage.

Usage:
  check-rows [--json OUT_DIR]
"""

import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pymupdf

HOME = Path(os.environ.get("EXTRACT_HOME", "/workspace"))
RAW = Path(os.environ.get("EXTRACT_RAW", "/data/raw"))
ROWS = HOME / "rows.jsonl"
GAPS = ("no_summary", "unreadable", "other_entity", "not_financial")

# Words that name one stage of an HRM2 income statement (lower case, without accents). German
# "operativ" and French "operationnel" are stages 1 + 2; Italian "operativo" is stage 1.
STAGE_1 = (
    "betrieblicher tatigkeit",
    "betriebliche tatigkeit",
    "betriebliches ergebnis",
    "activite d'exploitation",
    "resultat d'exploitation",
    "risultato operativo",
    "attivita operativa",
)
STAGE_12 = ("operatives ergebnis", "resultat operationnel", "risultato ordinario")
# The cash-flow statement, which is not where self-financing is printed.
CASH_FLOW = ("geldfluss", "flux de tresorerie", "flussi di liquidita", "flusso di liquidita")
# Results, whose printed sign depends on the table's convention, declared in `sign`.
RESULTS = (
    "result",
    "result_general",
    "stage_activity",
    "stage_finance",
    "stage_ordinary",
    "stage_extraordinary",
)
SIGNS = ("as_printed", "inverted", "by_label")
VERSIONS = ("proposed", "adopted", "supplementary")
# Printed words that announce an inverted convention: a surplus written with a minus.
INVERTED = re.compile(
    r"[-–]\s*(gewinn|ertrag|excedent de (revenus|produits)|avanzo)"
    r"|\+\s*(verlust|aufwand|excedent de charges|disavanzo)"
)
# The detail tables of deep mode, which a year needs as figures or declared `absent`.
DETAIL = ("nature", "function", "balance", "stages")
BALANCE_KEYS = (
    "assets_financial",
    "assets_admin",
    "balance_total",
    "liabilities",
    "equity",
    "net_debt",
)


def clean(s: str) -> str:
    """Normalize apostrophes and whitespace for verbatim comparison."""
    s = re.sub(r"[\u2019\u2018`\u00b4\u02bc]", "'", s)
    return re.sub(
        r"\s+", " ", s.replace("\u00a0", " ").replace("\u202f", " ").replace("\u2009", " ")
    ).strip()


def parse_number(printed: str, *, allow_percent: bool = False) -> Decimal | None:
    """Parse an unambiguous Swiss/DE/FR/IT printed number, preserving its printed sign.

    Returns None for ambiguous separators (e.g. 1,234) or strings with stray text/digits.
    """
    text = clean(str(printed)).replace("\u2212", "-").replace("\u2013", "-")
    if allow_percent and text.endswith("%"):
        text = text[:-1].strip()
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()
    if re.search(r"\d\.-{1,2}$", text):
        text = re.sub(r"\.-{1,2}$", ".00", text)
    elif text.endswith("-") and not text.startswith(("+", "-")):
        negative = True
        text = text[:-1].strip()
    if text.startswith("+"):
        text = text[1:].strip()
    elif text.startswith("-"):
        if negative:
            return None
        negative = True
        text = text[1:].strip()

    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        norm = text
    elif re.fullmatch(r"\d+,\d{1,2}", text):
        norm = text.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:[' ]\d{3})+(?:\.\d+|,\d{1,2})?", text):
        norm = text.replace("'", "").replace(" ", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:,\d{3})+\.\d+", text) or re.fullmatch(
        r"\d{1,3}(?:,\d{3}){2,}", text
    ):
        norm = text.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d{1,2}", text):
        norm = text.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3}){2,}", text):
        norm = text.replace(".", "")
    else:
        return None

    try:
        value = Decimal(norm)
        return -abs(value) if negative else value
    except InvalidOperation:
        return None


# A copy of opencommune.scope.garbled, which this image cannot import; a test keeps them the same.
_CIPHER = frozenset('!"#$&+;<>?@[\\]^{}~')
_VOWELS = frozenset("aeiouyäöüéèàêâîôûAEIOUYÄÖÜÉÈÀÊÂÎÔÛ")


def garbled(text: str | None) -> bool:
    """Whether a text layer with at least 200 non-space characters is not text."""
    s = "".join((text or "").split())
    if len(s) < 200:
        return False
    odd = sum(ord(c) < 32 or c == "\ufffd" or "\ue000" <= c <= "\uf8ff" for c in s)
    if odd > 0.15 * len(s) or sum(c in _CIPHER for c in s) > 0.05 * len(s):
        return True
    letters = [c for c in s if c.isalpha()]
    vowels = sum(c in _VOWELS for c in letters)
    return len(letters) >= 100 and vowels < 0.22 * len(letters)


def page_status(page: pymupdf.Page) -> str:
    raw = page.get_text()
    text = "".join(raw.split())
    if len(text) < 80:
        return "sparse"
    bad = sum(1 for ch in text if ord(ch) < 32 or ch == "\ufffd" or "\ue000" <= ch <= "\uf8ff")
    return "garbled" if bad > 0.15 * len(text) or garbled(raw) else "text"


def load_text_pages(ident: str) -> dict[int, list[str]]:
    """Load pre-rendered /workspace/text/<id>.txt split by === PAGE N === markers."""
    path = HOME / "text" / f"{ident}.txt"
    if not path.exists():
        return {}
    pages: dict[int, list[str]] = {}
    cur: int | None = None
    for line in path.read_text().splitlines():
        m = re.match(r"^=== PAGE (\d+) ===", line)
        if m:
            cur = int(m.group(1))
            pages[cur] = []
        elif cur is not None:
            pages[cur].append(clean(line))
    return pages


def ground(
    doc: pymupdf.Document,
    text_pages: dict[int, list[str]],
    cache: dict,
    page_no: int,
    printed: str,
    label: str,
) -> str:
    """Return how a figure appears on its cited page: line | page | number | image | none."""
    if not isinstance(page_no, int) or not 1 <= page_no <= len(doc):
        return "none"
    if page_no not in cache:
        page = doc[page_no - 1]
        rows = text_pages.get(page_no) or [clean(ln) for ln in page.get_text().splitlines()]
        cache[page_no] = (page_status(page), clean(page.get_text()), rows)
    state, raw_text, rows = cache[page_no]
    want = clean(str(printed))
    tag = clean(str(label)).casefold()[:25]
    joined = " ".join(rows)
    if not want or (want not in raw_text and want not in joined):
        return "image" if state != "text" else "none"
    if not tag:
        return "number"
    for i, row in enumerate(rows):
        if want in row and any(tag in r.casefold() for r in rows[max(i - 1, 0) : i + 2]):
            return "line"
    return "page" if tag in raw_text.casefold() or tag in joined.casefold() else "number"


def plain(s: str) -> str:
    """Lower case without accents, for matching printed row labels."""
    s = unicodedata.normalize("NFKD", clean(s).casefold())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def misnamed(key: str, label: str) -> str | None:
    """Why a printed row label cannot belong to `key`, if it names another line."""
    words = plain(label)
    stage_1 = any(w in words for w in STAGE_1)
    stage_12 = any(w in words for w in STAGE_12)
    if key == "stage_activity" and stage_12 and not stage_1:
        return f"label {label!r} is stages 1 + 2 (Operatives Ergebnis / Résultat opérationnel / Risultato ordinario): use stage_ordinary"
    if key == "stage_ordinary" and stage_1 and not stage_12:
        return f"label {label!r} is stage 1 (Ergebnis aus betrieblicher Tätigkeit / Résultat d'exploitation / Risultato operativo): use stage_activity"
    if key == "self_financing" and any(w in words for w in CASH_FLOW):
        return f"label {label!r} is from the cash-flow statement; self_financing is the Selbstfinanzierung / autofinancement / autofinanziamento of the financing statement"
    return None


def table_of(key: str) -> str | None:
    """The deep-mode detail table a key belongs to, if any."""
    if re.fullmatch(r"n\d\d", key):
        return "nature"
    if re.fullmatch(r"f\d_(exp|rev|net)", key):
        return "function"
    if key in BALANCE_KEYS:
        return "balance"
    if key.startswith("stage_"):
        return "stages"
    return None


def squash(s: str) -> str:
    return re.sub(r"\s+", "", plain(s))


def printed_near(doc, text_pages: dict, cache: dict, page_no: int, text: str) -> bool | None:
    """Whether `text` is printed on page_no or the two pages before it; None when none of those
    pages has a text layer or OCR text (a scan read from the image)."""
    want = squash(text)
    readable = False
    for p in range(page_no, max(page_no - 2, 1) - 1, -1):
        if not 1 <= p <= len(doc):
            continue
        ground(doc, text_pages, cache, p, "", "")  # fills the cache for page p
        state, raw_text, rows = cache[p]
        readable = readable or state == "text" or bool(text_pages.get(p))
        if want in squash(raw_text) or want in squash(" ".join(rows)):
            return True
    return False if readable else None


def same_figure(a: float, b: float, unit: int = 1) -> bool:
    """Whether two readings are one figure printed with different precision: equal to the franc,
    within the coarser unit, or one of them in whole thousands."""
    d = abs(a - b)
    if d <= 1 or d < unit:
        return True
    return d < 1000 and (abs(a) % 1000 == 0 or abs(b) % 1000 == 0)


def near(a: float, b: float, unit: int = 1) -> bool:
    return abs(a - b) <= max(1.0 * unit, 0.0005 * max(abs(a), abs(b)))


def check(as_json: str | None = None) -> int:
    docs = json.loads((HOME / ".meta/docs.json").read_text())
    keys = set(json.loads((HOME / ".meta/keys.json").read_text()))
    listed = {d["id"]: d for d in docs}
    # A task of a split commune extracts its own years only; the other documents are context.
    span_file = HOME / ".meta/years.json"
    own_span = json.loads(span_file.read_text()) if span_file.exists() else None

    def in_span(year: int) -> bool:
        return own_span is None or own_span["from"] <= year <= own_span["to"]

    expected: dict[tuple[int, str], list[str]] = {}
    multi_year: list[tuple[str, list[int], list[str]]] = []
    for d in docs:
        years = sorted({int(y) for y in re.findall(r"(?:19|20)\d\d", d["years"] or "")})
        years = [y for y in years if in_span(y)]
        if len(years) == 1:
            for kind in d["sections"]:
                expected.setdefault((years[0], kind), []).append(d["id"])
        elif len(years) > 1:
            multi_year.append((d["id"], years, list(d["sections"])))

    problems: list[str] = []
    warnings: list[str] = []
    rows: list[tuple[int, dict]] = []
    gaps: list[dict] = []

    if not ROWS.exists():
        problems.append("no rows.jsonl")
    else:
        for n, line in enumerate(ROWS.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as e:
                problems.append(f"line {n}: invalid JSON ({e.msg})")
                continue
            if not isinstance(item.get("year"), int) or item.get("kind") not in (
                "budget",
                "accounts",
            ):
                problems.append(f"line {n}: needs integer year and kind budget|accounts")
            elif not in_span(item["year"]):
                problems.append(
                    f"line {n}: {item['year']} is outside this task's years {own_span['from']}-{own_span['to']}; documents of other years are context only"
                )
            elif "gap" in item:
                if item["gap"] not in GAPS:
                    problems.append(f"line {n}: gap must be one of {', '.join(GAPS)}")
                gaps.append(item)
            else:
                rows.append((n, item))

    seen: set[tuple[int, str]] = set()
    lines_seen: set[tuple[int, str, str, str]] = set()
    docs_touched: set[str] = set()
    counts: Counter[str] = Counter()
    details: list[dict] = []
    notes: list[dict] = []
    opened: dict[str, tuple[pymupdf.Document, dict[int, list[str]], dict]] = {}
    merged: dict[tuple[int, str, str], dict[str, tuple[float, int, str]]] = {}
    readings: dict[tuple[int, str, str, str], list[tuple]] = defaultdict(list)
    own_years: set[tuple[int, str]] = set()
    hrm2_years: set[tuple[int, str]] = set()
    income_years: set[tuple[int, str]] = set()
    tables: dict[tuple[int, str], set[str]] = defaultdict(set)
    declared: dict[tuple[int, str], set[str]] = defaultdict(set)

    for _, row in rows:
        scope = row.get("scope", "total")
        where = f"{row['year']} {row['kind']}" + ("" if scope == "total" else f" ({scope})")
        doc_id = row.get("doc")
        if doc_id not in listed:
            problems.append(f"{where}: doc {doc_id!r} not in docs.tsv")
            continue
        docs_touched.add(doc_id)
        sig = (row["year"], row["kind"], doc_id, scope)
        if sig in lines_seen:
            problems.append(f"{where}: duplicate line for {doc_id} with scope {scope}")
        lines_seen.add(sig)
        seen.add((row["year"], row["kind"]))
        unit = row.get("unit", 1)
        if unit not in (1, 1000, 1000000):
            problems.append(f"{where}: unit must be 1, 1000, or 1000000")
            continue
        if row.get("std", "?") not in ("HRM2", "HRM1", "?") or scope not in (
            "total",
            "general",
            "unknown",
        ):
            problems.append(f"{where}: invalid std or scope")
        figures = row.get("fig")
        if not isinstance(figures, dict) or not figures:
            problems.append(f"{where}: fig must be a non-empty object (or write a gap)")
            continue
        std = row.get("std", "?")
        if row.get("version") not in (None, *VERSIONS):
            problems.append(f"{where}: version must be one of {', '.join(VERSIONS)}")
        if "n32" in figures and std == "HRM2":
            warnings.append(
                f"{where}: n32 (Passivzinsen) is an HRM1 account absent in HRM2 communes; verify std against the chart of accounts and record a note if unusual"
            )
        staged_keys = [
            k for k in ("stage_activity", "stage_finance", "stage_ordinary") if k in figures
        ]
        if staged_keys and std == "HRM1":
            warnings.append(
                f"{where}: staged keys ({', '.join(staged_keys)}) belong to HRM2, not HRM1; verify std against the chart of accounts and record a note if unusual"
            )
        if row.get("note"):
            notes.append(
                {
                    "year": row["year"],
                    "kind": row["kind"],
                    "doc": doc_id,
                    "scope": scope,
                    "std": std,
                    "note": row["note"],
                }
            )
        if doc_id not in opened:
            opened[doc_id] = (
                pymupdf.open(RAW / f"{listed[doc_id]['sha256']}.pdf"),
                load_text_pages(doc_id),
                {},
            )
        doc, text_pages, cache = opened[doc_id]
        values = merged.setdefault((row["year"], row["kind"], scope), {})
        yk = (row["year"], row["kind"])
        if row.get("own", True) is not False:
            own_years.add(yk)
            if std == "HRM2":
                hrm2_years.add(yk)
        if any(k in figures for k in ("result", "result_general", "expense", "revenue")):
            income_years.add(yk)
        for k in figures:
            if t := table_of(k):
                tables[yk].add(t)
        absent = row.get("absent")
        if absent is not None:
            if not isinstance(absent, dict) or any(t not in DETAIL for t in absent):
                problems.append(f"{where}: absent maps {', '.join(DETAIL)} to the pages inspected")
            else:
                for t, pages in absent.items():
                    if (
                        isinstance(pages, list)
                        and pages
                        and all(isinstance(p, int) and 1 <= p <= len(doc) for p in pages)
                    ):
                        declared[yk].add(t)
                    else:
                        problems.append(
                            f"{where}: absent {t} needs the pages inspected in {doc_id} (1-{len(doc)})"
                        )

        for key, entry in figures.items():
            if key not in keys:
                problems.append(f"{where}: unknown key {key}")
                continue
            if not (
                isinstance(entry, list) and len(entry) == 4 and isinstance(entry[0], (int, float))
            ):
                problems.append(f"{where} {key}: expected [value, page, printed, label]")
                continue
            value, page_no, printed, label = entry
            if not isinstance(label, str) or sum(ch.isalpha() for ch in label) < 4:
                problems.append(
                    f"{where} {key}: label {label!r} must be the row label as printed, not an abbreviation or empty"
                )
                label = label if isinstance(label, str) else ""
            elif wrong := misnamed(key, label):
                problems.append(f"{where} {key}: {wrong}")
            how = ground(doc, text_pages, cache, page_no, printed, label)
            parsed = parse_number(printed, allow_percent=(key == "tax_rate"))
            scale = 1 if key == "tax_rate" else unit
            if parsed is None or not near(abs(value), float(abs(parsed)) * scale, scale):
                problems.append(
                    f"{where} {key}: value {value} does not match printed {printed!r} * unit {scale}"
                )
                how = "none"
            elif how == "none":
                problems.append(f"{where} {key}: {printed!r} not found on {doc_id} p{page_no}")
            readings[(row["year"], row["kind"], scope, key)].append(
                (value, unit, doc_id, row.get("version"))
            )
            values.setdefault(key, (value, unit, doc_id))
            counts[how] += 1
            details.append(
                {
                    "year": row["year"],
                    "kind": row["kind"],
                    "doc": doc_id,
                    "key": key,
                    "value": value,
                    "page": page_no,
                    "printed": printed,
                    "label": label,
                    "grounding": how,
                    "own": row.get("own", True),
                    "scope": scope,
                    "std": row.get("std", "?"),
                }
            )

        # The sign of the results: the convention the table prints, quoted from the page, and
        # every result checked against it.
        results = {
            k: e
            for k, e in figures.items()
            if k in RESULTS
            and isinstance(e, list)
            and len(e) == 4
            and isinstance(e[0], (int, float))
        }
        if results:
            sign = row.get("sign")
            evidence = row.get("sign_evidence")
            if sign not in SIGNS:
                problems.append(
                    f"{where}: sign must be one of {', '.join(SIGNS)} (how this table prints the sign of its results)"
                )
            elif not isinstance(evidence, str) or sum(ch.isalpha() for ch in evidence) < 4:
                problems.append(
                    f"{where}: sign_evidence must quote the printed words that show the sign convention"
                )
            else:
                if sign == "as_printed" and INVERTED.search(plain(evidence)):
                    problems.append(
                        f"{where}: sign_evidence {evidence!r} prints a surplus with a minus, but sign is as_printed"
                    )
                page_no = (results.get("result") or next(iter(results.values())))[1]
                if (
                    isinstance(page_no, int)
                    and printed_near(doc, text_pages, cache, page_no, evidence) is False
                ):
                    problems.append(
                        f"{where}: sign_evidence {evidence!r} not found on {doc_id} p{max(page_no - 2, 1)}-{page_no}"
                    )
                for k, (value, _, printed, _) in results.items():
                    parsed = parse_number(printed)
                    if not value or parsed is None or parsed == 0:
                        continue
                    minus = parsed < 0
                    if sign == "as_printed" and (value < 0) != minus:
                        problems.append(
                            f"{where} {k}: sign as_printed, but value {value} and printed {printed!r} differ in sign"
                        )
                    elif sign == "inverted" and (value < 0) == minus:
                        problems.append(
                            f"{where} {k}: sign inverted, but value {value} keeps the sign of printed {printed!r}"
                        )
                    elif sign == "by_label" and minus:
                        problems.append(
                            f"{where} {k}: sign by_label needs a number printed without a sign, not {printed!r}"
                        )

        for item in row.get("also") or []:
            if not (isinstance(item, list) and len(item) == 4):
                problems.append(f"{where}: also takes [year, kind, value, printed]")
                continue
            ayear, akind, avalue, aprinted = item
            parsed = parse_number(aprinted) if isinstance(aprinted, str) else None
            if (
                not isinstance(avalue, (int, float))
                or isinstance(avalue, bool)
                or parsed is None
                or not near(abs(avalue), float(abs(parsed)) * unit, unit)
            ):
                problems.append(
                    f"{where} also {ayear} {akind}: value {avalue!r} must be the number printed as "
                    f"{aprinted!r} * unit {unit}"
                )
                continue
            page_no = figures.get("result", [0, None])[1]
            if (
                page_no is not None
                and ground(doc, text_pages, cache, page_no, aprinted, "") == "none"
            ):
                problems.append(
                    f"{where} also {ayear} {akind}: {aprinted!r} not found on {doc_id} p{page_no}"
                )
            details.append(
                {
                    "year": ayear,
                    "kind": akind,
                    "doc": doc_id,
                    "key": "result",
                    "value": avalue,
                    "page": page_no,
                    "printed": aprinted,
                    "also_of": [row["year"], row["kind"]],
                }
            )

    sums_ok = sums = 0
    for (year, kind, scope), values in merged.items():
        v = {k: x[0] for k, x in values.items()}
        unit = max(x[1] for x in values.values())
        where = f"{year} {kind}" + ("" if scope == "total" else f" ({scope})")
        for key in ("expense", "revenue", "invest_out", "invest_in"):
            if v.get(key, 0) < 0:
                warnings.append(
                    f"{where} {key}: negative gross amount ({v[key]}); verify sign convention against source (do not alter a genuine negative figure)"
                )
        if (
            "expense" in v
            and "revenue" in v
            and v["expense"] > 0
            and near(v["expense"], v["revenue"], unit)
            and ("result" not in v or abs(v["result"]) > unit)
        ):
            problems.append(
                f"{where}: expense equals revenue (balanced total including closing entry); take totals before closing entry or omit both"
            )
        has_income_detail = any(
            k in ("expense", "revenue") or (k.startswith("n") and len(k) == 3 and k[1:].isdigit())
            for k in v
        )
        if has_income_detail and "result" not in v and "result_general" not in v:
            warnings.append(
                f"{where}: income-statement lines extracted without `result` or `result_general`; verify whether the headline result is printed"
            )
        for name, (a, b, r) in (
            ("invest_out - invest_in = invest_net", ("invest_out", "invest_in", "invest_net")),
            (
                "self_financing - invest_net = financing_result",
                ("self_financing", "invest_net", "financing_result"),
            ),
            ("revenue - expense = result", ("revenue", "expense", "result")),
        ):
            if not all(p in v for p in (a, b, r)):
                continue
            sums += 1
            diff = v[a] - v[b]
            if near(diff, v[r], unit):
                sums_ok += 1
            elif near(diff, -v[r], unit):
                hint = (
                    "invest_net is positive (+) for net investment spending even if printed with a minus; "
                    if r == "invest_net"
                    else "results are positive (+) for surplus and negative (-) for deficit even on inverted templates; "
                )
                warnings.append(
                    f"{where} {r}: {name} matches {-v[r]:.0f} (opposite sign of {v[r]:.0f}); {hint}verify economic sign against source (if the source itself breaks the identity, keep the true figure and explain in note)"
                )
            elif r == "financing_result" and near(v[a] + v[b], v[r], unit):
                warnings.append(
                    f"{where} invest_net: {name} would hold with opposite sign on invest_net ({-v[b]:.0f}); invest_net is positive (+) for net investment spending even if printed with a minus — verify economic sign against source"
                )
            elif (
                r == "result"
                and diff * v[r] < 0
                and abs(diff) > max(1000.0 * unit, 0.01 * abs(v["expense"]))
                and abs(v.get("stage_extraordinary", 0)) < abs(diff)
            ):
                warnings.append(
                    f"{where} result: revenue ({v['revenue']:.0f}) - expense ({v['expense']:.0f}) = {diff:.0f} has the opposite sign of result ({v[r]:.0f}); verify economic sign and scope against source"
                )
            else:
                warnings.append(
                    f"{where}: {name} does not hold ({v[a]:.0f}, {v[b]:.0f}, {v[r]:.0f})"
                )
        # The stages of an HRM2 statement add up within one table. When they add up only with
        # stage_activity and stage_ordinary exchanged, the keys are swapped (a naming error, not a
        # figure to change), so this one is a problem rather than a warning.
        swapped = False
        if all(k in v for k in ("stage_activity", "stage_finance", "stage_ordinary")):
            sums += 1
            act, fin, ordi = v["stage_activity"], v["stage_finance"], v["stage_ordinary"]
            if near(act + fin, ordi, unit):
                sums_ok += 1
            elif near(ordi + fin, act, unit):
                swapped = True
                problems.append(
                    f"{where}: stage_activity ({act:.0f}) and stage_ordinary ({ordi:.0f}) are swapped: stage_ordinary (Operatives Ergebnis / Résultat opérationnel / Risultato ordinario) is stage_activity + stage_finance"
                )
            else:
                warnings.append(
                    f"{where}: stage_activity + stage_finance = stage_ordinary does not hold ({act:.0f} + {fin:.0f} != {ordi:.0f})"
                )
        if all(k in v for k in ("stage_ordinary", "stage_extraordinary", "result")):
            sums += 1
            ordi, extra = v["stage_ordinary"], v["stage_extraordinary"]
            if near(ordi + extra, v["result"], unit):
                sums_ok += 1
            elif (
                not swapped
                and "stage_activity" in v
                and near(v["stage_activity"] + extra, v["result"], unit)
            ):
                problems.append(
                    f"{where}: stage_activity ({v['stage_activity']:.0f}) and stage_ordinary ({ordi:.0f}) are swapped: stage_ordinary + stage_extraordinary = result"
                )
            else:
                warnings.append(
                    f"{where}: stage_ordinary + stage_extraordinary = result does not hold ({ordi:.0f} + {extra:.0f} != {v['result']:.0f})"
                )
        for name, (a, b, r) in (
            (
                "assets_financial + assets_admin = balance_total",
                ("assets_financial", "assets_admin", "balance_total"),
            ),
            (
                "liabilities + equity = balance_total",
                ("liabilities", "equity", "balance_total"),
            ),
        ):
            if not all(p in v for p in (a, b, r)):
                continue
            sums += 1
            if near(v[a] + v[b], v[r], unit):
                sums_ok += 1
            else:
                warnings.append(
                    f"{where}: {name} does not hold ({v[a]:.0f} + {v[b]:.0f} != {v[r]:.0f})"
                )

    # Each figure once: the same figure read from two documents is one figure printed twice
    # (rounded in one of them, or a comparison column) unless the rows mark different versions.
    for (year, kind, scope, key), seen_in in readings.items():
        where = f"{year} {kind}" + ("" if scope == "total" else f" ({scope})")
        for i, (a, ua, da, va) in enumerate(seen_in):
            for b, ub, db, vb in seen_in[i + 1 :]:
                if va != vb and va is not None and vb is not None:
                    continue
                if same_figure(a, b, max(ua, ub)):
                    problems.append(
                        f"{where} {key}: the same figure from {da} ({a}) and {db} ({b}); record it once, from the year's own document in its most precise printing"
                    )
                else:
                    problems.append(
                        f"{where} {key}: {da} prints {a}, {db} prints {b}; keep the figure that applies, or mark both rows with version (proposed, adopted, supplementary) if both are real"
                    )

    # Comparison columns hold earlier years. Figures for a later year than the document's own come
    # from a plan column (Finanzplan, AFP "P"): forecasts, not budgets. A document's own year is
    # the latest year of its own rows, else the first year it is about.
    own_of: dict[str, int] = {}
    budgets_of: dict[str, set[int]] = defaultdict(set)
    for _, row in rows:
        if row.get("own", True) is not False and row.get("doc") in listed:
            own_of[row["doc"]] = max(own_of.get(row["doc"], row["year"]), row["year"])
            if row["kind"] == "budget":
                budgets_of[row["doc"]].add(row["year"])
    for doc_id, d in listed.items():
        first = sorted(int(y) for y in re.findall(r"(?:19|20)\d\d", d.get("years") or ""))
        if doc_id not in own_of and first:
            own_of[doc_id] = first[0]
    for _, row in rows:
        doc_id = row.get("doc")
        if doc_id not in own_of:
            continue
        later = [(row["year"], row["kind"])] if row.get("own", True) is False else []
        later += [
            (item[0], item[1])
            for item in row.get("also") or []
            if isinstance(item, list) and len(item) == 4 and isinstance(item[0], int)
        ]
        for year, kind in later:
            if year > own_of[doc_id]:
                problems.append(
                    f"{year} {kind}: comparison figures from {doc_id}, a document of {own_of[doc_id]}, are for a later year: a plan column (Finanzplan, AFP 'P') is a forecast, not a budget; leave it out"
                )
    for doc_id, years in budgets_of.items():
        if len(years) > 1:
            warnings.append(
                f"{doc_id} has own budget rows for {', '.join(map(str, sorted(years)))}; a budget document has one budget year, and plan columns are not budgets"
            )

    # Deep mode: every year/kind read from its own document has its detail tables, as figures or
    # declared absent with the pages inspected.
    if "n30" in keys:
        for year, kind in sorted(own_years & income_years):
            need = ["nature", "function"]
            if kind == "accounts":
                need.append("balance")
            if (year, kind) in hrm2_years:
                need.append("stages")
            for t in need:
                if t not in tables[(year, kind)] and t not in declared[(year, kind)]:
                    problems.append(
                        f'{year} {kind}: no {t} figures; extract the table or declare it with "absent": {{"{t}": [pages inspected]}}'
                    )

    for g in gaps:
        where_yk = (g["year"], g["kind"])
        if where_yk in seen:
            problems.append(f"{g['year']} {g['kind']}: both figures and a gap; keep one")
        if g["gap"] == "unreadable":
            for ident in expected.get(where_yk, []):
                if ident not in opened:
                    opened[ident] = (
                        pymupdf.open(RAW / f"{listed[ident]['sha256']}.pdf"),
                        load_text_pages(ident),
                        {},
                    )
                doc = opened[ident][0]
                readable = sum(page_status(p) == "text" for p in doc)
                if readable >= 3 and 2 * readable >= len(doc):
                    problems.append(
                        f"{g['year']} {g['kind']}: gap 'unreadable', but {ident} has text on {readable}/{len(doc)} pages"
                    )
                    break

    covered = seen | {(g["year"], g["kind"]) for g in gaps}
    missing = sorted(k for k in expected if k not in covered)
    for year, kind in missing:
        problems.append(
            f"{year} {kind}: uncovered (documents: {', '.join(expected[(year, kind)][:4])})"
        )
    for doc_id, yrs, kinds in multi_year:
        if not yrs:
            continue
        if doc_id not in docs_touched and not any((y, k) in covered for y in yrs for k in kinds):
            warnings.append(f"multi-year doc {doc_id} (years {yrs}, {kinds}) not yet covered")

    total = sum(counts.values())
    summary = {
        "rows": len(merged),
        "lines": len(rows),
        "gaps": len(gaps),
        "figures": total,
        **{f"g_{how}": counts[how] for how in ("line", "page", "number", "image", "none")},
        "grounded": counts["line"] + counts["page"] + counts["number"],
        "sums_ok": sums_ok,
        "sums": sums,
        "expected": len(expected),
        "uncovered": len(missing),
        "problems": len(problems),
    }
    summary["reward"] = (
        round(summary["grounded"] / total, 4) if total else float(not missing and not problems)
    )
    if as_json:
        out = Path(as_json)
        out.mkdir(parents=True, exist_ok=True)
        (out / "reward.json").write_text(json.dumps(summary, indent=1))
        (out / "details.json").write_text(
            json.dumps(
                {
                    "figures": details,
                    "notes": notes,
                    "gaps": gaps,
                    "problems": problems,
                    "warnings": warnings,
                },
                indent=1,
                ensure_ascii=False,
            )
        )
    print(
        f"{len(rows)} rows, {len(gaps)} gaps, {total} figures: "
        + ", ".join(f"{v} {k}" for k, v in counts.most_common())
        + f"; sums {sums_ok}/{sums}"
    )
    for p in problems[:30]:
        print("PROBLEM", p)
    for w in warnings[:20]:
        print("warning", w)
    if not problems:
        print("ok" + (" (review warnings)" if warnings else ""))
    return 1 if problems else 0


def main() -> None:
    args = sys.argv[1:]
    as_json = args[args.index("--json") + 1] if "--json" in args else None
    code = check(as_json)
    sys.exit(0 if as_json else code)


if __name__ == "__main__":
    main()
