"""One part of a report (a PDF sub-area): its pages become page templates plus a story of flowables."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from reportlab.platypus import FrameBreak, NextPageTemplate, PageBreak, PageTemplate

from pdfreport.components.context import Context
from pdfreport.components.registry import COMPONENTS
from pdfreport.errors import RowError
from pdfreport.layout.frames import Placed, place_frames
from pdfreport.layout.tracking import Tracked, row_key
from pdfreport.layout.frames_draw import BorderFrame, draw_borders, draw_header
from pdfreport.metadata.rows import LayoutRow, parse_layout_row
from pdfreport.metadata.settings import PageCfg, PageNumber, PdfSettings, read_settings

OVERFLOW_WIDTH = 545.0


@dataclass
class PartLayout:
    key: str = ""
    page_number: PageNumber | None = None     # this part numbers its own pages when set
    templates: list[PageTemplate] = field(default_factory=list)
    story: list = field(default_factory=list)
    pages: int = 0


def _keep_rows(rows: list[LayoutRow], ctx: Context) -> list[LayoutRow]:
    """Drop optional rows whose query returns nothing. A row with no query is kept."""
    kept = []
    for row in rows:
        if row.optional and row.sql.strip() and not ctx.runner.exists(row.sql, what=f"optional-row query of {row.where}"):
            continue
        kept.append(row)
    return kept


def _build_row(row: LayoutRow, ctx: Context, width: float) -> list:
    component = COMPONENTS.get(row.kind)
    if component is None:
        raise RowError(f"{row.where}: column CMPNT_TYPE has {row.kind!r}; known types: {', '.join(sorted(COMPONENTS))}")
    result = None
    if component.runs_query and row.sql.strip():
        result = ctx.runner.run(row.sql, what=f"content query of {row.where}")
    return component.build(row, ctx, width, result)


def _content(page: PageCfg, rows: list[LayoutRow], ctx: Context) -> dict[int, list]:
    """(flowable, is_table) per frame, built once. Frames are measured and placed from these same objects."""
    frames: dict[int, list] = {}
    for row in rows:
        if row.frame not in page.frames:
            raise RowError(f"{row.where}: frame {row.frame} has rows but no FRAME_CNFG")
        built = _build_row(row, ctx, page.frames[row.frame].width)
        if ctx.recorder is not None:
            key = row_key(row.page_sub_area, row.page, row.frame, row.order)
            built = [Tracked(f, key, ctx.recorder) for f in built]
        frames.setdefault(row.frame, []).extend((f, row.kind == "table") for f in built)
    return frames


def _heights(page: PageCfg, content: dict[int, list]) -> dict[int, float]:
    return {n: sum(f.wrap(page.frames[n].width, 10000)[1] for f, _ in items) for n, items in content.items()}


def _order(content: dict[int, list], page: PageCfg) -> list[int]:
    """Frames with content: full first, then right, then left, as the template lists them."""
    kind = lambda n: page.frames[n].frame_type
    return ([n for n in sorted(content) if kind(n) == "full"] + [n for n in sorted(content) if kind(n) == "right"]
            + [n for n in sorted(content) if kind(n) == "left"])


def _page_template(key, frames, header, borders):
    return PageTemplate(id=key, frames=frames, onPage=header, onPageEnd=borders)


def layout_part(ctx: Context, sub_area: str, key: str, settings_rows=None) -> PartLayout:
    """Build the templates and story for every page of `sub_area`. `key` keeps template ids unique across parts."""
    raw_rows = settings_rows or ctx.repo.layout(sub_area)
    settings: PdfSettings = read_settings(raw_rows)
    rows = _keep_rows([parse_layout_row(r) for r in raw_rows], ctx)
    images_dir: Path = ctx.images_dir
    texts = [(t, ctx.runner.run(t.sql, what=f"header text of {sub_area}").first) for t in settings.header_texts]
    texts = [(t, "" if v is None else str(v)) for t, v in texts]
    def header(canvas, doc):
        canvas._part_key = key          # lets the footer pass know which part a page belongs to
        draw_header(canvas, texts, settings.header_lines, settings.header_logo, images_dir)
    part = PartLayout(key=key, page_number=settings.page_number)
    for index, page in enumerate(settings.pages):
        page_rows = [r for r in rows if r.page_sub_area == page.name]
        if not page_rows:
            continue
        content = _content(page, page_rows, ctx)
        placed = place_frames(page, _heights(page, content), f"{sub_area} / {page.name}")
        _add_page(part, ctx, key, index, page, content, placed, header)
    return part


def _frame(page_key: str, p: Placed) -> BorderFrame:
    c = p.cfg
    return BorderFrame(p.x, p.y, c.width, p.height, f"{page_key}:{p.number}", c.border_width, c.border_color, c.border_sides)


def _add_page(part, ctx, key, index, page, content, placed, header) -> None:
    template_id = f"{key}:{page.name}"
    order = _order(content, page)
    frames = {n: _frame(template_id, placed[n]) for n in order}
    borders = lambda canvas, doc, fs=[frames[n] for n in sorted(frames)]: draw_borders(canvas, fs)
    part.templates.append(_page_template(template_id, list(frames.values()), header, borders))
    overflow = _overflow_templates(page, template_id, header, frames, order)
    part.templates.extend(overflow.values())
    if part.pages:
        part.story += [NextPageTemplate(template_id), PageBreak()]
    part.pages += 1
    lefts = [n for n in order if page.frames[n].frame_type == "left"]
    rights = [n for n in order if page.frames[n].frame_type == "right"]
    for position, number in enumerate(order):
        if position:
            part.story.append(FrameBreak())
        for flowable, is_table in content[number]:
            if is_table:
                target = ("left" if lefts and number == lefts[-1] else "right" if rights and number == rights[-1]
                          else "full" if position == len(order) - 1 else None)
                if target and target in overflow:
                    part.story.append(NextPageTemplate(overflow[target].id))
            part.story.append(flowable)


def _overflow_templates(page: PageCfg, template_id: str, header, frames: dict[int, BorderFrame], order) -> dict:
    """Where a table that does not fit continues: a full-height frame, per column when the page has two columns."""
    height = page.top_y - page.start_y
    last = page.frames[max(page.frames)] if page.frames else None
    sides = [n for n in order if page.frames[n].frame_type in ("left", "right")]
    two_columns = (any(page.frames[n].frame_type == "left" for n in sides)
                   and any(page.frames[n].frame_type == "right" for n in sides))
    specs = {}
    if two_columns:
        for kind in ("left", "right"):
            source = frames[[n for n in order if page.frames[n].frame_type == kind][-1]]
            specs[kind] = (source._x1, source._width, source.border_width, source.border_color, source.border_sides)
    else:
        bordered = [page.frames[n] for n in sorted(page.frames, reverse=True)
                    if page.frames[n].border_width > 0 and page.frames[n].border_sides]
        b = bordered[0] if bordered else None
        specs["full"] = (page.start_x, last.width if last else OVERFLOW_WIDTH, b.border_width if b else 0,
                         b.border_color if b else "black", b.border_sides if b else ())
    out = {}
    for kind, (x, width, bw, bc, bs) in specs.items():
        frame = BorderFrame(x, page.start_y, width, height, f"{template_id}:overflow_{kind}", bw, bc, tuple(bs))
        borders = lambda canvas, doc, f=frame: draw_borders(canvas, [f])
        out[kind] = _page_template(f"{template_id}:overflow_{kind}", [frame], header, borders)
    return out
