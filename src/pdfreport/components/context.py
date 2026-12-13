"""What every component builder may use."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pdfreport.data.access import Runner
from pdfreport.metadata.repository import Repository


@dataclass(frozen=True)
class Context:
    runner: Runner
    repo: Repository
    images_dir: Path
    recorder: object | None = None       # Designer only: notes where each row is drawn
