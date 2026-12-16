"""Typed data for a validation scan: statuses, checks, areas, the scan report.

Everything here is plain dataclasses and dicts so a CheckResult can travel through
the JSONL checkpoint and the manifest unchanged (`to_dict` / `from_dict` round trip).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

# ── Status vocabulary (design §4.1 / §7.2, mapped to the legacy comparators) ──
MATCH = "MATCH"                          # equal after the configured normalization
MATCHED_NORMALIZED = "MATCHED_NORMALIZED"  # equal after the deep pass (legacy MATCHED_PHASE2 etc.)
MATCHED_REORDERED = "MATCHED_REORDERED"  # same values, different order (cells of a table read column-wise)
MISMATCH = "MISMATCH"                    # differ; a structured diff is attached
MISSING = "MISSING"                      # exactly one side had data (legacy MISSING_IN_PDF / NO_SQL)
NO_DATA = "NO_DATA"                      # both sides empty -> not checked
SKIPPED = "SKIPPED"                      # rule disabled in the profile
ERROR = "ERROR"                          # extraction or query failed; error carries the message

PASS_STATUSES = frozenset({MATCH, MATCHED_NORMALIZED, MATCHED_REORDERED})
SKIP_STATUSES = frozenset({NO_DATA, SKIPPED})
FAIL_STATUSES = frozenset({MISMATCH, MISSING})
ALL_STATUSES = PASS_STATUSES | SKIP_STATUSES | FAIL_STATUSES | {ERROR}

# Component kinds recognised by the core (phases 0-3). stars/bargraph are extras.
KINDS = {"text", "header_text", "tables", "table_headers"}

LEVELS = {"provider", "contract"}
INDICATORS = {"text", "text_table", "tables"}

# The per-area / per-component specs are defined beside the TOML loader in
# profile.py (design §4.2 places them in model; they are re-exported here so
# model stays the single home of the scan's typed vocabulary).
from pdfreport.validate.profile import AreaSpec, ComponentSpec  # noqa: E402,F401


@dataclass(frozen=True)
class ProviderContract:
    """One (provider, contract) row of the execution query — the scan unit."""

    tin: str
    prov_nm: str = ""
    cntrct_id: str = ""
    cntrct_nm: str = ""
    cntrct_shrt_nm: str = ""
    msrmnt_prd_strt_dt: str = ""
    cntrct_seq_nbr: str = ""
    run_prd_end_dt: str = ""
    epsd_infrmtnl_ind: str = ""

    def key(self) -> str:
        """Stable identity for checkpoint resume: <tin>.<cntrct_id>.<period>."""
        return f"{self.tin}.{self.cntrct_id}.{self.msrmnt_prd_strt_dt}"

    def to_dict(self) -> dict[str, str]:
        return {
            "tin": self.tin, "prov_nm": self.prov_nm, "cntrct_id": self.cntrct_id,
            "cntrct_nm": self.cntrct_nm, "cntrct_shrt_nm": self.cntrct_shrt_nm,
            "msrmnt_prd_strt_dt": self.msrmnt_prd_strt_dt, "cntrct_seq_nbr": self.cntrct_seq_nbr,
            "run_prd_end_dt": self.run_prd_end_dt, "epsd_infrmtnl_ind": self.epsd_infrmtnl_ind,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ProviderContract":
        return cls(
            tin=str(d.get("tin", "")), prov_nm=str(d.get("prov_nm", "")),
            cntrct_id=str(d.get("cntrct_id", "")), cntrct_nm=str(d.get("cntrct_nm", "")),
            cntrct_shrt_nm=str(d.get("cntrct_shrt_nm", "")),
            msrmnt_prd_strt_dt=str(d.get("msrmnt_prd_strt_dt", "")),
            cntrct_seq_nbr=str(d.get("cntrct_seq_nbr", "")),
            run_prd_end_dt=str(d.get("run_prd_end_dt", "")),
            epsd_infrmtnl_ind=str(d.get("epsd_infrmtnl_ind", "")),
        )


@dataclass(frozen=True)
class AreaPageRange:
    """Which pages of the merged PDF an area covers (1-based inclusive)."""

    name: str
    level: str
    start: int = 1
    end: int = 1

    def pages(self) -> list[int]:
        return list(range(self.start, self.end + 1)) if self.start >= 1 else []

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "level": self.level, "start": self.start, "end": self.end}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AreaPageRange":
        return cls(name=str(d["name"]), level=str(d["level"]), start=int(d.get("start", 1)), end=int(d.get("end", 1)))


@dataclass(frozen=True)
class Table:
    """One extracted or expected table: headers plus data rows (legacy sub-list shape)."""

    headers: list[str]
    rows: list[list[str]] = field(default_factory=list)
    bbox: tuple[float, float, float, float] | None = None   # PDF side only
    source_row: int | None = None                            # expected side only: the metadata row it came from

    def sub_list(self) -> list[list[str]]:
        return [self.headers, *self.rows]

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"headers": self.headers, "rows": self.rows}
        if self.bbox is not None:
            out["bbox"] = list(self.bbox)
        return out

    @classmethod
    def from_sub_list(cls, sub: list[list[str]], bbox: tuple | None = None) -> "Table":
        headers = [str(c) for c in (sub[0] if sub else [])]
        rows = [[str(c) for c in row] for row in sub[1:]]
        return cls(headers=headers, rows=rows, bbox=bbox)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Table":
        return cls(
            headers=[str(h) for h in d.get("headers", [])],
            rows=[[str(c) for c in r] for r in d.get("rows", [])],
            bbox=tuple(d["bbox"]) if d.get("bbox") else None,
        )


@dataclass(frozen=True)
class ComponentExpected:
    """The Snowflake ('expected') side of one area: text and/or structured tables."""

    text: str | None = None          # joined text chunk (text / header_text kinds)
    tables: list[Table] | None = None  # structured tables (tables kind)
    table_headers: list[list[str]] | None = None  # header sets (table_headers kind)
    owned_text: dict[int, str] | None = None      # metadata row -> the text of a table the structured check owns
    header: str = ""                               # the running header text included in `text` (not part of the body)

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "tables": [t.to_dict() for t in self.tables] if self.tables is not None else None,
            "table_headers": self.table_headers,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ComponentExpected":
        return cls(
            text=d.get("text"),
            tables=[Table.from_dict(t) for t in d["tables"]] if d.get("tables") is not None else None,
            table_headers=d.get("table_headers"),
        )


def _counts(expected: ComponentExpected | None, extracted: ComponentExpected | None) -> tuple[dict, dict]:
    """Manifest-friendly counts for the expected/extracted summaries of a check."""
    exp, ext = {}, {}
    if expected is not None:
        if expected.text is not None:
            exp = {"len": len(expected.text)}
        if expected.tables is not None:
            rows = sum(len(t.rows) for t in expected.tables)
            exp = {"tables": len(expected.tables), "rows": rows}
        if expected.table_headers is not None:
            exp = {"header_sets": len(expected.table_headers)}
    if extracted is not None:
        if extracted.text is not None:
            ext = {"len": len(extracted.text)}
        if extracted.tables is not None:
            rows = sum(len(t.rows) for t in extracted.tables)
            ext = {"tables": len(extracted.tables), "rows": rows}
        if extracted.table_headers is not None:
            ext = {"header_sets": len(extracted.table_headers)}
    return exp, ext


@dataclass
class CheckResult:
    """The outcome of one area x component check. JSONL/manifest-friendly."""

    area: str                       # PAGE_SUBJ_AREA_NM
    pc_key: str                     # ProviderContract.key()
    kind: str                       # KINDS membership
    status: str
    matched: bool = False
    expected: dict = field(default_factory=dict)
    extracted: dict = field(default_factory=dict)
    mismatched_cells: list[dict] = field(default_factory=list)
    header_mismatches: list[dict] = field(default_factory=list)
    first_diff: dict | None = None
    elapsed_ms: int = 0
    error: str | None = None

    @classmethod
    def from_compare(cls, area: str, pc_key: str, kind: str, status: str, *,
                     expected: ComponentExpected | None = None,
                     extracted: ComponentExpected | None = None, **extra) -> "CheckResult":
        exp, ext = _counts(expected, extracted)
        return cls(area=area, pc_key=pc_key, kind=kind, status=status,
                   matched=status in PASS_STATUSES, expected=exp, extracted=ext, **extra)

    def key(self) -> str:
        """Resume key: the (area, contract, kind) triple, one line per completed check."""
        return f"{self.area}|{self.pc_key}|{self.kind}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "area": self.area, "pc_key": self.pc_key, "kind": self.kind, "status": self.status,
            "matched": self.matched, "expected": self.expected, "extracted": self.extracted,
            "mismatched_cells": self.mismatched_cells, "header_mismatches": self.header_mismatches,
            "first_diff": self.first_diff, "elapsed_ms": self.elapsed_ms, "error": self.error,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CheckResult":
        return cls(
            area=str(d["area"]), pc_key=str(d["pc_key"]), kind=str(d["kind"]), status=str(d["status"]),
            matched=bool(d.get("matched", False)), expected=dict(d.get("expected", {})),
            extracted=dict(d.get("extracted", {})),
            mismatched_cells=list(d.get("mismatched_cells", [])),
            header_mismatches=list(d.get("header_mismatches", [])),
            first_diff=d.get("first_diff"), elapsed_ms=int(d.get("elapsed_ms", 0)),
            error=d.get("error"),
        )


def finalize(result: CheckResult) -> CheckResult:
    """Sanity-check a produced result: an ERROR check must not look 'passed'."""
    if result.status == ERROR:
        result.matched = False
    return result


@dataclass
class AreaResult:
    """All checks of one area of one contract, with a rolled-up status."""

    name: str
    level: str
    pages: list[int] = field(default_factory=list)
    checks: list[CheckResult] = field(default_factory=list)

    def status(self) -> str:
        if any(c.status == ERROR for c in self.checks):
            return ERROR
        if any(c.status in FAIL_STATUSES for c in self.checks):
            return MISMATCH
        skipped = [c for c in self.checks if c.status in SKIP_STATUSES]
        if skipped and len(skipped) == len(self.checks):
            return SKIPPED
        return MATCH

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name, "level": self.level, "pages": self.pages,
            "checks": [c.to_dict() for c in self.checks], "status": self.status(),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AreaResult":
        return cls(
            name=str(d["name"]), level=str(d["level"]), pages=[int(p) for p in d.get("pages", [])],
            checks=[CheckResult.from_dict(c) for c in d.get("checks", [])],
        )


@dataclass
class ScanReport:
    """The manifest: scan identity + audit row + per-area checks + summary."""

    scan: dict
    audit: dict
    areas: list[AreaResult]
    summary: dict = field(default_factory=dict)
    exit_code: int = 1

    def __post_init__(self) -> None:
        if not self.summary:
            self.summary = summarize(self.areas)

    def to_dict(self) -> dict[str, Any]:
        return {
            "scan": self.scan, "audit": self.audit,
            "areas": [a.to_dict() for a in self.areas],
            "summary": self.summary, "exit_code": self.exit_code,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ScanReport":
        return cls(
            scan=dict(d.get("scan", {})), audit=dict(d.get("audit", {})),
            areas=[AreaResult.from_dict(a) for a in d.get("areas", [])],
            summary=dict(d.get("summary", {})), exit_code=int(d.get("exit_code", 1)),
        )


def summarize(areas: list[AreaResult]) -> dict[str, Any]:
    """Count checks by bucket and roll up the overall verdict (design §4.7)."""
    checks = [c for a in areas for c in a.checks]
    counts = {"checks_total": len(checks), "checks_passed": 0, "checks_failed": 0,
              "checks_skipped": 0, "checks_error": 0}
    for c in checks:
        if c.status in PASS_STATUSES:
            counts["checks_passed"] += 1
        elif c.status in FAIL_STATUSES:
            counts["checks_failed"] += 1
        elif c.status in SKIP_STATUSES:
            counts["checks_skipped"] += 1
        else:
            counts["checks_error"] += 1
    counts["areas"] = len({a.name for a in areas})
    counts["overall"] = "PASS" if counts["checks_failed"] == 0 and counts["checks_error"] == 0 else "FAIL"
    return counts


def scan_id(tin: str) -> str:
    """One scan id per run: v_YYYYMMDD_HHMM_<tin> (design §4.7)."""
    return f"v_{time.strftime('%Y%m%d_%H%M')}_{tin}"


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")
