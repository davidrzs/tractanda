"""``opencommune brief``: generate and inspect commune overview cards and questions."""

from __future__ import annotations

import logging
from contextlib import closing

import typer

from ..brief import record, store
from ..brief import run as brief_run
from ..config import settings

log = logging.getLogger(__name__)

app = typer.Typer(
    no_args_is_help=True,
    help="Commune overview cards and questions generated from redacted full text.",
)


@app.command("run")
def run_briefs(
    communes: list[int] = typer.Option(
        None, "--commune", "-c", help="Specific BFS IDs to process (repeatable)."
    ),
    limit: int | None = typer.Option(None, help="Maximum number of pending communes to run."),
    workers: int = typer.Option(10, min=1, max=32, help="Concurrent in-flight API requests."),
    rpm: float = typer.Option(14.0, min=0.0, help="Max request starts per minute (0 = unlimited)."),
    version: str = typer.Option(record.DEFAULT_VERSION, help="Committed prompt record version."),
    retry_failed: bool = typer.Option(False, help="Retry communes whose last run had errors."),
) -> None:
    """Generate commune overview briefs into process.db via SwissAI Structured Outputs."""
    api_key = (
        settings.swissai_research_api_key.get_secret_value()
        if settings.swissai_research_api_key
        else None
    )
    counts = brief_run.run(
        serving_path=settings.serving_db,
        fulltext_path=settings.fulltext_db,
        process_path=settings.process_db,
        version=version,
        communes=communes or None,
        limit=limit,
        workers=workers,
        rpm=rpm,
        retry_failed=retry_failed,
        api_key=api_key,
    )
    typer.echo(
        f"brief {version}: ok={counts['ok']} failed={counts['failed']} skipped={counts['skipped']}"
    )


@app.command("status")
def status() -> None:
    """Show how many commune briefs are stored in process.db per prompt version."""
    if not settings.process_db.exists():
        typer.echo("process.db does not exist yet.")
        return
    with closing(store.connect(settings.process_db)) as db:
        rows = store.summary_counts(db)
    if not rows:
        typer.echo("No commune briefs stored yet.")
        return
    for version, model, total, valid in rows:
        typer.echo(f"{version}  {model}  valid={valid}/{total}")
