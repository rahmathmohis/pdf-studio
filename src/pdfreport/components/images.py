"""image (a chart) and static_image (a picture file)."""
from __future__ import annotations

import io

from PIL import Image as PilImage
from reportlab.platypus import Image

from pdfreport.charts import parts
from pdfreport.charts.registry import CHARTS
from pdfreport.charts.spec import ChartSpec
from pdfreport.components.context import Context
from pdfreport.data.access import Result
from pdfreport.errors import RowError
from pdfreport.metadata.rows import LayoutRow

JPEG_QUALITY = 75


def jpeg(png: bytes) -> bytes:
    """The chart PNG as the JPEG the report embeds."""
    out = io.BytesIO()
    PilImage.open(io.BytesIO(png)).convert("RGB").save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True,
                                                      progressive=False)
    return out.getvalue()


def chart_spec(row: LayoutRow, ctx: Context, key: tuple[int, int, object], sql: str, sql2: str, width: float,
               height: float, cell_text: tuple[str, str] | None = None,
               cell_params: dict | None = None) -> ChartSpec:
    """The chart-metadata row for (page, frame, row order) of this layout row's page, plus the queries."""
    page, frame, order = key
    meta = ctx.repo.chart(row.sub_area, row.page_sub_area, page, frame, order)
    if meta is None:
        raise RowError(f"{row.where}: no chart metadata row for page {page}, frame {frame}, row {order} "
                       "in CRCA_DX_AUDT_PDF_GRPH_MTDT_STG")
    where = f"{row.where} (chart row {page}/{frame}/{order})"
    runner = ctx.runner
    return ChartSpec(meta=meta, where=where, sub_area=row.sub_area, page_sub_area=row.page_sub_area,
                     primary_sql=sql, secondary_sql=sql2, width_pt=width, height_pt=height, cell_text=cell_text,
                     cell_params=cell_params or {},
                     query=lambda q, extra=None: runner.run(q, extra, what=f"chart query of {where}").rows)


def render_noted(chart, spec: ChartSpec, ctx: Context):
    """(png, parts): the chart picture and, for the Designer only, where each drawn element sits in it."""
    if ctx.recorder is None:
        return chart(spec), []
    with parts.collecting() as found:
        png = chart(spec)
    return png, list(found)


def build_chart(row: LayoutRow, ctx: Context, width: float, result: Result | None) -> list:
    kind = row.need("image_type")
    chart = CHARTS.get(kind)
    if chart is None:
        raise RowError(f"{row.where}: column IMG_TYP has {kind!r}; known chart types: {', '.join(sorted(CHARTS))}")
    w, h = float(row.need("image_width_pt")), float(row.need("image_height_pt"))
    spec = chart_spec(row, ctx, (row.page, row.frame, row.order), row.sql, row.sql2, w, h)
    png, found = render_noted(chart, spec, ctx)
    if png is None:
        return []
    image = Image(io.BytesIO(jpeg(png)), width=w, height=h)
    image.chart_parts = found
    image.hAlign = (row.h_align.strip() or "CENTER").upper()
    return [image]


def build_static(row: LayoutRow, ctx: Context, width: float, result: Result | None) -> list:
    if result is None or not result.rows or not str(result.first).strip():
        return []
    path = ctx.images_dir / str(result.first)
    if not path.is_file():
        raise RowError(f"{row.where}: image file {path.name} is not in {ctx.images_dir}")
    image = Image(str(path), width=float(row.need("image_width")), height=float(row.need("image_height")))
    image.hAlign = (row.h_align.strip() or "CENTER").upper()
    return [image]
