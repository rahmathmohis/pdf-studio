"""Frame positions for one page: full, left and right frames stacked from the top of the page."""
from __future__ import annotations

from dataclasses import dataclass

from pdfreport.errors import RowError
from pdfreport.metadata.settings import FrameCfg, PageCfg


@dataclass(frozen=True)
class Placed:
    number: int
    cfg: FrameCfg
    x: float
    y: float
    height: float


def place_frames(page: PageCfg, content: dict[int, float], where: str) -> dict[int, Placed]:
    """Positions from the frame settings and the measured content heights.

    A frame's height is its configured frame_height, else its content height capped at the room left, else the room left.
    """
    placed: dict[int, Placed] = {}
    top = page.top_y
    left_info: dict | None = None
    right_top: float | None = None
    right_bottom: float | None = None
    for number in sorted(page.frames):
        cfg = page.frames[number]
        room = (right_top if cfg.frame_type == "right" and right_top is not None else top) - page.start_y
        if cfg.height:
            height = cfg.height
        elif number in content:
            height = min(content[number], room)
        else:
            height = room
        if cfg.frame_type == "full":
            x, y = page.start_x, top - height
            top = y - cfg.gap
            left_info = right_top = right_bottom = None
        elif cfg.frame_type == "left":
            x = page.start_x
            if left_info and right_bottom is not None:
                top = min(left_info["bottom"], right_bottom) - cfg.gap
            y = top - height
            left_info = {"x": x, "width": cfg.width, "top": top, "gap": cfg.gap, "bottom": y}
            right_top, right_bottom = top, None
            top = y - cfg.gap
        elif cfg.frame_type == "right":
            if left_info:
                x = left_info["x"] + left_info["width"] + left_info["gap"]
                if right_top is not None:
                    y = right_top - height
                    right_top = y - cfg.gap
                else:
                    y = left_info["top"] - height
                right_bottom = y
            else:
                x, y = page.start_x, top - height
                top = y - cfg.gap
        else:
            raise RowError(f"{where}: column FRAME_CNFG frame {number} has frame_type {cfg.frame_type!r}; use full, left or right")
        placed[number] = Placed(number, cfg, x, max(y, page.start_y), height)
    _check_columns(placed, content, page, where)
    return placed


def _check_columns(placed: dict[int, Placed], content: dict[int, float], page: PageCfg, where: str) -> None:
    """A left/right pair taller than the room under it would need a new page, which is not supported."""
    pending = None
    for number in sorted(placed):
        kind = placed[number].cfg.frame_type
        if kind == "left":
            pending = number
        elif kind == "right" and pending is not None:
            left = placed[pending]
            room = left.y + left.height - page.start_y
            need = max(content.get(pending, 0), content.get(number, 0))
            if need > room:
                raise RowError(f"{where}: frames {pending} and {number} need {need:.0f} pt but only {room:.0f} pt are "
                               "left; moving a left/right pair to a new page is not supported")
            pending = None
