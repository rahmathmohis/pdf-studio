"""empty_space: a vertical gap."""
from __future__ import annotations

from reportlab.platypus import Spacer

from pdfreport.components.context import Context
from pdfreport.data.access import Result
from pdfreport.metadata.rows import LayoutRow


def build(row: LayoutRow, ctx: Context, width: float, result: Result | None) -> list:
    return [Spacer(1, float(row.need("space_height")))]
