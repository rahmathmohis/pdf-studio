"""PDF-level and page-level settings read from the encoded layout columns."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from pdfreport.errors import RowError
from pdfreport.metadata.parse import json_cell

Raw = Mapping[str, Any]
SIDES = ("left", "right", "bottom", "top")


def _where(raw: Raw) -> str:
    return (f"{raw.get('PDF_SUB_AREA_NM')} / {raw.get('PAGE_SUB_AREA_NM')} / page {raw.get('PAGE_NMBR')} / "
            f"frame {raw.get('FRM_NUM')} / row {raw.get('ROW_ORDR')}")


def _cell(raw: Raw, column: str) -> Any:
    value = raw.get(column)
    return json_cell("" if value is None else str(value), _where(raw), column)


def _need(cfg: Mapping[str, Any], key: str, raw: Raw, column: str) -> Any:
    if key not in cfg:
        raise RowError(f"{_where(raw)}: column {column} is missing the key {key!r}")
    return cfg[key]


@dataclass(frozen=True)
class HeaderText:
    sql: str
    font_name: str
    font_size: float
    color: str
    x: float
    y_from_top: float
    align: str
    except_pages: tuple[int, ...] = ()      # PAGE_NMBR values of the pages that do not show this header text


@dataclass(frozen=True)
class HeaderLine:
    color: str
    thickness: float
    y_from_top: float
    x_start: float
    x_end: float
    except_pages: tuple[int, ...] = ()


@dataclass(frozen=True)
class HeaderLogo:
    image: str
    x: float
    y_from_top: float
    width: float
    height: float
    except_pages: tuple[int, ...] = ()


@dataclass(frozen=True)
class PageNumber:
    format: str
    font_name: str
    font_size: float
    color: str
    y: float
    x: float | None
    bold_numbers: bool = False


@dataclass(frozen=True)
class FrameCfg:
    frame_type: str            # full | left | right
    width: float
    gap: float
    height: float | None
    border_width: float
    border_color: str
    border_sides: tuple[str, ...]


@dataclass(frozen=True)
class PageCfg:
    name: str                  # PAGE_SUB_AREA_NM
    number: int
    start_x: float
    start_y: float
    top_y: float
    frames: dict[int, FrameCfg] = field(default_factory=dict)


@dataclass(frozen=True)
class PdfSettings:
    fonts: tuple[str, ...]
    page_number: PageNumber | None
    header_texts: tuple[HeaderText, ...]
    header_lines: tuple[HeaderLine, ...]
    header_logo: HeaderLogo | None
    pages: tuple[PageCfg, ...]


def _except_pages(cfg: Raw, raw: Raw, column: str) -> tuple[int, ...]:
    """`except_pages`: the pages (PAGE_NMBR) of the part that leave this header item out; a part's header shows on every page otherwise."""
    value = cfg.get("except_pages") or []
    try:
        return tuple(int(float(p)) for p in value)
    except (TypeError, ValueError):
        raise RowError(f"{_where(raw)}: column {column} key 'except_pages' must be a list of page numbers, found {value!r}") from None


def _header_text(cfg: Raw, raw: Raw) -> HeaderText:
    col = "HDR_TXT_CNFG"
    return HeaderText(sql=str(_need(cfg, "text", raw, col)), font_name=str(_need(cfg, "font_name", raw, col)),
                      font_size=float(_need(cfg, "font_size", raw, col)),
                      color=str(_need(cfg, "text_color", raw, col)), x=float(_need(cfg, "x_pos", raw, col)),
                      y_from_top=float(_need(cfg, "y_pos", raw, col)), align=str(cfg.get("align", "left")).lower(),
                      except_pages=_except_pages(cfg, raw, col))


def _header_line(cfg: Raw, raw: Raw) -> HeaderLine:
    col = "HDR_LINE_CNFG"
    return HeaderLine(color=str(_need(cfg, "color", raw, col)), thickness=float(_need(cfg, "thickness", raw, col)),
                      y_from_top=float(_need(cfg, "y_pos", raw, col)), x_start=float(_need(cfg, "x_start", raw, col)),
                      x_end=float(_need(cfg, "x_end", raw, col)), except_pages=_except_pages(cfg, raw, col))


def _frame(cfg: Raw) -> FrameCfg:
    height = cfg.get("frame_height")
    return FrameCfg(frame_type=str(cfg.get("frame_type", "full")).lower(), width=float(cfg.get("frame_width", 250)),
                    gap=float(cfg.get("gap", 10)), height=float(height) if height else None,
                    border_width=float(cfg.get("frame_border_width", 0)),
                    border_color=str(cfg.get("frame_border_color", "black")),
                    border_sides=tuple(cfg.get("frame_border_sides", SIDES)))


def _page(name: str, rows: Sequence[Raw]) -> PageCfg:
    pos = _cell(rows[0], "PAGE_POS_CNFG") or {}
    frames: dict[int, FrameCfg] = {}
    for raw in rows:
        number = int(raw["FRM_NUM"])
        cfg = _cell(raw, "FRAME_CNFG")
        if cfg and number not in frames:
            frames[number] = _frame(cfg)
    return PageCfg(name=name, number=int(rows[0]["PAGE_NMBR"]), start_x=float(pos.get("start_x", 20)),
                   start_y=float(pos.get("start_y", 25)), top_y=float(pos.get("page_top_y", 755)), frames=frames)


def read_settings(rows: Sequence[Raw]) -> PdfSettings:
    """Settings of one PDF sub-area. `rows` are its active metadata rows ordered by page, frame, row."""
    first = rows[0]
    fonts = _cell(first, "REQ_FONTS") or []
    numbering = _cell(first, "PAGE_NUM_CNFG") or {}
    page_number = None
    if numbering and numbering.get("format", "Page {current} of {total}"):
        page_number = PageNumber(format=numbering.get("format", "Page {current} of {total}"),
                                 font_name=numbering.get("font_name", "calibri"),
                                 font_size=float(numbering.get("font_size", 9)),
                                 color=numbering.get("text_color", "#000000"), y=float(numbering.get("y_pos", 20)),
                                 x=float(numbering["x_pos"]) if numbering.get("x_pos") is not None else None,
                                 bold_numbers=bool(numbering.get("bold_numbers", False)))
    texts, lines, logos = [], [], []
    for raw in rows:
        if cfg := _cell(raw, "HDR_TXT_CNFG"):
            texts.append(_header_text(cfg, raw))
        if cfg := _cell(raw, "HDR_LINE_CNFG"):
            lines.append(_header_line(cfg, raw))
        if cfg := _cell(raw, "HDR_LOGO_CNFG"):
            logos.append(HeaderLogo(image=str(_need(cfg, "header_image", raw, "HDR_LOGO_CNFG")),
                                    x=float(cfg.get("x_pos", 40)), y_from_top=float(cfg.get("y_pos", 970)),
                                    width=float(cfg.get("width", 90)), height=float(cfg.get("height", 30)),
                                    except_pages=_except_pages(cfg, raw, "HDR_LOGO_CNFG")))
    if len(logos) > 1:
        raise RowError(f"{first.get('PDF_SUB_AREA_NM')}: column HDR_LOGO_CNFG is set on {len(logos)} rows; only one logo is supported")
    by_page: dict[str, list[Raw]] = {}
    for raw in rows:
        by_page.setdefault(raw["PAGE_SUB_AREA_NM"], []).append(raw)
    pages = sorted((_page(name, group) for name, group in by_page.items()), key=lambda p: p.number)
    return PdfSettings(fonts=tuple(fonts), page_number=page_number, header_texts=tuple(texts),
                       header_lines=tuple(lines), header_logo=logos[0] if logos else None, pages=tuple(pages))
