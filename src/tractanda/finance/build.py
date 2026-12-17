"""The finance tables of the serving database, chosen from the imported finance jobs.

For each commune and year, `build` takes the newest task whose own years cover it (a task without
a window covers all), so a task run again for one window replaces that window only. When check-rows
left problems in that task, the year gets no figures until it runs again: an older task does not
stand in for it. A task check-rows never ran on (the agent stopped first) is no reading and is
passed over. A figure the agent recorded more than once (several documents, versions) becomes
one:

1. the adopted version before an unversioned figure, a supplementary budget and a proposal;
2. a figure from the year's own document before one from a comparison column;
3. the more precise printing (francs before thousands);
4. the newer document;
5. the first by sha256, so that a rebuild gives the same table.

Readings that differ by more than rounding are counted and logged, for review. The general
budget's result (scope `general`) becomes `result_general` when the job has no such key; figures
of an unknown scope are left out.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

log = logging.getLogger(__name__)

VERSION_ORDER = {"adopted": 0, "": 1, "supplementary": 2, "proposed": 3}
NOTE = (
    "Financial figures of budgets and accounts, read by a language-model agent from the documents "
    "of each commune (extract/finance) and copied as printed, each with its document and page; a "
    "deterministic checker verified that every figure is printed on its page, that signs follow "
    "the table's declared convention and that the stages add up. No person has checked them."
)


def same_figure(a: int, b: int, unit: int) -> bool:
    """Two readings, in hundredths, of one figure printed with different precision."""
    d = abs(a - b)
    if d <= 100 or d < unit * 100:
        return True
    return d < 100_000 and (abs(a) % 100_000 == 0 or abs(b) % 100_000 == 0)


def _chooser(process: sqlite3.Connection):
    """A function giving, for a commune and year, the task that supplies its figures, or None."""
    by_commune: dict[int, list[tuple]] = defaultdict(list)
    for job, task, bfs, lo, hi, problems, finished, imported in process.execute(
        "SELECT job, task, bfs_id, year_from, year_to, problems, coalesce(finished_at, ''), "
        "imported_at FROM finance_tasks"
    ):
        if problems is not None:  # None: check-rows never ran (the agent stopped), no reading
            by_commune[bfs].append((f"{finished} {imported}", job, task, lo, hi, problems))
    for tasks in by_commune.values():
        tasks.sort(reverse=True)  # newest first

    def chosen(bfs: int, year: int) -> tuple[str, str] | None:
        for _stamp, job, task, lo, hi, problems in by_commune.get(bfs, ()):
            if lo is None or lo <= year <= hi:
                return None if problems else (job, task)
        return None

    return chosen


def write(db: sqlite3.Connection, process_path: Path) -> None:
    """Fill finance_values, finance_years and the finance runs of the serving database."""
    if not process_path.exists():
        return
    with closing(sqlite3.connect(f"file:{process_path}?mode=ro", uri=True)) as process:
        if not process.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'finance_figures'"
        ).fetchone():
            return
        chosen = _chooser(process)
        tasks = {
            (job, task): (bfs, prompt, model, image, commit)
            for job, task, bfs, prompt, model, image, commit in process.execute(
                "SELECT job, task, bfs_id, prompt_version, model, image, git_commit "
                "FROM finance_tasks WHERE problems = 0"
            )
        }
        figures = [
            r
            for r in process.execute(
                "SELECT job, task, bfs_id, year, kind, scope, key, version, sha256, page, "
                "hundredths, unit, printed, std, own FROM finance_figures"
            )
            if chosen(r[2], r[3]) == (r[0], r[1])
        ]
        gaps = [
            r
            for r in process.execute(
                "SELECT job, task, bfs_id, year, kind, reason FROM finance_gaps"
            )
            if chosen(r[2], r[3]) == (r[0], r[1])
        ]

    communes = {r[0] for r in db.execute("SELECT bfs_id FROM communes")}
    dated = {
        sha: date or ""
        for sha, date in db.execute(
            "SELECT sha256, coalesce(date, listing_date, first_seen) FROM documents"
        )
    }
    runs: dict[str, dict] = {}

    def run_id(job: str, task: str) -> str:
        _, prompt, model, image, commit = tasks[(job, task)]
        rid = prompt or f"finance-{job}"
        entry = runs.setdefault(
            rid,
            {"model": model, "settings": {"jobs": set(), "image": image, "git_commit": commit}},
        )
        entry["settings"]["jobs"].add(job)
        return rid

    readings: dict[tuple, list[tuple]] = defaultdict(list)
    for (
        job,
        task,
        bfs,
        year,
        kind,
        scope,
        key,
        version,
        sha,
        page,
        h,
        unit,
        printed,
        std,
        own,
    ) in figures:
        if bfs not in communes or sha not in dated or scope == "unknown":
            continue
        if scope == "general":
            if key != "result":
                continue
            key = "result_general"
        # lower sorts first: the reading the table takes (a key recorded for the whole commune
        # before the same key taken from a table of the general budget)
        rank = (
            0 if scope == "total" else 1,
            VERSION_ORDER.get(version, 4),
            0 if own else 1,
            unit,
            1 if h % 100_000 == 0 else 0,
            "".join(chr(0x10FFFF - ord(c)) for c in dated[sha]),  # newer documents first
            sha,
        )
        readings[(bfs, year, kind, key)].append(
            (rank, h, printed, unit, sha, page, std, own, run_id(job, task))
        )
    conflicts = 0
    values = []
    for (bfs, year, kind, key), found in readings.items():
        found.sort(key=lambda r: r[0])
        best = found[0]
        if any(not same_figure(best[1], other[1], max(best[3], other[3])) for other in found[1:]):
            conflicts += 1
        values.append((bfs, year, kind, key, *best[1:]))
    db.executemany(
        "INSERT INTO finance_values (bfs_id, year, kind, key, hundredths, printed, unit, sha256, "
        "page, std, own, run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        values,
    )

    stds: dict[tuple, Counter] = defaultdict(Counter)
    for bfs, year, kind, *_rest, std, _own, _rid in values:
        stds[(bfs, year, kind)][std or "?"] += 1
    years = {yk: ("figures", counter.most_common(1)[0][0]) for yk, counter in stds.items()}
    for _job, _task, bfs, year, kind, reason in gaps:
        if bfs in communes:
            years.setdefault((bfs, year, kind), (reason, None))
    db.executemany(
        "INSERT INTO finance_years (bfs_id, year, kind, status, std) VALUES (?, ?, ?, ?, ?)",
        [(*yk, status, std) for yk, (status, std) in sorted(years.items())],
    )

    used = Counter(rid for *_, rid in values)
    docs_per_run: dict[str, set] = defaultdict(set)
    for v in values:
        docs_per_run[v[-1]].add(v[7])
    for rid, entry in sorted(runs.items()):
        if not used[rid]:
            continue
        settings = {**entry["settings"], "jobs": sorted(entry["settings"]["jobs"])}
        db.execute(
            "INSERT INTO runs (id, stage, model, settings, note, documents) VALUES (?, ?, ?, ?, ?, ?)",
            (
                rid,
                "finance",
                entry["model"],
                json.dumps(settings, sort_keys=True),
                NOTE,
                len(docs_per_run[rid]),
            ),
        )
    log.info(
        "build: finance %d figures for %d communes, %d year-kinds, %d with differing readings",
        len(values),
        len({v[0] for v in values}),
        len(years),
        conflicts,
    )
