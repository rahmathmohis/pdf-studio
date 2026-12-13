"""IMG_TYP name -> chart function. Adding a chart type means one module and one line here."""
from __future__ import annotations

from collections.abc import Callable

from pdfreport.charts import area, bar, horizontal, rect
from pdfreport.charts.spec import ChartSpec

ChartFn = Callable[[ChartSpec], "bytes | None"]   # PNG bytes at 85 dpi, or None when there is nothing to draw
CHARTS: dict[str, ChartFn] = {
    "bar_graph": bar.render,
    "area_graph": area.render,
    "rect_graph": rect.render,
    "hrzntl_graph": horizontal.render,
}
