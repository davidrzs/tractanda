"""Context selection and deterministic validation for commune overview briefs.

Reads ONLY already-redacted page text from ``fulltext.db`` (attached as ``ft``) and public
metadata from ``serving.db``. Every document tag and page number returned by the model is checked
against the exact pages provided for that commune and mapped deterministically to full SHA-256s.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from typing import Any

from .record import BriefSettings

SECTION_PRIORITY = {
    "decisions": 1,
    "minutes": 2,
    "vote_result": 3,
    "proposal": 4,
    "budget": 5,
    "accounts": 6,
    "invitation_agenda": 7,
    "report": 8,
}

SUBSTANCE_RE = re.compile(
    r"beschluss|beschliesst|antrag|abstimmung|stimmen|kredit|steuerfuss|aufwandüberschuss|"
    r"ertragsüberschuss|fr\.|chf|mio\.|décision|crédit|taux d'imposition|préavis|vot|"
    r"budget|compte|delibera|credito|moltiplicatore",
    re.IGNORECASE,
)

VALID_TONES = frozenset({"positive", "negative", "neutral", "alert"})
VALID_LANGUAGES = frozenset({"de", "fr", "it"})
PAGE_CHAR_CAP = 6000


@dataclass(frozen=True)
class DocSlice:
    tag: str
    sha256: str
    title: str
    date: str | None
    year: int | None
    types: tuple[str, ...]
    pages: tuple[tuple[int, str], ...]


@dataclass(frozen=True)
class CommuneContext:
    bfs_id: int
    name: str
    canton: str
    language: str
    slices: tuple[DocSlice, ...]
    docs_fingerprint: str
    chars: int


def infer_language(commune_lang: str | None, doc_langs: list[str | None], canton: str) -> str:
    if commune_lang in VALID_LANGUAGES:
        return commune_lang
    counts: dict[str, int] = {}
    for raw in doc_langs:
        for lang in (raw or "").split(","):
            lang = lang.strip()
            if lang in VALID_LANGUAGES:
                counts[lang] = counts.get(lang, 0) + 1
    if counts:
        return max(counts, key=counts.__getitem__)
    if canton in ("GE", "VD", "NE", "JU"):
        return "fr"
    if canton == "TI":
        return "it"
    return "de"


def _date_num(raw: str | None) -> int:
    digits = (raw or "").replace("-", "")[:8]
    return int(digits) if digits.isdigit() else 0


def _pick_pages(
    page_rows: list[tuple[int, str]],
    max_pages: int,
    char_budget: int,
) -> list[tuple[int, str]]:
    cleaned_rows: list[tuple[int, str, int]] = []
    for page_num, raw_text in page_rows:
        cleaned = re.sub(r"[ \t]+", " ", raw_text).strip()
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        if len(cleaned) < 120 and len(page_rows) > max_pages:
            continue
        score = len(SUBSTANCE_RE.findall(cleaned))
        cleaned_rows.append((page_num, cleaned, score))

    if len(cleaned_rows) <= max_pages:
        candidates = [(p, t) for p, t, _ in cleaned_rows]
    else:
        ranked = sorted(cleaned_rows, key=lambda x: (-x[2], x[0]))
        top = sorted(ranked[:max_pages], key=lambda x: x[0])
        candidates = [(p, t) for p, t, _ in top]

    chosen: list[tuple[int, str]] = []
    used = 0
    for page_num, text in candidates:
        excerpt = text[:PAGE_CHAR_CAP]
        if used + len(excerpt) > char_budget and chosen:
            break
        chosen.append((page_num, excerpt))
        used += len(excerpt)
    return chosen


def gather(
    con: sqlite3.Connection,
    bfs_id: int,
    settings: BriefSettings,
) -> CommuneContext | None:
    """Gather the recent redacted pages of one commune (``fulltext.db`` attached as ``ft``)."""
    row = con.execute(
        "SELECT bfs_id, name, canton, language FROM communes WHERE bfs_id = ?", (bfs_id,)
    ).fetchone()
    if not row:
        return None

    doc_rows = con.execute(
        """
        SELECT d.sha256, d.title, d.date, d.year, d.languages,
               group_concat(DISTINCT s.type) AS section_types
        FROM document_communes dc
        JOIN documents d ON d.sha256 = dc.sha256
        LEFT JOIN sections s ON s.sha256 = d.sha256
        WHERE dc.bfs_id = ?
          AND EXISTS (SELECT 1 FROM ft.pages p WHERE p.sha256 = d.sha256)
        GROUP BY d.sha256
        ORDER BY COALESCE(d.date, printf('%04d-01-01', COALESCE(d.year, 0))) DESC, d.sha256 ASC
        LIMIT 80
        """,
        (bfs_id,),
    ).fetchall()
    if not doc_rows:
        return None

    doc_rows.sort(
        key=lambda r: (
            -(r[3] or 0),
            min((SECTION_PRIORITY.get(t, 99) for t in (r[5] or "").split(",") if t), default=99),
            -_date_num(r[2]),
            r[0],
        )
    )
    selected = doc_rows[: settings.max_docs]
    lang = infer_language(row[3], [r[4] for r in selected], row[2])

    slices: list[DocSlice] = []
    total_chars = 0
    fp_parts: list[str] = []
    for idx, (sha256, title, date, year, _langs, sec_types) in enumerate(selected, start=1):
        types = tuple(sorted(t for t in (sec_types or "").split(",") if t))
        page_rows = con.execute(
            """
            SELECT p.page, f.text
            FROM ft.pages p
            JOIN ft.page_fts f ON f.rowid = p.id
            WHERE p.sha256 = ?
            ORDER BY p.page ASC
            """,
            (sha256,),
        ).fetchall()
        if not page_rows:
            continue
        remaining = max(2500, settings.max_chars - total_chars)
        chosen = _pick_pages(page_rows, settings.max_pages_per_doc, remaining)
        if chosen:
            total_chars += sum(len(t) for _, t in chosen)
            fp_parts.append(f"{sha256}:{','.join(str(p) for p, _ in chosen)}")
            slices.append(
                DocSlice(
                    tag=f"D{idx}",
                    sha256=sha256,
                    title=title or "(ohne Titel)",
                    date=date,
                    year=year,
                    types=types,
                    pages=tuple(chosen),
                )
            )
        if total_chars >= settings.max_chars:
            break

    if not slices:
        return None

    fingerprint = hashlib.sha256("|".join(fp_parts).encode()).hexdigest()[:16]
    return CommuneContext(
        bfs_id=row[0],
        name=row[1],
        canton=row[2],
        language=lang,
        slices=tuple(slices),
        docs_fingerprint=fingerprint,
        chars=total_chars,
    )


def format_user_prompt(ctx: CommuneContext) -> str:
    years = sorted({s.year for s in ctx.slices if s.year})
    header = (
        f"Municipality: {ctx.name} ({ctx.canton}, BFS {ctx.bfs_id})\n"
        f"Target language: {ctx.language}\n"
        f"Years in excerpts: {years}\n"
    )
    parts = [header]
    for s in ctx.slices:
        when = s.date or (str(s.year) if s.year else "undated")
        kinds = ", ".join(s.types) if s.types else "document"
        parts.append(f"=== {s.tag} | {when} | {kinds} | {s.title} ===")
        for page_num, text in s.pages:
            parts.append(f"--- {s.tag} PAGE {page_num} ---\n{text}")
    return "\n\n".join(parts)


def _has_redaction(text: str) -> bool:
    return "［" in text or "[name]" in text.lower() or "[person]" in text.lower()  # noqa: RUF001


def _citation_label(doc: DocSlice, page: int, lang: str) -> str:
    """Build a deterministic human-readable source label from serving.db metadata."""
    abbr = {"de": "S.", "fr": "p.", "it": "pag."}.get(lang, "p.")
    title = re.sub(r"\s+", " ", doc.title).strip()
    if len(title) > 52:
        title = title[:51].rstrip(" ,;:-") + "…"
    if doc.year and str(doc.year) not in title:
        title = f"{title} ({doc.year})"
    return f"{title}, {abbr} {page}"


def validate(
    parsed: dict[str, Any],
    ctx: CommuneContext,
) -> tuple[dict[str, Any], list[str]]:
    """Verify grounding, privacy and shape; map short ``doc`` tags to full SHA-256 hashes."""
    errors: list[str] = []
    by_tag = {s.tag: s for s in ctx.slices}
    valid_pages = {s.tag: {p for p, _ in s.pages} for s in ctx.slices}

    lang = parsed.get("language")
    if lang != ctx.language:
        errors.append(f"language {lang!r} != {ctx.language!r}")

    raw_cards = parsed.get("cards")
    raw_questions = parsed.get("questions")
    if not isinstance(raw_cards, list) or not (1 <= len(raw_cards) <= 4):
        errors.append(
            f"expected 1..4 cards, got {len(raw_cards) if isinstance(raw_cards, list) else type(raw_cards).__name__}"
        )
        raw_cards = raw_cards if isinstance(raw_cards, list) else []
    if not isinstance(raw_questions, list) or not (1 <= len(raw_questions) <= 4):
        errors.append(
            f"expected 1..4 questions, got {len(raw_questions) if isinstance(raw_questions, list) else type(raw_questions).__name__}"
        )
        raw_questions = raw_questions if isinstance(raw_questions, list) else []

    cards: list[dict[str, Any]] = []
    for i, item in enumerate(raw_cards):
        if not isinstance(item, dict):
            errors.append(f"cards[{i}] not an object")
            continue
        tag = str(item.get("doc") or "").strip()
        page = item.get("page")
        tone = str(item.get("tone") or "").strip()
        status = str(item.get("status") or "").strip()
        metric = str(item.get("metric") or "").strip()
        title = str(item.get("title") or "").strip()
        text = str(item.get("text") or "").strip()
        if tag not in by_tag:
            errors.append(f"cards[{i}] unknown doc {tag!r}")
            continue
        if not isinstance(page, int) or isinstance(page, bool) or page not in valid_pages[tag]:
            errors.append(f"cards[{i}] invalid page {page!r} for {tag}")
            continue
        if tone not in VALID_TONES:
            errors.append(f"cards[{i}] invalid tone {tone!r}")
            continue
        if not (status and metric and title and text):
            errors.append(f"cards[{i}] empty required field")
            continue
        if any(_has_redaction(s) for s in (status, metric, title, text)):
            errors.append(f"cards[{i}] contains redaction marker")
            continue
        if len(text) > 220:
            errors.append(f"cards[{i}] text too long ({len(text)})")
            continue
        doc = by_tag[tag]
        cards.append(
            {
                "status": status,
                "tone": tone,
                "metric": metric,
                "title": title,
                "text": text,
                "sha256": doc.sha256,
                "page": page,
                "citation_label": _citation_label(doc, page, ctx.language),
            }
        )

    questions: list[dict[str, Any]] = []
    for i, item in enumerate(raw_questions):
        if not isinstance(item, dict):
            errors.append(f"questions[{i}] not an object")
            continue
        tag = str(item.get("doc") or "").strip()
        page = item.get("page")
        question = str(item.get("question") or "").strip()
        answer = str(item.get("answer") or "").strip()
        if tag not in by_tag:
            errors.append(f"questions[{i}] unknown doc {tag!r}")
            continue
        if not isinstance(page, int) or isinstance(page, bool) or page not in valid_pages[tag]:
            errors.append(f"questions[{i}] invalid page {page!r} for {tag}")
            continue
        if not (question and answer):
            errors.append(f"questions[{i}] empty required field")
            continue
        if any(_has_redaction(s) for s in (question, answer)):
            errors.append(f"questions[{i}] contains redaction marker")
            continue
        if len(question) > 140 or len(answer) > 360:
            errors.append(f"questions[{i}] too long (q={len(question)}, a={len(answer)})")
            continue
        doc = by_tag[tag]
        questions.append(
            {
                "question": question,
                "answer": answer,
                "sha256": doc.sha256,
                "page": page,
                "citation_label": _citation_label(doc, page, ctx.language),
            }
        )

    return {"cards": cards, "questions": questions}, errors
