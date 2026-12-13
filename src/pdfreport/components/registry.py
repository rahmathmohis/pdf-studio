"""Component type name -> builder. The suffix _optnl is handled by the row parser, not here."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from reportlab.platypus import Flowable

from pdfreport.components import box_text, images, spacer, table, text
from pdfreport.components.context import Context
from pdfreport.data.access import Result
from pdfreport.metadata.rows import LayoutRow

Builder = Callable[[LayoutRow, Context, float, "Result | None"], list[Flowable]]


@dataclass(frozen=True)
class Component:
    build: Builder
    runs_query: bool          # the row's QRY_TXT is run before building and its result passed in


COMPONENTS: dict[str, Component] = {
    "text": Component(text.build, True),
    "table": Component(table.build, True),
    "box_text": Component(box_text.build, True),
    "static_image": Component(images.build_static, True),
    "image": Component(images.build_chart, False),
    "empty_space": Component(spacer.build, False),
}
