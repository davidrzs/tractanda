"""Concurrent runner for ``opencommune brief run`` using OpenAI-compatible Structured Outputs."""

from __future__ import annotations

import concurrent.futures
import json
import logging
import os
import re
import sqlite3
import threading
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from . import context, record, store

log = logging.getLogger(__name__)

MAX_RETRIES = 4
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


class Pacer:
    """Thread-safe request-start pacer for endpoints with a requests-per-minute cap."""

    def __init__(self, rpm: float) -> None:
        self._interval = 60.0 / rpm if rpm > 0 else 0.0
        self._lock = threading.Lock()
        self._next_at = 0.0

    def wait(self) -> None:
        if self._interval <= 0:
            return
        with self._lock:
            now = time.monotonic()
            delay = max(0.0, self._next_at - now)
            self._next_at = max(now, self._next_at) + self._interval
        if delay > 0:
            time.sleep(delay)

    def backoff(self, seconds: float) -> None:
        """Push the shared schedule back after a 429 so sibling workers pause too."""
        if seconds <= 0:
            return
        with self._lock:
            target = time.monotonic() + seconds
            if target > self._next_at:
                self._next_at = target


def _retry_after(resp: httpx.Response, attempt: int) -> float:
    header = resp.headers.get("retry-after", "").strip()
    try:
        secs = float(header)
        if secs > 0:
            return min(secs, 120.0)
    except ValueError:
        pass
    return float(10 * (2**attempt))


def _extract_json(raw: str) -> dict[str, Any]:
    text = re.sub(r"<think>.*?</think>", "", raw.strip(), flags=re.DOTALL).strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("No JSON object in model output")
    return json.loads(text[start : end + 1])


def _call_one(
    api_key: str,
    rec: record.PromptRecord,
    ctx: context.CommuneContext,
    pacer: Pacer | None = None,
) -> tuple[dict[str, Any], list[str], dict[str, Any], float]:
    user_prompt = context.format_user_prompt(ctx)
    payload_body = {
        "model": rec.settings.model,
        "store": rec.settings.store,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "commune_brief",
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
                    "brief %s (%s): HTTP %d, retrying in %.1fs (%d/%d)",
                    ctx.bfs_id,
                    ctx.name,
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
            payload, errors = context.validate(parsed, ctx)
            return payload, errors, body.get("usage") or {}, elapsed
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_error = str(exc)
            if attempt < MAX_RETRIES:
                wait = float(10 * (2**attempt))
                if pacer is not None:
                    pacer.backoff(wait)
                log.warning(
                    "brief %s (%s): %s, retrying in %.1fs (%d/%d)",
                    ctx.bfs_id,
                    ctx.name,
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

    return {"cards": [], "questions": []}, [last_error], {}, time.monotonic() - t0


def run(
    *,
    serving_path: Path,
    fulltext_path: Path,
    process_path: Path,
    version: str = record.DEFAULT_VERSION,
    communes: list[int] | None = None,
    limit: int | None = None,
    workers: int = 8,
    rpm: float = 14.0,
    retry_failed: bool = False,
    api_key: str | None = None,
) -> dict[str, int]:
    """Generate commune overview briefs into ``process.db``, skipping up-to-date communes."""
    rec = record.load(version)
    record.require_committed(rec)

    key = api_key or os.environ.get("SWISSAI_RESEARCH_API_KEY")
    if not key:
        raise ValueError("SWISSAI_RESEARCH_API_KEY is not set")
    if not serving_path.exists() or not fulltext_path.exists():
        raise FileNotFoundError(
            f"serving.db / fulltext.db missing ({serving_path}, {fulltext_path})"
        )

    with closing(store.connect(process_path)) as proc_db:
        done = store.existing_fingerprints(proc_db, rec.version)

    with closing(sqlite3.connect(f"file:{serving_path}?mode=ro", uri=True)) as read_db:
        read_db.execute(f"ATTACH DATABASE 'file:{fulltext_path}?mode=ro' AS ft")
        if communes:
            bfs_ids = list(dict.fromkeys(communes))
        else:
            bfs_ids = [
                r[0]
                for r in read_db.execute(
                    """
                    SELECT dc.bfs_id
                    FROM document_communes dc
                    GROUP BY dc.bfs_id
                    ORDER BY count(DISTINCT dc.sha256) DESC, dc.bfs_id ASC
                    """
                ).fetchall()
            ]

    log.info(
        "brief %s (%s): scanning %d communes (workers=%d, rpm=%.1f)",
        rec.version,
        rec.settings.model,
        len(bfs_ids),
        workers,
        rpm,
    )
    ok = 0
    failed = 0
    skipped = 0
    submitted = 0
    pacer = Pacer(rpm)
    max_in_flight = max(1, workers)

    with (
        closing(sqlite3.connect(f"file:{serving_path}?mode=ro", uri=True)) as read_db,
        closing(store.connect(process_path)) as proc_db,
        concurrent.futures.ThreadPoolExecutor(max_workers=max_in_flight) as pool,
    ):
        read_db.execute(f"ATTACH DATABASE 'file:{fulltext_path}?mode=ro' AS ft")
        in_flight: dict[concurrent.futures.Future[Any], context.CommuneContext] = {}

        def drain_one() -> None:
            nonlocal ok, failed
            done_futs, _ = concurrent.futures.wait(
                in_flight, return_when=concurrent.futures.FIRST_COMPLETED
            )
            for fut in done_futs:
                ctx = in_flight.pop(fut)
                payload, errors, usage, elapsed = fut.result()
                now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                store.save(
                    proc_db,
                    bfs_id=ctx.bfs_id,
                    prompt_version=rec.version,
                    model=rec.settings.model,
                    docs_fingerprint=ctx.docs_fingerprint,
                    language=ctx.language,
                    payload=payload,
                    errors=errors,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    elapsed_s=elapsed,
                    created_at=now,
                )
                done_now = ok + failed + 1
                if not errors:
                    ok += 1
                    log.info(
                        "brief [%d] %s (%s): OK in %.1fs (%d cards, %d questions)",
                        done_now,
                        ctx.bfs_id,
                        ctx.name,
                        elapsed,
                        len(payload["cards"]),
                        len(payload["questions"]),
                    )
                else:
                    failed += 1
                    log.warning(
                        "brief [%d] %s (%s): %s",
                        done_now,
                        ctx.bfs_id,
                        ctx.name,
                        "; ".join(errors),
                    )

        for bfs_id in bfs_ids:
            if limit is not None and submitted >= limit:
                break
            while len(in_flight) >= max_in_flight:
                drain_one()
            ctx = context.gather(read_db, bfs_id, rec.settings)
            if ctx is None:
                continue
            prev = done.get(bfs_id)
            if (
                prev is not None
                and prev[0] == ctx.docs_fingerprint
                and (prev[1] or not retry_failed)
            ):
                skipped += 1
                continue
            in_flight[pool.submit(_call_one, key, rec, ctx, pacer)] = ctx
            submitted += 1

        while in_flight:
            drain_one()

    return {"ok": ok, "failed": failed, "skipped": skipped}
