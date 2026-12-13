"""Make the report fonts known to matplotlib."""
from __future__ import annotations

from pathlib import Path

from matplotlib import font_manager

from pdfreport.errors import ConfigError


def register_fonts(directory: Path) -> int:
    """Register every .ttf in `directory` with matplotlib. Safe to call repeatedly.

    Returns the number of files newly registered. A missing directory or a directory without
    fonts is an error: charts would silently fall back to DejaVu Sans, which has other metrics.
    """
    directory = Path(directory)
    files = sorted(directory.glob("*.ttf")) if directory.is_dir() else []
    if not files:
        raise ConfigError(f"No .ttf fonts found in {directory}")
    known = {Path(entry.fname).resolve() for entry in font_manager.fontManager.ttflist}
    added = 0
    for path in files:
        if path.resolve() not in known:
            font_manager.fontManager.addfont(str(path))
            added += 1
    return added
