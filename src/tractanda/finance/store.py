"""Finance extraction results in the processing database.

A Harbor job (`extract/finance`) leaves one trial folder per task: the rows the agent wrote
(`artifacts/workspace/rows.jsonl`), the documents of the task (`.meta/docs.json`, with their
sha256), the prompt version it was built with (`.meta/run.json`) and the checker's verdict
(`verifier/details.json`). `import_job` copies a job into the tables below, replacing what an
earlier import of the same job wrote. The tables hold paid results and the model's notes, so like
the classification answers they are never published as they are: `build` takes from them only the
figures of tasks the checker passed.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS finance_tasks (
    job TEXT NOT NULL,              -- the Harbor job, for example lu-sonnet2-2026-12-03
    task TEXT NOT NULL,             -- the commune and its window, for example 1024-2020_2024
    bfs_id INTEGER NOT NULL,
    year_from INTEGER,              -- the task's own years; NULL when it covers all of them
    year_to INTEGER,
    prompt_version TEXT,            -- instruction, keys and checker (.meta/run.json)
    git_commit TEXT,
    image TEXT,
    model TEXT,                     -- as Harbor ran it
    problems INTEGER,               -- check-rows problems left at the end; NULL without a verdict
    finished_at TEXT,
    imported_at TEXT NOT NULL,
    PRIMARY KEY (job, task)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS finance_figures (
    job TEXT NOT NULL,
    task TEXT NOT NULL,
    bfs_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    kind TEXT NOT NULL,             -- budget | accounts
    scope TEXT NOT NULL,            -- total | general | unknown
    key TEXT NOT NULL,              -- result, n30, f0_exp, ... (extract/finance/keys-deep.md)
    version TEXT NOT NULL,          -- proposed | adopted | supplementary; '' when there is one
    sha256 TEXT NOT NULL,           -- the document
    page INTEGER NOT NULL,
    hundredths INTEGER NOT NULL,    -- the value times 100: centimes, or the tax rate times 100
    unit INTEGER NOT NULL,          -- 1, 1000 or 1000000: the printed number times unit is the value
    printed TEXT NOT NULL,          -- the number as printed
    label TEXT,                     -- the row label as printed
    std TEXT,                       -- HRM2 | HRM1 | ?
    own INTEGER NOT NULL,           -- 0 when from a comparison column of a later document
    sign TEXT,                      -- as_printed | inverted | by_label
    grounding TEXT,                 -- line | page | number | image | none (check-rows)
    PRIMARY KEY (job, task, year, kind, scope, key, version, sha256)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS finance_gaps (
    job TEXT NOT NULL,
    task TEXT NOT NULL,
    bfs_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    kind TEXT NOT NULL,
    reason TEXT NOT NULL,           -- no_summary | unreadable | other_entity | not_financial
    note TEXT,
    PRIMARY KEY (job, task, year, kind)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS finance_notes (
    job TEXT NOT NULL,
    task TEXT NOT NULL,
    bfs_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    kind TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    note TEXT NOT NULL              -- the model's comment on a row; for review, never published
);
CREATE INDEX IF NOT EXISTS finance_figures_commune ON finance_figures (bfs_id, year, kind);
"""


@dataclass(frozen=True)
class Imported:
    tasks: int
    figures: int
    gaps: int
    unchecked: int  # tasks without a verdict, or with problems left


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    return db


def hundredths(value) -> int | None:
    """The value times 100, rounded to a whole number; None when it is not a number."""
    try:
        return int((Decimal(str(value)) * 100).to_integral_value())
    except (InvalidOperation, ValueError):
        return None


def _json(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def _trials(job: Path) -> Iterator[Path]:
    for trial in sorted(job.iterdir()):
        if trial.is_dir() and (trial / "config.json").exists():
            yield trial


def import_job(db: sqlite3.Connection, job: Path, now: str) -> Imported:
    """Copy one Harbor job into the finance tables, replacing an earlier import of it."""
    name = job.name
    tasks = figures = gaps = unchecked = 0
    with db:
        for table in ("finance_tasks", "finance_figures", "finance_gaps", "finance_notes"):
            db.execute(f"DELETE FROM {table} WHERE job = ?", (name,))
        for trial in _trials(job):
            config = json.loads((trial / "config.json").read_text())
            task_dir = Path(config["task"]["path"])
            task = task_dir.name
            ws = trial / "artifacts/workspace"
            meta = tomllib.loads((task_dir / "task.toml").read_text())["metadata"]
            bfs = int(meta["bfs_id"])
            docs = {d["id"]: d["sha256"] for d in _json(ws / ".meta/docs.json") or []}
            run = _json(ws / ".meta/run.json") or {}
            span = _json(ws / ".meta/years.json") or {}
            details = _json(trial / "verifier/details.json")
            result = _json(trial / "result.json") or {}
            problems = None if details is None else len(details.get("problems") or [])
            unchecked += problems != 0
            db.execute(
                "INSERT INTO finance_tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    name,
                    task,
                    bfs,
                    span.get("from"),
                    span.get("to"),
                    run.get("prompt_version"),
                    run.get("git_commit"),
                    run.get("image"),
                    (config.get("agent") or {}).get("model_name"),
                    problems,
                    result.get("finished_at"),
                    now,
                ),
            )
            tasks += 1
            grounding = {
                (f["year"], f["kind"], f["doc"], f.get("scope", "total"), f["key"]): f["grounding"]
                for f in (details or {}).get("figures", [])
                if "key" in f and "grounding" in f
            }
            rows_file = ws / "rows.jsonl"
            lines = rows_file.read_text().splitlines() if rows_file.exists() else []
            for line in lines:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(row, dict) or not isinstance(row.get("year"), int):
                    continue
                if "gap" in row:
                    db.execute(
                        "INSERT OR REPLACE INTO finance_gaps VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (name, task, bfs, row["year"], row["kind"], row["gap"], row.get("note")),
                    )
                    gaps += 1
                    continue
                sha = docs.get(row.get("doc"))
                if sha is None or not isinstance(row.get("fig"), dict):
                    continue
                scope = row.get("scope", "total")
                if row.get("note"):
                    db.execute(
                        "INSERT INTO finance_notes VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (name, task, bfs, row["year"], row["kind"], sha, row["note"]),
                    )
                for key, entry in row["fig"].items():
                    if not (isinstance(entry, list) and len(entry) == 4):
                        continue
                    value, page, printed, label = entry
                    h = hundredths(value)
                    if h is None or not isinstance(page, int):
                        continue
                    db.execute(
                        "INSERT OR REPLACE INTO finance_figures VALUES "
                        "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            name,
                            task,
                            bfs,
                            row["year"],
                            row["kind"],
                            scope,
                            key,
                            row.get("version") or "",
                            sha,
                            page,
                            h,
                            row.get("unit", 1),
                            str(printed),
                            label if isinstance(label, str) else None,
                            row.get("std"),
                            0 if row.get("own", True) is False else 1,
                            row.get("sign"),
                            grounding.get((row["year"], row["kind"], row["doc"], scope, key)),
                        ),
                    )
                    figures += 1
    log.info(
        "%s: %d tasks (%d unchecked or with problems), %d figures, %d gaps",
        name,
        tasks,
        unchecked,
        figures,
        gaps,
    )
    return Imported(tasks, figures, gaps, unchecked)
