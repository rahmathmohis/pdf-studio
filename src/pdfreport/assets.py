"""`pdfreport assets`: put the font files the reports need into assets/Fonts (they are not stored in git)."""
from __future__ import annotations

import shutil
from pathlib import Path

import matplotlib

from pdfreport.errors import ConfigError

CALIBRI = ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibril.ttf", "calibriz.ttf", "arial.ttf")
SYSTEM_FONT_DIRS = (Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/msttcorefonts"), Path("/Library/Fonts"))


def fetch_fonts(destination: Path) -> list[str]:
    """Copy Calibri and Arial from the system and DejaVu Sans from matplotlib. Returns what was copied or already there."""
    destination.mkdir(parents=True, exist_ok=True)
    done, missing = [], []
    bundled = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
    for name in CALIBRI + ("DejaVuSans.ttf",):
        target = destination / name
        if not target.is_file():
            sources = [bundled] if name == "DejaVuSans.ttf" else [d / name for d in SYSTEM_FONT_DIRS]
            source = next((s for s in sources if s.is_file()), None)
            if source is None:
                missing.append(name)
                continue
            shutil.copyfile(source, target)
        done.append(name)
    if missing:
        raise ConfigError(f"font files not found on this machine: {', '.join(missing)}; copy them into {destination}")
    return done
