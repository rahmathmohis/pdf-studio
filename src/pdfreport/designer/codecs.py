"""Turn stored column text into form values and back, so nobody types JSON. Unknown keys survive a round trip."""
from __future__ import annotations

import json
from typing import Any

from pdfreport.designer import schema
from pdfreport.errors import RowError

EXTRA = "_extra"      # keys the form does not know are kept here and written back unchanged


def _load(column: str, text: str | None) -> Any:
    if text is None or not str(text).strip():
        return None
    try:
        return json.loads(text)
    except ValueError as exc:
        raise RowError(f"{column}: stored text is not valid ({exc})") from None


def _num(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, str):
        return value
    try:
        number = float(value)
    except ValueError:
        raise RowError(f"'{value}' is not a number") from None
    return int(number) if number.is_integer() else number


def _range(value: Any) -> str:
    return ",".join(str(v) for v in value) if isinstance(value, list) else ("" if value is None else str(value))


def _parse_range(text: Any) -> Any:
    text = str(text).strip()
    if not text:
        return None
    if text == "data":
        return "data"
    parts = [_num(p.strip()) for p in text.split(",")]
    return parts[0] if len(parts) == 1 else parts


def _decode_dynamic(text: str | None) -> Any:
    """Three stored forms (row rules, cell rules, formats) plus the 'Y' flag, as one tagged value."""
    if text is None or not text.strip():
        return None
    if text.strip() == "Y":
        return {"mode": "flag"}
    data = _load("TBL_STYL_DYNMC", text)
    if not isinstance(data, dict):
        return None
    rules = lambda m: [{"when": k, "text": v} for k, v in m.items()]      # noqa: E731
    if "row_rules" in data:
        known = {"row_rules"}
        out = {"mode": "row", "rules": [{**r, "row_range": _range(r.get("row_range"))} for r in data["row_rules"]]}
    elif "format" in data:
        known = {"column", "format"}
        out = {"mode": "format", "column": data.get("column"), "rules": rules(data["format"])}
    else:
        known = {"column", "columns", "conditions"}
        cols = data["columns"] if "columns" in data else [data.get("column")]
        out = {"mode": "cell", "columns": cols, "single": "columns" not in data, "rules": rules(data.get("conditions", {}))}
    extra = {k: v for k, v in data.items() if k not in known}
    return {**out, **({EXTRA: extra} if extra else {})}


def _encode_dynamic(value: dict) -> str | None:
    mode = value.get("mode")
    extra = value.get(EXTRA, {})
    pairs = {r["when"]: r["text"] for r in value.get("rules", []) if r.get("when") and r.get("text")}
    if mode == "flag":
        return "Y"
    if mode == "row":
        rules = [{**r, "condition_column": int(_num(r.get("condition_column", 0))),
                  "row_range": _parse_range(r.get("row_range"))} for r in value.get("rules", []) if r.get("condition_value")]
        for r in rules:
            if r["row_range"] is None:
                del r["row_range"]
        return json.dumps({"row_rules": rules, **extra}) if rules else None
    if mode == "format":
        return json.dumps({"column": int(_num(value["column"])), "format": pairs, **extra}) if pairs else None
    if mode == "cell":
        cols = [int(_num(c)) for c in value.get("columns", []) if str(c).strip() != ""]
        if not pairs or not cols:
            return None
        head = {"column": cols[0]} if value.get("single") and len(cols) == 1 else {"columns": cols}
        return json.dumps({**head, "conditions": pairs, **extra})
    return None


def _decode_secondary(text: str | None) -> Any:
    """QRY_TXT_SCNDRY holds either one SELECT or a JSON map of named queries (cost_zones, color_thresholds, ...)."""
    if text is None or not text.strip() or text.strip() == "null":
        return None
    if text.lstrip().startswith("{"):
        return {"mode": "named", "queries": [{"name": k, "sql": v} for k, v in _load("QRY_TXT_SCNDRY", text).items()]}
    return {"mode": "sql", "sql": text}


def named_queries(value: Any) -> list[str]:
    """Every SELECT inside a decoded QRY_TXT_SCNDRY value (for validation)."""
    if not value:
        return []
    return [q["sql"] for q in value["queries"]] if value["mode"] == "named" else [value["sql"]]


def decode(column: str, text: str | None) -> Any:
    """Stored text -> value for the form (dict, list, or the text itself)."""
    if column in schema.OBJECTS:
        data = _load(column, text)
        if data is None:
            return None
        known = {f["name"] for f in schema.OBJECTS[column]}
        out = {k: v for k, v in data.items() if k in known}
        extra = {k: v for k, v in data.items() if k not in known}
        return {**out, **({EXTRA: extra} if extra else {})}
    if column in schema.LISTS:
        return _load(column, text) or []
    if column == "TBL_STYL":
        return [r for r in (text or "").split("~") if r.strip()]
    if column == "TBL_STYL_DYNMC":
        return _decode_dynamic(text)
    if column == "QRY_TXT_SCNDRY":
        return _decode_secondary(text)
    if column == "IMG_CLMNS_PARAMS":
        data = _load(column, text)
        if not data:
            return None
        return [{"column": k, **v} for k, v in data.items()]
    return text


def encode(column: str, value: Any) -> str | None:
    """Form value -> text to store. Empty means NULL."""
    if value in (None, "", [], {}):
        return None
    if column in schema.OBJECTS:
        value = dict(value)
        extra = value.pop(EXTRA, {})
        kinds = {f["name"]: f["kind"] for f in schema.OBJECTS[column]}
        clean = {}
        for key, v in value.items():
            if v in (None, "") or (key == "except_pages" and not v):
                continue
            kind = kinds.get(key)
            clean[key] = _num(v) if kind == "number" else (bool(v) if kind == "bool" else v)
        return json.dumps({**clean, **extra}) if clean or extra else None
    if column in schema.LISTS:
        items = [str(v) for v in value]          # blanks are kept: a table header may start with an empty label
        return json.dumps(items) if any(i.strip() for i in items) else None
    if column == "TBL_STYL":
        return "~".join(r.strip() for r in value if r.strip())
    if column == "TBL_STYL_DYNMC":
        return _encode_dynamic(value)
    if column == "QRY_TXT_SCNDRY":
        if value.get("mode") == "named":
            return json.dumps({q["name"]: q["sql"] for q in value["queries"] if q.get("name")}) if value["queries"] else None
        return value.get("sql") or None
    if column == "IMG_CLMNS_PARAMS":
        out = {}
        for cell in value:
            cell = dict(cell)
            key = str(cell.pop("column", "")).strip()
            if not key:
                raise RowError("IMG_CLMNS_PARAMS: every chart cell needs a column number")
            kinds = {f["name"]: f["kind"] for f in schema.CELL_FIELDS}
            out[key] = {k: (_num(v) if kinds.get(k) in ("int", "number") else v) for k, v in cell.items() if v not in (None, "")}
        return json.dumps(out)
    return str(value)
