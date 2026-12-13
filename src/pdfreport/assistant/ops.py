"""The closed vocabulary of assistant edits: parse a model reply into typed operations and apply them to a draft.

Four operations exist (add_row, update_row, move_row, delete_row). Nothing else can be expressed, so a reply that asks
for anything else (publish, render, run SQL, write a file) is rejected before it reaches the draft.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from pdfreport.designer import codecs, schema, values
from pdfreport.designer.draft import CHART, LAYOUT, NOT_EDITABLE, Draft, Entry
from pdfreport.errors import RowError

OPS = {"add_row", "update_row", "move_row", "delete_row"}
POSITION = ("PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR")
FIXED = set(schema.KEY) | NOT_EDITABLE          # columns update_row may not change (moving a row is its own operation)
KEY_FIELDS = {"page", "frame", "order", "page_section"}


@dataclass(frozen=True)
class Op:
    name: str
    table: str
    key: dict[str, Any] | None = None
    columns: dict[str, Any] | None = None
    to: dict[str, Any] | None = None

    def as_json(self) -> dict:
        return {k: v for k, v in {"op": self.name, "table": self.table, "key": self.key, "columns": self.columns,
                                  "to": self.to}.items() if v is not None}


@dataclass(frozen=True)
class Envelope:
    ops: tuple[Op, ...]
    unsupported: tuple[str, ...]
    needs_input: tuple[str, ...]


def _dict(value: Any, where: str, allowed: set[str] | None = None) -> dict:
    if not isinstance(value, dict):
        raise RowError(f"{where}: expected an object")
    if allowed is not None and set(value) - allowed:
        raise RowError(f"{where}: unknown field(s) {sorted(set(value) - allowed)}")
    return value


def parse_envelope(data: Any, max_ops: int) -> Envelope:
    data = _dict(data, "reply", {"ops", "unsupported", "needs_input"})
    raw_ops = data.get("ops", [])
    if not isinstance(raw_ops, list) or len(raw_ops) > max_ops:
        raise RowError(f"ops: expected a list of at most {max_ops} operations")
    ops = []
    for i, raw in enumerate(raw_ops, start=1):
        where = f"ops[{i}]"
        raw = _dict(raw, where, {"op", "table", "key", "columns", "to"})
        if raw.get("op") not in OPS:
            raise RowError(f"{where}: 'op' must be one of {sorted(OPS)}, not {raw.get('op')!r}")
        if raw.get("table") not in (LAYOUT, CHART):
            raise RowError(f"{where}: 'table' must be 'layout' or 'chart'")
        op = Op(raw["op"], raw["table"], raw.get("key"), raw.get("columns"), raw.get("to"))
        if op.name != "add_row":
            _dict(op.key, f"{where}.key", KEY_FIELDS)
        if op.name in ("add_row", "update_row"):
            _dict(op.columns, f"{where}.columns")
        if op.name == "move_row":
            _dict(op.to, f"{where}.to", {"page", "frame", "order"})
        ops.append(op)
    texts = lambda k: tuple(str(x) for x in data.get(k, []))        # noqa: E731
    return Envelope(tuple(ops), texts("unsupported"), texts("needs_input"))


def parse_reply(text: str) -> Any:
    """The model's reply as JSON: the whole text, or a JSON object that ends the text after a short lead-in sentence.
    A ``` fence around it is allowed. Broken JSON is never repaired; it is an error and the model is asked again."""
    body = text.strip()
    if body.startswith("```"):
        body = body.split("\n", 1)[1] if "\n" in body else ""
        body = body.rsplit("```", 1)[0].strip()
    decoder = json.JSONDecoder()
    start = body.find("{") if not body.startswith(("{", "[")) else 0
    while start != -1:
        try:
            value, end = decoder.raw_decode(body, start)
            if not body[end:].strip():
                return value
        except ValueError:
            pass
        start = body.find("{", start + 1)
    raise RowError("the reply must be one JSON object (a tool call or the final answer) and nothing after it")


def fingerprint(draft: Draft) -> str:
    rows = sorted((e.table, json.dumps(e.data, sort_keys=True, default=str)) for e in draft.entries)
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()[:16]


def _find(draft: Draft, op: Op, where: str) -> Entry:
    key = op.key or {}
    missing = {"page", "frame", "order"} - set(key)
    if missing:
        raise RowError(f"{where}: key needs page, frame and order (missing {sorted(missing)})")
    same = lambda a, b: Decimal(str(a)) == Decimal(str(b))      # noqa: E731  (stored values may be text, Decimal or int)
    hits = [e for e in draft.entries if e.table == op.table and same(e.data["PAGE_NMBR"], key["page"])
            and same(e.data["FRM_NUM"], key["frame"]) and same(e.data["ROW_ORDR"], key["order"])
            and (key.get("page_section") in (None, e.data["PAGE_SUB_AREA_NM"]))]
    if not hits:
        raise RowError(f"{where}: no {op.table} row at page {key['page']}, frame {key['frame']}, order {key['order']}")
    if len(hits) > 1:
        raise RowError(f"{where}: {len(hits)} rows share that position; add page_section to the key")
    return hits[0]


def _merged(entry: Entry, column: str, value: Any) -> Any:
    """Object columns (frame, header text, logo...) take only the changed sub-fields; every other column is replaced."""
    if entry.table == LAYOUT and column in schema.OBJECTS and isinstance(value, dict):
        current = codecs.decode(column, entry.data.get(column)) or {}
        return {**current, **value}
    return value


def _apply_one(draft: Draft, op: Op, where: str) -> None:
    if op.name == "update_row":
        entry = _find(draft, op, where)
        if not op.columns:
            raise RowError(f"{where}: update_row needs at least one column")
        for column, value in op.columns.items():
            if column in FIXED:
                raise RowError(f"{where}: {column} cannot be updated (use move_row for page, frame and row)")
            draft.set_field(entry.id, column, values.coerce(entry.table, column, _merged(entry, column, value)))
    elif op.name == "move_row":
        entry = _find(draft, op, where)
        if entry.table != LAYOUT:
            raise RowError(f"{where}: only layout rows are moved; chart settings follow their image row")
        to = op.to or {}
        draft.move_row(entry.id, int(to.get("page", entry.data["PAGE_NMBR"])), int(to.get("frame", entry.data["FRM_NUM"])),
                       Decimal(str(to.get("order", entry.data["ROW_ORDR"]))))
    elif op.name == "delete_row":
        entry = _find(draft, op, where)
        if entry.table != LAYOUT:
            raise RowError(f"{where}: delete the image row; its chart settings go with it")
        draft.delete_row(entry.id)
    else:
        cols = dict(op.columns or {})
        if cols.get("PDF_SUB_AREA_NM") == draft.sub_area:
            del cols["PDF_SUB_AREA_NM"]               # harmless: it can only be the sub-area being edited
        bad = [c for c in cols if c in NOT_EDITABLE]
        if bad:
            raise RowError(f"{where}: {bad} are set by the system")
        missing = [c for c in ("PAGE_NMBR", "FRM_NUM", "ROW_ORDR") if c not in cols]
        if op.table == LAYOUT and "CMPNT_TYPE" not in cols:
            missing.append("CMPNT_TYPE")
        if missing:
            raise RowError(f"{where}: add_row needs {missing}")
        if "PAGE_SUB_AREA_NM" not in cols:
            same_page = [e for e in draft.entries if e.table == LAYOUT and str(e.data["PAGE_NMBR"]) == str(cols["PAGE_NMBR"])]
            cols["PAGE_SUB_AREA_NM"] = (same_page or draft.entries)[0].data["PAGE_SUB_AREA_NM"]
        draft.add_row(op.table, {c: values.coerce(op.table, c, v) for c, v in cols.items()})


def apply_ops(draft: Draft, ops: tuple[Op, ...]) -> None:
    """Apply all operations as one undo step. If one fails, the draft is left as it was and the error names the operation."""
    def run(d: Draft) -> None:
        for i, op in enumerate(ops, start=1):
            _apply_one(d, op, f"ops[{i}] {op.name}")
    draft.batch(run)


def trial(draft: Draft, ops: tuple[Op, ...]) -> Draft:
    """A copy of the draft with the operations applied; the original is untouched."""
    copy_ = copy.deepcopy(draft)
    apply_ops(copy_, ops)
    return copy_
