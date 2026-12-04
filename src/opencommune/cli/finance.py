"""`opencommune finance`: the financial figures read by the extraction in `extract/finance`.

`import` copies Harbor jobs into the processing database; `build` takes the figures from there.
"""

from __future__ import annotations

from contextlib import closing
from pathlib import Path

import typer

from ..config import settings
from ..finance import store
from .common import now

app = typer.Typer(
    no_args_is_help=True,
    help="Financial figures of budgets and accounts, read by the extraction in extract/finance.",
)


@app.command("import")
def import_jobs(
    jobs: list[Path] = typer.Argument(..., help="Harbor job folders (runs/harbor-finance/jobs/…)"),
) -> None:
    """Copy Harbor finance jobs into the processing database, replacing earlier imports of them."""
    with closing(store.connect(settings.process_db)) as db:
        for job in jobs:
            if not job.is_dir():
                raise typer.BadParameter(f"{job} is not a folder")
            store.import_job(db, job, now())
