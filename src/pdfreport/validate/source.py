"""The Snowflake "expected" side: contracts, audit dates, component rows and
per-area expected values, all through `data.access.Runner` (compile -> check_read_only
-> bind -> execute). No raw string-replace SQL and no eval: placeholders in stored
queries become bound parameters; the read-only guard rejects anything else.
"""
from __future__ import annotations

import json
import re
from typing import Any, Mapping

from pdfreport.data.access import Runner
from pdfreport.errors import QueryError
from pdfreport.validate.model import ComponentExpected, ProviderContract, Table

_TABLE_COMPONENTS = {"TABLE", "TABLE_OPTL"}


# ── row helpers ─────────────────────────────────────────────────────────────────

def _component_type(row: Mapping[str, Any], comp) -> str:
    return str(row.get(comp.filter_col, "") or "").strip().upper()


def _header_list(text: str):
    """A header-label cell is a JSON list or a Python literal list; anything else raises ValueError."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        import ast
        try:
            return ast.literal_eval(text)
        except (SyntaxError, ValueError):
            raise ValueError("not a list") from None


def _filter_rows(mtdt_rows: list[Mapping[str, Any]], comp) -> list[tuple[int, Mapping[str, Any]]]:
    wanted = {t.upper() for t in comp.component_types}
    return [(i, r) for i, r in enumerate(mtdt_rows) if not wanted or _component_type(r, comp) in wanted]


def _clean_cell(value, row_idx: int, col_idx: int, comp) -> str:
    cell = str(value) if value is not None else ""
    for rule in _cell_rules(comp.cell_cleanup, row_idx, col_idx):
        try:
            cell = re.sub(rule["pattern"], rule.get("replace", ""), cell)
        except re.error:
            continue
    stripped = cell.strip()
    for rule in comp.value_filter:
        try:
            if re.fullmatch(rule.get("match", ""), stripped):
                return rule.get("replace", "")
        except re.error:
            continue
    return cell


def _cell_rules(cell_cleanup: dict, row_idx: int, col_idx: int) -> list[dict]:
    rules = (cell_cleanup or {}).get(str(row_idx), {}).get(str(col_idx))
    if not rules:
        return []
    return list(rules) if isinstance(rules, list) else [rules]


# ── contracts / audit / metadata ────────────────────────────────────────────────

def iter_provider_contracts(runner: Runner, profile, tin: str, period: Mapping[str, str] | None = None,
                            ) -> list[ProviderContract]:
    """Run the execution rule and return deduped (provider, contract) rows.

    `period` may carry msrmnt_prd_strt_dt / run_prd_end_dt; blank values keep the
    report-date rule (as the renderer's template does).
    """
    if profile.execution is None:
        raise QueryError(f"profile {profile.name}: no [execution] section to run the provider query")
    values = {"temp_prov_tin": tin, "msrmnt_prd_strt_dt": "", "run_prd_end_dt": ""}
    values.update({k: str(v) for k, v in (period or {}).items() if v is not None})
    result = runner.with_values(**values).run(profile.execution.sql(), what="provider/contract query")
    contracts = [_row_to_contract(row, result.columns) for row in result.rows if row]
    return _dedup(contracts, profile.execution.dedup_cols)


def _row_to_contract(row: tuple, columns: list[str]) -> ProviderContract:
    def cell_gn(normalised: str) -> str:
        key = next((c for c in columns if _norm(c) == normalised), None)
        return str(row[columns.index(key)]) if key is not None and row[columns.index(key)] is not None else ""

    _norm = lambda c: c.lower().replace("_", "")   # noqa: E731 - tiny normaliser helper
    return ProviderContract(
        tin=cell_gn("prncplacctblprovtin") or "",
        prov_nm=cell_gn("prncplacctblprovnm"),
        cntrct_id=cell_gn("cntrctid"),
        cntrct_nm=cell_gn("cntrctnm"),
        cntrct_shrt_nm=cell_gn("cntrctshrtnm"),
        msrmnt_prd_strt_dt=cell_gn("msrmntprdstrtdt"),
        cntrct_seq_nbr=cell_gn("cntrctsqncnbr"),
        run_prd_end_dt=cell_gn("runprdenddt"),
        epsd_infrmtnl_ind=cell_gn("epsdinfrmtnlind"),
    )


def _dedup(contracts: list[ProviderContract], cols: list[str]) -> list[ProviderContract]:
    keys: dict[str, ProviderContract] = {}
    for pc in contracts:
        key = "|".join(_dc(pc, c) for c in cols) if cols else pc.key()
        keys.setdefault(key, pc)
    return list(keys.values())


def _dc(pc: ProviderContract, column: str) -> str:
    """Map a DB column name (e.g. PRNCPL_ACCTBL_PROV_TIN) to a ProviderContract field."""
    normalised = column.lower().replace("_", "")
    for attr in pc.__dataclass_fields__:
        if attr.lower().replace("_", "") == normalised:
            return str(getattr(pc, attr) or "")
    # Fall back to the provider identity when the DB name has no direct field
    # (e.g. the TIN aliases PRNCPL_ACCTBL_PROV_TIN -> tin).
    if normalised in {"prncplacctblprovtin", "provtin"}:
        return str(pc.tin or "")
    if normalised in {"msrmntprdstrtdt"}:
        return str(pc.msrmnt_prd_strt_dt or "")
    if normalised in {"cntrctseqnbr"}:
        return str(pc.cntrct_seq_nbr or "")
    return str(getattr(pc, column.lower(), "") or "")


def audit_dates(runner: Runner, profile) -> dict[str, str]:
    """First row of the explicit audit SQL, mapped through the configured columns."""
    if profile.audit is None:
        return {}
    result = runner.run(profile.audit.sql, what="audit dates")
    if not result.rows:
        return {}

    def value(col: str) -> str:
        for i, name in enumerate(result.columns):
            if name.lower() == col.lower():
                return "" if result.rows[0][i] is None else str(result.rows[0][i])
        return ""

    return {"load_dtm": value(profile.audit.load_dtm_col), "rpt_dt": value(profile.audit.rpt_dt_col)}


def fetch_metadata(runner: Runner, profile, area=None) -> list[dict[str, Any]]:
    """Rows of the component metadata table (legacy MTDTA_QRY_RULE_TXT), as dicts.

    The profile's SQL is scoped to one area through the bound `{area}` value, as the legacy rule
    selected the rows of one processing area. Row positions (skip_indices, row_filtering) count
    inside that area."""
    if profile.metadata is None:
        return []
    extra = {"area": area.name} if area is not None else None
    result = runner.run(profile.metadata.sql, extra=extra, what=f"component metadata{' of ' + area.name if area is not None else ''}")
    return [dict(zip(result.columns, row)) for row in result.rows]


def contract_values(pc: ProviderContract) -> dict[str, str]:
    """The run values the renderer binds for one contract (report.py `_contracts` + `base`)."""
    return {"temp_prov_tin": pc.tin, "temp_prov_nm": pc.prov_nm, "temp_cntrct_id": pc.cntrct_id,
            "temp_cntrct_nm": pc.cntrct_nm, "temp_cntrct_shrt_nm": pc.cntrct_shrt_nm,
            "msrmnt_prd_strt_dt": pc.msrmnt_prd_strt_dt, "cntrct_seq_nbr": pc.cntrct_seq_nbr,
            "run_prd_end_dt": pc.run_prd_end_dt, "epsd_infrmtnl_ind": pc.epsd_infrmtnl_ind or "N"}


# ── per-area expected values ────────────────────────────────────────────────────

def area_expected(runner: Runner, profile, area, mtdt_rows: list[Mapping[str, Any]],
                  extra: Mapping[str, str] | None = None) -> ComponentExpected:
    """Build the expected side of one area from its component specs and the metadata
    rows: joined text chunks for text/header_text, structured Tables for tables,
    header sets for table_headers. Every query goes through the Runner (guarded)."""
    text_chunks: list[str] = []
    tables: list[Table] = []
    header_sets: list[list[str]] = []
    owned: set[int] = set()
    for comp in area.components:
        if comp.enabled and comp.kind == "tables":
            for row_idx, table in _fetch_tables(runner, _filter_rows(mtdt_rows, comp), comp, extra):
                tables.append(table)
                owned.add(row_idx)
    for comp in area.components:
        if not comp.enabled:
            continue
        rows = _filter_rows(mtdt_rows, comp)
        if comp.kind in ("text", "header_text"):
            chunk = _fetch_text(runner, rows, comp, extra, skip_rows=owned)
            if chunk:
                text_chunks.append(chunk)
        elif comp.kind == "table_headers":
            header_sets.extend(_fetch_table_headers(runner, rows, comp, extra))
    header = _header_chunks(runner, area, extra)
    if header and any(c.kind in ("text", "header_text") for c in area.components):
        text_chunks.insert(0, header)           # the running header is drawn onto the page first
    text = " ".join(text_chunks).strip() if text_chunks else None
    owned_text: dict[int, str] = {}
    for comp in area.components:
        if comp.enabled and comp.kind in ("text", "header_text") and owned:
            mine = [(i, r) for i, r in _filter_rows(mtdt_rows, comp) if i in owned]
            for i, r in mine:
                owned_text[i] = (owned_text.get(i, "") + " " + _fetch_text(runner, [(i, r)], comp, extra)).strip()
    return ComponentExpected(text=text, tables=tables or None, table_headers=header_sets or None,
                             owned_text=owned_text or None, header=header if text_chunks and header else "")


def _header_chunks(runner: Runner, area, extra) -> str:
    """What the page's running header texts say: each item's first cell, once per page of the section."""
    comp = next((c for c in area.components if c.kind in ("text", "header_text")), None)
    if comp is None or not area.header_sql:
        return ""
    items: list[str] = []
    for sql in area.header_sql:
        result = runner.run(sql, extra=extra, what=f"header text of {area.name}")
        if result.rows and result.first is not None and str(result.first).strip():
            items.append(comp.cleanup.apply(str(result.first)).strip())
    return " ".join(items * (1 + area.extra_pages)).strip()


def _header_labels(runner: Runner, row: Mapping, comp, extra) -> list[str]:
    """The header labels a table row draws: a literal list, or the first column of a SELECT; [] when it has none."""
    value = row.get(comp.header_col)
    if value is None or not str(value).strip():
        return []
    raw = str(value).strip()
    try:
        parsed = _header_list(raw)
    except ValueError:
        if raw.upper().startswith("SELECT"):
            return [str(r[0]) for r in runner.run(raw, extra=extra, what="table headers query").rows if r]
        return [raw]
    return [str(item) for item in parsed] if isinstance(parsed, list) else [raw]


def _widths(row: Mapping) -> list[float | None]:
    """CLM_WDTH as the renderer reads it: comma separated points, `*` = share of what is left (None)."""
    out: list[float | None] = []
    for part in str(row.get("CLM_WDTH") or "").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(None if part == "*" else float(part))
        except ValueError:
            return []
    return out


def _drawn(row: Mapping, comp, row_idx: int, columns: list[str], labels: list[str]) -> tuple[list[int], list[str]]:
    """Indices of the result columns the renderer actually draws, and their header labels.

    A zero-width column (CLM_WDTH) is a helper for the style rules and is never visible; row_filtering drops columns
    by position; fewer labels than columns means the renderer prepends a blank one (components/table.py)."""
    widths = _widths(row)
    visible = {i for i in range(len(columns)) if not (len(widths) == len(columns) and widths[i] == 0)}
    wanted = set(_apply_row_filter(list(range(len(columns))), comp.row_filtering.get(str(row_idx), [])))
    keep = [i for i in range(len(columns)) if i in visible and i in wanted]
    aligned = ([""] + labels) if labels and len(labels) < len(columns) else labels
    return keep, ([aligned[i] for i in keep] if len(aligned) == len(columns) else [])


def _fetch_text(runner: Runner, rows: list[tuple[int, Mapping]], comp, extra, skip_rows=frozenset()) -> str:
    """Everything the rows draw as text, in row order: a text row's cells; a table row's header labels, then its cells.

    `skip_rows` are the tables the structured table check owns: their cells are not drawn into the text expectation
    because the page side leaves exactly those tables out."""
    chunks: list[str] = []
    for row_idx, row in rows:
        if (comp.skip_indices and row_idx in comp.skip_indices) or row_idx in skip_rows:
            continue
        query = str(row.get(comp.query_col, "") or "").strip()
        is_table = _component_type(row, comp) in _TABLE_COMPONENTS
        labels = _header_labels(runner, row, comp, extra) if is_table else []
        result = runner.run(query, extra=extra, what=f"{comp.kind} component {row_idx}") if query else None
        keep, shown = _drawn(row, comp, row_idx, result.columns, labels) if result is not None else ([], [])
        chunks.extend(comp.cleanup.apply(label).strip() for label in (shown or labels) if label.strip())
        if result is None:
            continue
        for r in result.rows:
            cells = [c for col_idx, i in enumerate(keep) if (c := _clean_cell(r[i], row_idx, col_idx, comp)).strip()]
            if cells:
                chunks.append(comp.cleanup.apply(" ".join(cells)))
    return " ".join(chunks).strip()


def _fetch_tables(runner: Runner, rows: list[tuple[int, Mapping]], comp, extra) -> list[tuple[int, Table]]:
    """Tables to compare cell by cell, with the metadata row each came from. Only a table with header labels that line
    up with its drawn columns can be found on the page by them; any other is covered by the text check instead."""
    tables: list[tuple[int, Table]] = []
    for row_idx, row in rows:
        if comp.skip_indices and row_idx in comp.skip_indices:
            continue
        query = str(row.get(comp.query_col, "") or "").strip()
        labels = _header_labels(runner, row, comp, extra)
        if not query or not labels:
            continue
        result = runner.run(query, extra=extra, what=f"tables component {row_idx}")
        keep, shown = _drawn(row, comp, row_idx, result.columns, labels)
        if not keep or len(shown) != len(keep):
            continue
        data_rows = result.rows
        if _component_type(row, comp) in {c.upper() for c in comp.single_row_components}:
            data_rows = data_rows[:1]
        body = [[comp.cleanup.apply(_clean_cell(r[i] if i < len(r) else "", row_idx, col_idx, comp)).strip()
                 for col_idx, i in enumerate(keep)] for r in data_rows]       # the same cleanup as text: HTML is not on the page
        tables.append((row_idx, Table(headers=[comp.cleanup.apply(x).strip() for x in shown], rows=body, source_row=row_idx)))
    return tables


def _fetch_table_headers(runner: Runner, rows: list[tuple[int, Mapping]], comp, extra) -> list[list[str]]:
    return [labels for row_idx, row in rows
            if not (comp.skip_indices and row_idx in comp.skip_indices)
            for labels in [_header_labels(runner, row, comp, extra)] if labels]


def _apply_row_filter(columns: list[str], exclude: list[int]) -> list[str]:
    """Legacy row_filtering: drop columns by index for one metadata row."""
    if not exclude:
        return list(columns)
    return [c for i, c in enumerate(columns) if i not in set(exclude)]


# ── sources injectable into the orchestrator ────────────────────────────────────

class SnowflakeSource:
    """The real expected side: everything runs through one Runner per scan."""

    name = "snowflake"

    def __init__(self, runner: Runner):
        self._runner = runner
        self._metadata: dict[str, list[dict]] = {}
        self._first: ProviderContract | None = None

    def contracts(self, profile, tin: str, period: Mapping[str, str] | None = None) -> list[ProviderContract]:
        found = iter_provider_contracts(self._runner, profile, tin, period)
        self._first = found[0] if found else None
        return found

    def audit(self, profile) -> dict[str, str]:
        return audit_dates(self._runner, profile)

    def metadata(self, profile, area=None) -> list[dict]:
        key = area.name if area is not None else ""
        if key not in self._metadata:
            self._metadata[key] = fetch_metadata(self._runner, profile, area)
        return self._metadata[key]

    def expected(self, profile, area, pc: ProviderContract,
                 extra: Mapping[str, str] | None = None) -> ComponentExpected:
        # The renderer draws a provider-level part once, with the first contract's values; a contract-level part
        # once per contract with its own. The expected side is bound the same way.
        scope = (self._first or pc) if area.level == "provider" else pc
        runner = self._runner.with_values(**contract_values(scope))
        return area_expected(runner, profile, area, self.metadata(profile, area), extra)


class RepoSource:
    """The expected side read through a metadata `Repository`, bound the way the renderer binds it.

    The repository is the one the renderer and Studio use, so this validates a published template and an
    unpublished Studio draft alike, with no table-specific SQL. Provider-level areas are bound to the first
    contract (the renderer draws them once), contract-level areas to their own contract."""

    name = "repo"

    def __init__(self, runner: Runner, repo, report, params: Mapping[str, str] | None = None):
        self._runner, self._repo, self._report = runner, repo, report
        self._base: Runner | None = None
        known = {p.name for p in report.params}
        self._chosen = {**{p.name: p.default for p in report.params},
                        **{k: str(v) for k, v in (params or {}).items() if k in known and str(v) != ""}}
        self._first: ProviderContract | None = None
        self._rows: dict[str, list] = {}

    def contracts(self, profile, tin: str, period: Mapping[str, str] | None = None) -> list[ProviderContract]:
        from pdfreport.report import _contracts
        chosen = {**self._chosen, **{k: str(v) for k, v in (period or {}).items() if v is not None}}
        self._chosen = chosen
        base = {"temp_prov_tin": tin, "epsd_infrmtnl_ind": "N", "temp_prov_nm": "", "temp_cntrct_id": "",
                "temp_cntrct_nm": "", "msrmnt_prd_strt_dt": "", "cntrct_seq_nbr": "", **chosen}
        self._base = self._runner.with_values(**base)
        found = [ProviderContract(tin=tin, prov_nm=c["temp_prov_nm"], cntrct_id=c["temp_cntrct_id"],
                                  cntrct_nm=c["temp_cntrct_nm"], cntrct_shrt_nm=c["temp_cntrct_shrt_nm"],
                                  msrmnt_prd_strt_dt=c["msrmnt_prd_strt_dt"], cntrct_seq_nbr=c["cntrct_seq_nbr"],
                                  epsd_infrmtnl_ind="N")
                 for c in _contracts(self._base, self._report, tin)]
        self._first = found[0] if found else None
        return found

    def audit(self, profile) -> dict[str, str]:
        return {}

    def metadata(self, profile, area=None) -> list[dict]:
        sub_area = area.sub_area
        if sub_area not in self._rows:
            self._rows[sub_area] = [dict(r) for r in self._repo.layout(sub_area)]
        want = area.section or area.name
        return [r for r in self._rows[sub_area] if str(r.get("PAGE_SUB_AREA_NM")) == want]

    def expected(self, profile, area, pc: ProviderContract, extra: Mapping[str, str] | None = None) -> ComponentExpected:
        scope = (self._first or pc) if area.level == "provider" else pc
        values = {**contract_values(scope), **{k: v for k, v in self._chosen.items() if v != ""}}
        return area_expected(self._base.with_values(**values), profile, area, self.metadata(profile, area), extra)

class FakeSource:
    """Offline expected side for tests and `--source fake`: canned data, no SQL.

    `text` maps area name -> expected text; `tables` maps area name -> list of
    `Table` sub-lists. Everything else falls back to NO_DATA wording (None).
    """

    name = "fake"

    def __init__(self, *, contracts: list[ProviderContract] | None = None,
                 audit: dict[str, str] | None = None,
                 text: dict[str, str] | None = None,
                 tables: dict[str, list[list[list[str]]]] | None = None,
                 headers: dict[str, list[list[str]]] | None = None):
        self._contracts = contracts or [ProviderContract(tin="123456789", prov_nm="SAMPLE PROVIDER",
                                                         cntrct_id="C1", cntrct_nm="Sample Contract",
                                                         cntrct_seq_nbr="1", msrmnt_prd_strt_dt="2025-01-01")]
        self._audit = audit or {"load_dtm": "2026-12-16 12:00:00", "rpt_dt": "2025-12-31"}
        self._text = text or {}
        self._tables = tables or {}
        self._headers = headers or {}

    def contracts(self, profile, tin: str, period=None) -> list[ProviderContract]:
        return list(self._contracts)

    def audit(self, profile) -> dict[str, str]:
        return dict(self._audit)

    def metadata(self, profile) -> list[dict]:
        return []

    def expected(self, profile, area, pc: ProviderContract, extra=None) -> ComponentExpected:
        tables = self._tables.get(area.name)
        headers = self._headers.get(area.name)
        return ComponentExpected(
            text=self._text.get(area.name),
            tables=[Table.from_sub_list(t) for t in tables] if tables is not None else None,
            table_headers=headers,
        )
