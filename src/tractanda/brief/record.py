"""Prompt records for commune overview briefs.

A record is a folder ``prompts/<version>/`` with ``prompt.txt``, ``schema.json`` and
``settings.json``. The version is ``brief-`` followed by the first 12 hex chars of the SHA-256 of
the three files, so any byte change produces a new version. Nothing is sent with an uncommitted
record (AGENTS.md).
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

PROMPTS = Path(__file__).parent / "prompts"
PARTS = ("prompt.txt", "schema.json", "settings.json")
DEFAULT_VERSION = "brief-f5fab0bd4593"


class BriefSettings(BaseModel):
    """Request and context-selection settings for one brief prompt record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model: str
    base_url: str
    store: Literal[False]
    max_docs: int
    max_pages_per_doc: int
    max_chars: int


@dataclass(frozen=True)
class PromptRecord:
    version: str
    folder: Path
    prompt: str
    schema: dict
    settings: BriefSettings


def version_of(parts: dict[str, bytes]) -> str:
    digest = hashlib.sha256(b"\0".join(parts[name] for name in PARTS)).hexdigest()
    return f"brief-{digest[:12]}"


def versions(root: Path = PROMPTS) -> list[str]:
    if not root.exists():
        return []
    return sorted(
        p.name
        for p in root.iterdir()
        if p.is_dir() and not p.name.startswith("brief-tr-") and (p / PARTS[0]).exists()
    )


def load(version: str = DEFAULT_VERSION, root: Path = PROMPTS) -> PromptRecord:
    folder = root / version
    if not folder.is_dir():
        raise ValueError(f"no brief prompt record {version}; known: {', '.join(versions(root))}")
    parts = {name: (folder / name).read_bytes() for name in PARTS}
    if version_of(parts) != version:
        raise ValueError(f"the files in {folder} do not match their version")
    return PromptRecord(
        version=version,
        folder=folder,
        prompt=parts["prompt.txt"].decode(),
        schema=json.loads(parts["schema.json"]),
        settings=BriefSettings.model_validate_json(parts["settings.json"]),
    )


def register(prompt: Path, schema: Path, settings: Path, root: Path = PROMPTS) -> str:
    """Copy draft files into a new record and return its version."""
    parts = {
        "prompt.txt": prompt.read_bytes(),
        "schema.json": schema.read_bytes(),
        "settings.json": settings.read_bytes(),
    }
    BriefSettings.model_validate_json(parts["settings.json"])
    json.loads(parts["schema.json"])
    version = version_of(parts)
    folder = root / version
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in parts.items():
        (folder / name).write_bytes(content)
    return version


def require_committed(record: PromptRecord) -> None:
    """Refuse to send requests with a record that is not committed as-is in git."""
    for name in PARTS:
        path = record.folder / name
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", name],
            cwd=record.folder,
            capture_output=True,
            check=False,
        )
        changed = subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--", name],
            cwd=record.folder,
            capture_output=True,
            check=False,
        )
        if tracked.returncode != 0 or changed.returncode != 0:
            raise ValueError(f"{path} is not committed")
