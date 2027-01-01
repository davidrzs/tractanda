"""Storage for commune overview briefs in ``process.db``."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS commune_briefs (
    bfs_id INTEGER NOT NULL,
    prompt_version TEXT NOT NULL,
    model TEXT NOT NULL,
    docs_fingerprint TEXT NOT NULL,
    language TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    errors_json TEXT NOT NULL,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    elapsed_s REAL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (bfs_id, prompt_version)
);

CREATE TABLE IF NOT EXISTS commune_brief_translations (
    bfs_id INTEGER NOT NULL,
    language TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    source_run_id TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    model TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    errors_json TEXT NOT NULL,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    elapsed_s REAL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (bfs_id, language, prompt_version)
);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    return db


def existing_fingerprints(
    db: sqlite3.Connection, prompt_version: str
) -> dict[int, tuple[str, bool]]:
    """Return ``bfs_id -> (docs_fingerprint, is_valid)`` for one prompt version."""
    return {
        bfs_id: (fp, errs == "[]")
        for bfs_id, fp, errs in db.execute(
            "SELECT bfs_id, docs_fingerprint, errors_json FROM commune_briefs "
            "WHERE prompt_version = ?",
            (prompt_version,),
        )
    }


def save(
    db: sqlite3.Connection,
    *,
    bfs_id: int,
    prompt_version: str,
    model: str,
    docs_fingerprint: str,
    language: str,
    payload: dict[str, Any],
    errors: list[str],
    prompt_tokens: int | None,
    completion_tokens: int | None,
    elapsed_s: float,
    created_at: str,
) -> None:
    with db:
        db.execute(
            """
            INSERT OR REPLACE INTO commune_briefs (
                bfs_id, prompt_version, model, docs_fingerprint, language,
                payload_json, errors_json, prompt_tokens, completion_tokens,
                elapsed_s, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                bfs_id,
                prompt_version,
                model,
                docs_fingerprint,
                language,
                json.dumps(payload, ensure_ascii=False),
                json.dumps(errors, ensure_ascii=False),
                prompt_tokens,
                completion_tokens,
                elapsed_s,
                created_at,
            ),
        )


def summary_counts(db: sqlite3.Connection) -> list[tuple[str, str, int, int]]:
    """Per (prompt_version, model): total rows and valid rows."""
    return db.execute(
        """
        SELECT prompt_version, model, count(*),
               sum(CASE WHEN errors_json = '[]' THEN 1 ELSE 0 END)
        FROM commune_briefs
        GROUP BY prompt_version, model
        ORDER BY max(created_at) DESC
        """
    ).fetchall()


def existing_translations(
    db: sqlite3.Connection, prompt_version: str
) -> dict[tuple[int, str], tuple[str, bool]]:
    """Return ``(bfs_id, language) -> (source_hash, is_valid)`` for one translation version."""
    return {
        (bfs_id, language): (source_hash, errs == "[]")
        for bfs_id, language, source_hash, errs in db.execute(
            "SELECT bfs_id, language, source_hash, errors_json FROM commune_brief_translations "
            "WHERE prompt_version = ?",
            (prompt_version,),
        )
    }


def save_translation(
    db: sqlite3.Connection,
    *,
    bfs_id: int,
    language: str,
    prompt_version: str,
    source_run_id: str,
    source_hash: str,
    model: str,
    payload: dict[str, Any],
    errors: list[str],
    prompt_tokens: int | None,
    completion_tokens: int | None,
    elapsed_s: float,
    created_at: str,
) -> None:
    with db:
        db.execute(
            """
            INSERT OR REPLACE INTO commune_brief_translations (
                bfs_id, language, prompt_version, source_run_id, source_hash, model,
                payload_json, errors_json, prompt_tokens, completion_tokens,
                elapsed_s, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                bfs_id,
                language,
                prompt_version,
                source_run_id,
                source_hash,
                model,
                json.dumps(payload, ensure_ascii=False),
                json.dumps(errors, ensure_ascii=False),
                prompt_tokens,
                completion_tokens,
                elapsed_s,
                created_at,
            ),
        )


def translation_summary_counts(db: sqlite3.Connection) -> list[tuple[str, str, str, int, int]]:
    """Per (prompt_version, model, language): total rows and valid rows."""
    return db.execute(
        """
        SELECT prompt_version, model, language, count(*),
               sum(CASE WHEN errors_json = '[]' THEN 1 ELSE 0 END)
        FROM commune_brief_translations
        GROUP BY prompt_version, model, language
        ORDER BY max(created_at) DESC, language ASC
        """
    ).fetchall()
