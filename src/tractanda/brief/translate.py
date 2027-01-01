"""Translate validated commune overview briefs into the other site languages (de, fr, it, en).

One request per commune translates its original brief into the three remaining languages using
Structured Outputs. Document SHA-256 hashes, page numbers, card tones and citation titles are
preserved deterministically from the source brief; only the human-readable text fields are
translated and checked.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import logging
import os
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict

from . import context, record, store
from .run import MAX_RETRIES, RETRY_STATUSES, Pacer, _extract_json, _retry_after

log = logging.getLogger(__name__)

ALL_LANGUAGES: tuple[str, ...] = ("de", "fr", "it", "en")
PAGE_ABBR = {"de": "S.", "fr": "p.", "it": "pag.", "en": "p."}
CITATION_PAGE_RE = re.compile(r",\s*(?:S\.|p\.|pag\.)\s*(\d+)\s*$")

DEFAULT_VERSION = "brief-tr-0b740581be3e"


class TranslateSettings(BaseModel):
    """Request settings for one brief-translation prompt record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model: str
    base_url: str
    store: Literal[False]


@dataclass(frozen=True)
class TranslateRecord:
    version: str
    folder: Path
    prompt: str
    schema: dict[str, Any]
    settings: TranslateSettings


@dataclass(frozen=True)
class SourceBrief:
    bfs_id: int
    name: str
    canton: str
    language: str
    run_id: str
    source_hash: str
    payload: dict[str, Any]
    targets: tuple[str, ...]


def version_of(parts: dict[str, bytes]) -> str:
    digest = hashlib.sha256(b"\0".join(parts[name] for name in record.PARTS)).hexdigest()
    return f"brief-tr-{digest[:12]}"


def versions(root: Path = record.PROMPTS) -> list[str]:
    if not root.exists():
        return []
    return sorted(
        p.name
        for p in root.iterdir()
        if p.is_dir() and p.name.startswith("brief-tr-") and (p / record.PARTS[0]).exists()
    )


def load(version: str = DEFAULT_VERSION, root: Path = record.PROMPTS) -> TranslateRecord:
    folder = root / version
    if not folder.is_dir():
        raise ValueError(
            f"no brief-translate prompt record {version}; known: {', '.join(versions(root))}"
        )
    parts = {name: (folder / name).read_bytes() for name in record.PARTS}
    if version_of(parts) != version:
        raise ValueError(f"the files in {folder} do not match their version")
    return TranslateRecord(
        version=version,
        folder=folder,
        prompt=parts["prompt.txt"].decode(),
        schema=json.loads(parts["schema.json"]),
        settings=TranslateSettings.model_validate_json(parts["settings.json"]),
    )


def register(prompt: Path, schema: Path, settings: Path, root: Path = record.PROMPTS) -> str:
    """Copy draft files into a new translation record and return its version."""
    parts = {
        "prompt.txt": prompt.read_bytes(),
        "schema.json": schema.read_bytes(),
        "settings.json": settings.read_bytes(),
    }
    TranslateSettings.model_validate_json(parts["settings.json"])
    json.loads(parts["schema.json"])
    version = version_of(parts)
    folder = root / version
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in parts.items():
        (folder / name).write_bytes(content)
    return version


def require_committed(rec: TranslateRecord) -> None:
    """Refuse to send requests with a record that is not committed as-is in git."""
    record.require_committed(rec)  # type: ignore[arg-type]


def payload_hash(payload_json: str) -> str:
    return hashlib.sha256(payload_json.encode()).hexdigest()[:16]


def localize_citation_label(label: str, page: int, target_lang: str) -> str:
    """Keep the original printed document title and localize only the page abbreviation."""
    abbr = PAGE_ABBR.get(target_lang, "p.")
    if CITATION_PAGE_RE.search(label):
        return CITATION_PAGE_RE.sub(f", {abbr} {page}", label)
    return f"{label}, {abbr} {page}"


def format_user_prompt(src: SourceBrief) -> str:
    source_input = {
        "municipality": f"{src.name} ({src.canton}, BFS {src.bfs_id})",
        "source_language": src.language,
        "target_languages": list(src.targets),
        "cards": [
            {
                "status": c["status"],
                "metric": c["metric"],
                "title": c["title"],
                "text": c["text"],
            }
            for c in src.payload.get("cards") or []
        ],
        "questions": [
            {
                "question": q["question"],
                "answer": q["answer"],
            }
            for q in src.payload.get("questions") or []
        ],
    }
    return json.dumps(source_input, ensure_ascii=False, indent=2)


def validate_translations(
    parsed: dict[str, Any],
    src: SourceBrief,
) -> dict[str, tuple[dict[str, Any], list[str]]]:
    """Verify shape, lengths and privacy; reattach deterministic metadata from ``src``."""
    src_cards = src.payload.get("cards") or []
    src_questions = src.payload.get("questions") or []
    raw_list = parsed.get("translations")
    by_lang: dict[str, Any] = {}
    duplicate_langs: set[str] = set()
    if isinstance(raw_list, list):
        for entry in raw_list:
            if not isinstance(entry, dict):
                continue
            lang = str(entry.get("language") or "").strip()
            if lang in by_lang:
                duplicate_langs.add(lang)
            else:
                by_lang[lang] = entry

    results: dict[str, tuple[dict[str, Any], list[str]]] = {}
    for target in src.targets:
        errors: list[str] = []
        if target in duplicate_langs:
            errors.append(f"duplicate translation for {target}")
        entry = by_lang.get(target)
        if not isinstance(entry, dict):
            results[target] = (
                {"cards": [], "questions": []},
                [f"missing translation for {target}"],
            )
            continue

        raw_cards = entry.get("cards")
        raw_questions = entry.get("questions")
        if not isinstance(raw_cards, list) or len(raw_cards) != len(src_cards):
            errors.append(
                f"expected {len(src_cards)} cards, got "
                f"{len(raw_cards) if isinstance(raw_cards, list) else type(raw_cards).__name__}"
            )
            raw_cards = []
        if not isinstance(raw_questions, list) or len(raw_questions) != len(src_questions):
            errors.append(
                f"expected {len(src_questions)} questions, got "
                f"{len(raw_questions) if isinstance(raw_questions, list) else type(raw_questions).__name__}"
            )
            raw_questions = []

        cards: list[dict[str, Any]] = []
        for i, (tr_card, orig) in enumerate(zip(raw_cards, src_cards, strict=False)):
            if not isinstance(tr_card, dict):
                errors.append(f"cards[{i}] not an object")
                continue
            status = str(tr_card.get("status") or "").strip()
            metric = str(tr_card.get("metric") or "").strip()
            title = str(tr_card.get("title") or "").strip()
            text = str(tr_card.get("text") or "").strip()
            if not (status and metric and title and text):
                errors.append(f"cards[{i}] empty required field")
                continue
            if any(context._has_redaction(s) for s in (status, metric, title, text)):
                errors.append(f"cards[{i}] contains redaction marker")
                continue
            if len(text) > 280:
                errors.append(f"cards[{i}] text too long ({len(text)})")
                continue
            cards.append(
                {
                    "status": status,
                    "tone": orig["tone"],
                    "metric": metric,
                    "title": title,
                    "text": text,
                    "sha256": orig["sha256"],
                    "page": orig["page"],
                    "citation_label": localize_citation_label(
                        orig["citation_label"], orig["page"], target
                    ),
                }
            )

        questions: list[dict[str, Any]] = []
        for i, (tr_q, orig) in enumerate(zip(raw_questions, src_questions, strict=False)):
            if not isinstance(tr_q, dict):
                errors.append(f"questions[{i}] not an object")
                continue
            question = str(tr_q.get("question") or "").strip()
            answer = str(tr_q.get("answer") or "").strip()
            if not (question and answer):
                errors.append(f"questions[{i}] empty required field")
                continue
            if any(context._has_redaction(s) for s in (question, answer)):
                errors.append(f"questions[{i}] contains redaction marker")
                continue
            if len(question) > 180 or len(answer) > 440:
                errors.append(f"questions[{i}] too long (q={len(question)}, a={len(answer)})")
                continue
            questions.append(
                {
                    "question": question,
                    "answer": answer,
                    "sha256": orig["sha256"],
                    "page": orig["page"],
                    "citation_label": localize_citation_label(
                        orig["citation_label"], orig["page"], target
                    ),
                }
            )

        results[target] = ({"cards": cards, "questions": questions}, errors)

    return results


def _call_one(
    api_key: str,
    rec: TranslateRecord,
    src: SourceBrief,
    pacer: Pacer | None = None,
) -> tuple[dict[str, tuple[dict[str, Any], list[str]]], dict[str, Any], float]:
    user_prompt = format_user_prompt(src)
    payload_body = {
        "model": rec.settings.model,
        "store": rec.settings.store,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "commune_brief_translations",
                "strict": True,
                "schema": rec.schema,
            },
        },
        "messages": [
            {"role": "system", "content": rec.prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    url = f"{rec.settings.base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}"}

    t0 = time.monotonic()
    last_error = "request failed"
    for attempt in range(MAX_RETRIES + 1):
        if pacer is not None:
            pacer.wait()
        try:
            with httpx.Client(timeout=240.0) as client:
                resp = client.post(url, headers=headers, json=payload_body)
            if resp.status_code in RETRY_STATUSES and attempt < MAX_RETRIES:
                wait = _retry_after(resp, attempt)
                if resp.status_code in (429, 503, 504) and pacer is not None:
                    pacer.backoff(wait)
                log.warning(
                    "brief-tr %s (%s): HTTP %d, retrying in %.1fs (%d/%d)",
                    src.bfs_id,
                    src.name,
                    resp.status_code,
                    wait,
                    attempt + 1,
                    MAX_RETRIES,
                )
                time.sleep(wait)
                continue
            resp.raise_for_status()
            elapsed = time.monotonic() - t0
            body = resp.json()
            content = body["choices"][0]["message"].get("content") or ""
            parsed = _extract_json(content)
            return validate_translations(parsed, src), body.get("usage") or {}, elapsed
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_error = str(exc)
            if attempt < MAX_RETRIES:
                wait = float(10 * (2**attempt))
                if pacer is not None:
                    pacer.backoff(wait)
                log.warning(
                    "brief-tr %s (%s): %s, retrying in %.1fs (%d/%d)",
                    src.bfs_id,
                    src.name,
                    exc,
                    wait,
                    attempt + 1,
                    MAX_RETRIES,
                )
                time.sleep(wait)
                continue
        except (httpx.HTTPError, ValueError, KeyError, json.JSONDecodeError) as exc:
            last_error = str(exc)
            break

    failed = {lang: ({"cards": [], "questions": []}, [last_error]) for lang in src.targets}
    return failed, {}, time.monotonic() - t0


def load_source_briefs(
    serving_path: Path,
    process_path: Path,
    communes: list[int] | None = None,
) -> list[SourceBrief]:
    """Select the latest valid source brief per commune from ``process.db``."""
    with closing(sqlite3.connect(f"file:{serving_path}?mode=ro", uri=True)) as srv:
        meta = {
            bfs_id: (name, canton)
            for bfs_id, name, canton in srv.execute("SELECT bfs_id, name, canton FROM communes")
        }

    filter_ids = set(communes) if communes else None
    chosen: dict[int, SourceBrief] = {}
    with closing(store.connect(process_path)) as proc:
        rows = proc.execute(
            """
            SELECT bfs_id, prompt_version, language, payload_json
            FROM commune_briefs
            WHERE errors_json = '[]'
            ORDER BY created_at DESC, prompt_version DESC
            """
        ).fetchall()

    for bfs_id, run_id, language, payload_json in rows:
        if bfs_id in chosen or bfs_id not in meta:
            continue
        if filter_ids is not None and bfs_id not in filter_ids:
            continue
        try:
            payload = json.loads(payload_json)
        except json.JSONDecodeError:
            continue
        if not (payload.get("cards") or payload.get("questions")):
            continue
        name, canton = meta[bfs_id]
        targets = tuple(lang for lang in ALL_LANGUAGES if lang != language)
        chosen[bfs_id] = SourceBrief(
            bfs_id=bfs_id,
            name=name,
            canton=canton,
            language=language,
            run_id=run_id,
            source_hash=payload_hash(payload_json),
            payload=payload,
            targets=targets,
        )
    return [chosen[bfs_id] for bfs_id in sorted(chosen)]


def run(
    *,
    serving_path: Path,
    process_path: Path,
    version: str = DEFAULT_VERSION,
    communes: list[int] | None = None,
    limit: int | None = None,
    workers: int = 10,
    rpm: float = 14.0,
    retry_failed: bool = False,
    api_key: str | None = None,
) -> dict[str, int]:
    """Translate pending commune briefs and store results in ``process.db``."""
    rec = load(version)
    require_committed(rec)

    key = api_key or os.environ.get("SWISSAI_RESEARCH_API_KEY", "").strip()
    if not key:
        raise RuntimeError("SWISSAI_RESEARCH_API_KEY is not set")

    sources = load_source_briefs(serving_path, process_path, communes)
    proc = store.connect(process_path)
    try:
        existing = store.existing_translations(proc, rec.version)
        pending: list[SourceBrief] = []
        skipped = 0
        for src in sources:
            missing_targets: list[str] = []
            for lang in src.targets:
                prev = existing.get((src.bfs_id, lang))
                if (
                    prev is not None
                    and prev[0] == src.source_hash
                    and (prev[1] or not retry_failed)
                ):
                    continue
                missing_targets.append(lang)
            if not missing_targets:
                skipped += 1
                continue
            pending.append(
                SourceBrief(
                    bfs_id=src.bfs_id,
                    name=src.name,
                    canton=src.canton,
                    language=src.language,
                    run_id=src.run_id,
                    source_hash=src.source_hash,
                    payload=src.payload,
                    targets=tuple(missing_targets),
                )
            )
            if limit is not None and len(pending) >= limit:
                break

        log.info(
            "brief-tr %s (%s): translating %d communes (skipped=%d, workers=%d, rpm=%.1f)",
            rec.version,
            rec.settings.model,
            len(pending),
            skipped,
            workers,
            rpm,
        )
        ok = 0
        failed = 0
        pacer = Pacer(rpm)

        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futs = {pool.submit(_call_one, key, rec, src, pacer): src for src in pending}
            for fut in concurrent.futures.as_completed(futs):
                src = futs[fut]
                per_lang, usage, elapsed = fut.result()
                now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                all_ok = True
                for lang, (payload, errors) in per_lang.items():
                    store.save_translation(
                        proc,
                        bfs_id=src.bfs_id,
                        language=lang,
                        prompt_version=rec.version,
                        source_run_id=src.run_id,
                        source_hash=src.source_hash,
                        model=rec.settings.model,
                        payload=payload,
                        errors=errors,
                        prompt_tokens=usage.get("prompt_tokens"),
                        completion_tokens=usage.get("completion_tokens"),
                        elapsed_s=round(elapsed, 2),
                        created_at=now,
                    )
                    if errors:
                        all_ok = False
                        log.warning(
                            "brief-tr %s (%s) -> %s FAILED in %.1fs: %s",
                            src.bfs_id,
                            src.name,
                            lang,
                            elapsed,
                            "; ".join(errors[:3]),
                        )
                if all_ok:
                    ok += 1
                    log.info(
                        "brief-tr %s (%s) %s->%s ok in %.1fs (%d/%d)",
                        src.bfs_id,
                        src.name,
                        src.language,
                        ",".join(src.targets),
                        elapsed,
                        ok + failed,
                        len(pending),
                    )
                else:
                    failed += 1
    finally:
        proc.close()

    return {"ok": ok, "failed": failed, "skipped": skipped}
