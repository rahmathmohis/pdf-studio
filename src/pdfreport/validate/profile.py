"""ScanProfile loading and validation: typed TOML, fail-fast, no eval.

The legacy config was JSON columns parsed with a `_parse_json` that silently returned
`{}` on failure and Python `eval()` of DB-stored strings. Here a profile is a typed TOML
file: unknown keys, missing areas, and bad regexes raise a `ProfileError` naming the
file, section and key, before any scan runs. The legacy cleanup chains are ported as
data: every `{pattern, replace}` entry compiles once to `re.Pattern` and runs in order.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from pdfreport.errors import ConfigError

ProfileError = ConfigError     # a bad profile is a configuration error

_PROFILES_DIR = Path(__file__).resolve().parent / "profiles"

_PARAM = re.compile(r"\{(\w+)\}")

#: The text_cleanup chain: HTML entities and tags the metadata queries carry but the PDF shows as plain text. A
#: non-breaking space is drawn as a space by the renderer (the legacy chain removed it; that glued neighbours together).
DEFAULT_CLEANUP: tuple[dict, ...] = (
    {"pattern": "<br\\s*/?>", "replace": " "}, {"pattern": "\\\\n", "replace": " "},
    {"pattern": "\\|\\|\\|SPLIT\\|\\|\\|", "replace": " "},
    {"pattern": "&#160;", "replace": " "}, {"pattern": "&nbsp;", "replace": " "},
    {"pattern": "&#9670;", "replace": "◆"}, {"pattern": "&#9733;", "replace": "★"},
    {"pattern": "<li>", "replace": " "}, {"pattern": "</li></ul><ul>", "replace": " "},
    {"pattern": "</li><ul>", "replace": " "}, {"pattern": "</ul>", "replace": ""},
    {"pattern": "<ul>", "replace": ""}, {"pattern": "&#39;", "replace": "'"},
    {"pattern": "&amp;", "replace": "&"}, {"pattern": "<.*?>", "replace": ""},
    {"pattern": "• ", "replace": ""}, {"pattern": "•", "replace": ""},
    {"pattern": "\\s{2,}", "replace": " "},
)

#: How a contract's pages announce themselves in the report family: a heading "[<n>. <contract name>]".
DEFAULT_CONTRACT_HEADER_REGEX = r"\[{cntrct_seq_nbr}\.\s?{cntrct_nm}\]"


@dataclass(frozen=True)
class CleanupRule:
    """One compiled `{pattern, replace}` rule; subclasses keep no state."""

    pattern: str
    replace: str
    _re: re.Pattern = field(repr=False, compare=False)

    def apply(self, text: str) -> str:
        return self._re.sub(self.replace, text)


@dataclass(frozen=True)
class CleanupChain:
    """An ordered list of compiled regex rules, applied left to right."""

    rules: tuple[CleanupRule, ...] = ()

    @classmethod
    def empty(cls) -> "CleanupChain":
        return cls(())

    @classmethod
    def compile(cls, entries: list | None, where: str) -> "CleanupChain":
        rules: list[CleanupRule] = []
        for entry in entries or []:
            if not isinstance(entry, dict) or "pattern" not in entry:
                raise ProfileError(f"{where}: each cleanup entry needs a 'pattern' and 'replace'")
            pattern, replace = str(entry["pattern"]), str(entry.get("replace", ""))
            try:
                compiled = re.compile(pattern)
            except re.error as exc:
                raise ProfileError(f"{where}: bad cleanup pattern {pattern!r}: {exc}") from None
            rules.append(CleanupRule(pattern=pattern, replace=replace, _re=compiled))
        return cls(tuple(rules))

    def apply(self, text: str) -> str:
        for rule in self.rules:
            text = rule.apply(text)
        return text

    def __len__(self) -> int:
        return len(self.rules)


@dataclass(frozen=True)
class ComponentSpec:
    """One `[[area.component]]` entry: which expected side to fetch and how to clean it."""

    kind: str                                   # text | header_text | tables | table_headers
    component_types: list[str] = field(default_factory=list)   # metadata component_types filter
    filter_col: str = "CMPNT_TYPE"
    query_col: str = "QRY_TXT"
    header_col: str = "HDR_LST"
    cleanup: CleanupChain = field(default_factory=CleanupChain.empty)
    row_filtering: dict[str, list[int]] = field(default_factory=dict)   # {"0": [1]}
    value_filter: list[dict] = field(default_factory=list)
    single_row_components: list[str] = field(default_factory=list)
    skip_indices: list[int] = field(default_factory=list)
    cell_cleanup: dict[str, dict[str, list[dict]]] = field(default_factory=dict)
    sub_measures: dict | None = None            # phase 4 optional; accepted, not executed in core
    enabled: bool = True

    def to_dict(self) -> dict:
        return {
            "kind": self.kind, "component_types": self.component_types,
            "filter_col": self.filter_col, "query_col": self.query_col, "header_col": self.header_col,
            "cleanup": [{"pattern": r.pattern, "replace": r.replace} for r in self.cleanup.rules],
            "row_filtering": self.row_filtering, "value_filter": self.value_filter,
            "single_row_components": self.single_row_components, "skip_indices": self.skip_indices,
            "cell_cleanup": self.cell_cleanup, "sub_measures": self.sub_measures, "enabled": self.enabled,
        }

    @classmethod
    def from_toml(cls, raw: dict, where: str) -> "ComponentSpec":
        _require(raw, {"kind"}, where)
        kind = str(raw["kind"]).lower()
        if kind not in ("text", "header_text", "tables", "table_headers"):
            raise ProfileError(f"{where}: kind {kind!r} is not implemented in the core "
                               f"(choose from {sorted(('text', 'header_text', 'tables', 'table_headers'))})")
        mtdt = raw.get("mtdt") or {}
        if not isinstance(mtdt, dict):
            raise ProfileError(f"{where}.mtdt must be a table")
        component_types = [str(t) for t in mtdt.get("component_types", [])]
        # Legacy config nests the per-component controls under the mtdt table
        # (interim.toml writes them under [area.component.mtdt]); accept either
        # that nesting or a flat component-level key for the loader tests.
        def _pick(*keys: str):
            for key in keys:
                if key in mtdt:
                    return mtdt[key]
                if key in raw:
                    return raw[key]
            return None
        enabled_raw = _pick("enabled")
        return cls(
            kind=kind,
            component_types=component_types,
            filter_col=str(mtdt.get("filter_col", "CMPNT_TYPE")),
            query_col=str(mtdt.get("query_col", "QRY_TXT")),
            header_col=str(mtdt.get("header_col", "HDR_LST")),
            cleanup=CleanupChain.compile(_pick("cleanup"), f"{where}.cleanup"),
            row_filtering={str(k): [int(i) for i in v] for k, v in (_pick("row_filtering") or {}).items()},
            value_filter=list(_pick("value_filter") or []),
            single_row_components=[str(c) for c in (_pick("single_row_components") or [])],
            skip_indices=[int(i) for i in (_pick("skip_indices") or [])],
            cell_cleanup=_pick("cell_cleanup") or {},
            sub_measures=_pick("sub_measures"),
            enabled=True if enabled_raw is None else bool(enabled_raw),
        )


@dataclass(frozen=True)
class AreaSpec:
    """One `[[area]]` entry — the legacy processing-area row."""

    name: str
    level: str                                  # provider | contract
    indicator: str                              # text | text_table | tables
    page_source: str = "pdf"
    header_y_threshold: float | None = None     # legacy HDR_AXIS_THRSHLD_NBR
    ignore_bands: tuple[tuple[float, float], ...] = ()   # (y_min, y_max) bands of running page-header items to leave out
    extra_pages: int = 0
    header_sql: tuple[str, ...] = ()   # queries of the running header texts this section's pages show (derived profiles)
    sub_area: str = ""          # PDF_SUB_AREA_NM the area's rows come from (derived profiles); "" = the profile SQL decides
    section: str = ""           # PAGE_SUB_AREA_NM of the page section; "" = the area name
    components: tuple[ComponentSpec, ...] = ()

    @classmethod
    def from_toml(cls, raw: dict, where: str) -> "AreaSpec":
        _require(raw, {"name", "level"}, where)
        name, level = str(raw["name"]), str(raw["level"]).lower()
        if level not in ("provider", "contract"):
            raise ProfileError(f"{where}: level must be 'provider' or 'contract', got {raw['level']!r}")
        indicator = str(raw.get("indicator", "text")).lower()
        if indicator not in ("text", "text_table", "tables"):
            raise ProfileError(f"{where}: indicator must be text, text_table or tables, got {raw['indicator']!r}")
        raw_components = raw.get("component") or []
        if not isinstance(raw_components, list):
            raise ProfileError(f"{where}: [[area.component]] must be a list")
        components = tuple(ComponentSpec.from_toml(c, f"{where}.component[{i}]")
                           for i, c in enumerate(raw_components))
        threshold = raw.get("header_y_threshold")
        if threshold is not None:
            try:
                threshold = float(threshold)
            except (TypeError, ValueError):
                raise ProfileError(f"{where}.header_y_threshold must be a number") from None
        bands = []
        for i, band in enumerate(raw.get("ignore_bands") or []):
            try:
                lo, hi = float(band[0]), float(band[1])
            except (TypeError, ValueError, IndexError):
                raise ProfileError(f"{where}.ignore_bands[{i}] must be [y_min, y_max]") from None
            if hi <= lo:
                raise ProfileError(f"{where}.ignore_bands[{i}] must have y_max above y_min")
            bands.append((lo, hi))
        return cls(
            name=name, level=level, indicator=indicator,
            page_source=str(raw.get("page_source", "pdf")),
            header_y_threshold=threshold, ignore_bands=tuple(bands),
            extra_pages=int(raw.get("extra_pages", 0)),
            sub_area=str(raw.get("sub_area", "")), section=str(raw.get("section", "")),
            components=components,
        )

    def to_dict(self) -> dict:
        return {
            "name": self.name, "level": self.level, "indicator": self.indicator,
            "page_source": self.page_source, "header_y_threshold": self.header_y_threshold,
            "ignore_bands": [list(b) for b in self.ignore_bands],
            "extra_pages": self.extra_pages, "sub_area": self.sub_area, "section": self.section, "header_sql": list(self.header_sql), "components": [c.to_dict() for c in self.components],
        }


@dataclass(frozen=True)
class ExecutionSpec:
    """The provider x contract driver (legacy SQL_CNFGRN_TXT), as explicit parts."""

    select: str
    from_clause: str
    where: str = ""
    order_by: str = ""
    dedup_cols: list[str] = field(default_factory=list)
    contract_header_regex: str | None = None

    def sql(self) -> str:
        """Assemble the guarded SELECT. Placeholders are bound by data.access.Runner."""
        sql = f"SELECT {self.select} FROM {self.from_clause}"
        if self.where.strip():
            sql += f" WHERE {self.where}"
        if self.order_by.strip():
            sql += f" ORDER BY {self.order_by}"
        return sql

    @classmethod
    def from_toml(cls, raw: dict, where: str) -> "ExecutionSpec":
        _require(raw, {"select", "from"}, where)
        regex = raw.get("contract_header_regex")
        if regex is not None and not isinstance(regex, str):
            raise ProfileError(f"{where}.contract_header_regex must be a string")
        return cls(
            select=str(raw["select"]).strip(),
            from_clause=str(raw["from"]).strip(),
            where=str(raw.get("where", "")).strip(),
            order_by=str(raw.get("order_by", "")).strip(),
            dedup_cols=[str(c) for c in (raw.get("dedup_cols") or [])],
            contract_header_regex=regex,
        )


@dataclass(frozen=True)
class AuditSpec:
    """Audit-date resolution as explicit SQL (no eval(derived))."""

    sql: str
    load_dtm_col: str = "LOAD_DTM"
    rpt_dt_col: str = "RPT_DT"

    @classmethod
    def from_toml(cls, raw: dict, where: str) -> "AuditSpec":
        _require(raw, {"sql"}, where)
        return cls(sql=str(raw["sql"]).strip(),
                   load_dtm_col=str(raw.get("load_dtm_col", "LOAD_DTM")),
                   rpt_dt_col=str(raw.get("rpt_dt_col", "RPT_DT")))


@dataclass(frozen=True)
class MetadataSpec:
    """Optional source of component rows (legacy MTDTA_QRY_RULE_TXT)."""

    sql: str
    order_by_col: str | None = None

    @classmethod
    def from_toml(cls, raw: dict, where: str) -> "MetadataSpec":
        _require(raw, {"sql"}, where)
        return cls(sql=str(raw["sql"]).strip().rstrip(";").strip(),
                   order_by_col=raw.get("order_by_col"))


@dataclass(frozen=True)
class ScanProfile:
    """A fully validated, typed profile. `variables` hold named substitutions used by
    regexes such as `contract_header_regex`; they are values only, never code."""

    name: str
    file_subject_area_nm: str
    load_type: str = "QTRLY"
    report: str = "interim"
    report_db: str = "{db_name}.CRCA_ANTM_DX"
    execution: ExecutionSpec | None = None
    audit: AuditSpec | None = None
    metadata: MetadataSpec | None = None
    variables: dict[str, str] = field(default_factory=dict)
    areas: tuple[AreaSpec, ...] = ()

    def contract_header_pattern(self, values: dict[str, str]) -> re.Pattern | None:
        """Compile `contract_header_regex` with `values` (e.g. the contract row) substituted.

        Only names listed in the regex are substituted; unknown names were rejected at
        load time, so this cannot run code.
        """
        regex = self.execution.contract_header_regex if self.execution else None
        if not regex:
            return None

        def repl(m: re.Match) -> str:
            return re.escape(values.get(m.group(1), ""))

        try:
            return re.compile(_PARAM.sub(repl, regex))
        except re.error as exc:
            raise ProfileError(f"profile {self.name}: contract_header_regex {regex!r} does not compile: {exc}")

    def to_dict(self) -> dict:
        return {
            "name": self.name, "file_subject_area_nm": self.file_subject_area_nm,
            "load_type": self.load_type, "report": self.report, "report_db": self.report_db,
            "execution": None if self.execution is None else {
                "select": self.execution.select, "from": self.execution.from_clause,
                "where": self.execution.where, "order_by": self.execution.order_by,
                "dedup_cols": self.execution.dedup_cols,
                "contract_header_regex": self.execution.contract_header_regex},
            "audit": None if self.audit is None else {"sql": self.audit.sql,
                                                      "load_dtm_col": self.audit.load_dtm_col,
                                                      "rpt_dt_col": self.audit.rpt_dt_col},
            "metadata": None if self.metadata is None else {"sql": self.metadata.sql},
            "variables": self.variables,
            "areas": [a.to_dict() for a in self.areas],
        }

    @classmethod
    def from_toml(cls, data: dict, name: str) -> "ScanProfile":
        where = f"profile {name}"
        if "profile" not in data:
            raise ProfileError(f"{where}: missing [profile] section")
        profile_raw = data["profile"]
        _require(profile_raw, {"name"}, f"{where}.profile")
        if str(profile_raw["name"]) != name:
            raise ProfileError(f"{where}: [profile] name {profile_raw['name']!r} does not match the file name")

        execution = ExecutionSpec.from_toml(data["execution"], f"{where}.execution") if data.get("execution") else None
        audit = AuditSpec.from_toml(data["audit"], f"{where}.audit") if data.get("audit") else None
        metadata = MetadataSpec.from_toml(data["metadata"], f"{where}.metadata") if data.get("metadata") else None
        variables = {str(k): str(v) for k, v in (data.get("variables") or {}).items()}

        raw_areas = data.get("area")
        if not raw_areas:
            raise ProfileError(f"{where}: at least one [[area]] is required")
        areas = tuple(AreaSpec.from_toml(r, f"{where}.area[{i}]") for i, r in enumerate(raw_areas))
        names = [a.name for a in areas]
        if len(set(names)) != len(names):
            raise ProfileError(f"{where}: duplicate area names: {sorted(set(n for n in names if names.count(n) > 1))}")

        # Fail fast on unknown top-level sections (typos become loud, not silent).
        profile_args = profile_raw
        allowed_sections = {"profile", "execution", "audit", "metadata", "variables", "area"}
        unknown = [k for k in data.keys() if k.lower() not in allowed_sections]
        if unknown:
            raise ProfileError(f"{where}: unknown section(s) {sorted(unknown)}")

        # Validate variables referenced by the contract header regex up front.
        if execution and execution.contract_header_regex:
            referenced = set(r.group(1) for r in _PARAM.finditer(execution.contract_header_regex))
            allowed_vars = set(variables) | {"cntrct_seq_nbr", "cntrct_nm", "temp_prov_tin", "temp_prov_nm"}
            bad = referenced - allowed_vars
            if bad:
                raise ProfileError(f"{where}: contract_header_regex references unknown "
                                   f"variable(s) {sorted(bad)}; add them to [variables]")

        return cls(
            name=name,
            file_subject_area_nm=str(profile_args.get("file_subject_area_nm", name)),
            load_type=str(profile_args.get("load_type", "QTRLY")),
            report=str(profile_args.get("report", "interim")),
            report_db=str(profile_args.get("report_db", "{db_name}.CRCA_ANTM_DX")),
            execution=execution, audit=audit, metadata=metadata,
            variables=variables, areas=areas,
        )


def load(name: str, root: Path | None = None) -> ScanProfile:
    """Read and validate `profiles/<name>.toml`. Raises ProfileError on any problem."""
    directory = Path(root) if root is not None else _PROFILES_DIR
    path = directory / f"{name}.toml"
    if not path.is_file():
        raise ProfileError(f"profile {name!r} not found under {directory}")
    with path.open("rb") as fh:
        try:
            data = tomllib.load(fh)
        except tomllib.TOMLDecodeError as exc:
            raise ProfileError(f"{path}: invalid TOML: {exc}") from None
    return ScanProfile.from_toml(data, name)


def _require(raw: dict, keys: set[str], where: str) -> None:
    """Fail fast with the missing key's name when a required TOML key is absent."""
    missing = [k for k in keys if k not in raw]
    if missing:
        raise ProfileError(f"{where}: missing required key(s): {', '.join(sorted(missing))}")
