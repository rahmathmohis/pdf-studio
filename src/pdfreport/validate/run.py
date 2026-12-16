"""Orchestrator: checkpoint JSONL, per-rule isolation, --workers, exit code, summary.

`pdfreport validate` entry: load the profile, resolve the PDF (or render it), iterate
provider x contract rows, fetch the expected side and extract the PDF side per area x
component, compare, checkpoint each completed check, and write the JSON manifest.

Every (area, component) check runs inside its own try/except envelope: a failure
becomes a CheckResult with status ERROR and never aborts the scan (design §4.1.5).
"""
from __future__ import annotations

import glob as globlib
import json
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Mapping

import pymupdf

from pdfreport.data.access import Runner
from pdfreport.validate import profile as profile_mod
from pdfreport.validate.compare import compare_table, compare_text
from pdfreport.validate.extract import extract_tables, extract_text
from pdfreport.validate.extract.pages import convention_used, names_contract, resolve_layout
from pdfreport.validate.model import (ERROR, SKIPPED, AreaPageRange, AreaResult, CheckResult,
                                      ComponentExpected, ScanReport, now_iso, scan_id)
from pdfreport.validate.source import FakeSource, RepoSource, SnowflakeSource

_pdfread_lock = threading.Lock()


class Checkpoint:
    """JSONL of completed checks: one object per (area, contract, kind); resume skips
    a check whose key already has a line. One line per check lets a partial area resume
    without losing the checks that finished."""

    def __init__(self, path: Path, resume: bool = False):
        self.path = path
        self._lock = threading.Lock()
        self._done: dict[str, CheckResult] = {}
        if resume and path.is_file():
            with path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        result = CheckResult.from_dict(json.loads(line))
                    except (ValueError, KeyError):
                        continue
                    self._done[result.key()] = result

    def is_done(self, key: str) -> bool:
        return key in self._done

    def stored(self, key: str) -> CheckResult | None:
        return self._done.get(key)

    def append(self, result: CheckResult) -> None:
        with self._lock:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(result.to_dict()) + "\n")
            self._done[result.key()] = result


def resolve_pdfs(args, profile, settings=None) -> list[Path]:
    """The PDF(s) under test: `--pdf` (file / folder / glob) or a fresh render."""
    if args.pdf is not None:
        spec = Path(args.pdf)
        if any(ch in str(args.pdf) for ch in "*?["):
            return sorted(Path(p) for p in globlib.glob(str(args.pdf), recursive=True))
        if spec.is_dir():
            return sorted(p for p in spec.glob("*.pdf"))
        return [spec] if spec.is_file() else []
    return [_render_pdf(args.env, profile.report, args.tin)]


def _render_pdf(env: Path, report_name: str, tin: str) -> Path:
    """Render the profile's report for `tin` (used when --pdf is omitted)."""
    from pdfreport import assetstore
    from pdfreport.config import load_snowflake
    from pdfreport.data.connection import connect
    from pdfreport.data.engine import QueryEngine
    from pdfreport.metadata.repository import SnowflakeRepository
    from pdfreport.report import load_report, render

    settings = load_snowflake(env)
    conn = connect(settings, paramstyle="qmark")
    engine = QueryEngine(lambda: connect(settings, paramstyle="qmark"))
    try:
        assets = assetstore.sync(conn, settings)
        report_def = load_report(SnowflakeRepository(conn, settings.database), report_name)
        out_dir = Path(tempfile.gettempdir()) / f"pdfreport-render-{tin}"
        return render(conn, settings, report_def, tin, out_dir, assets, engine=engine)
    finally:
        engine.close()
        conn.close()


def scan(profile, pdf_paths: list[Path], tin: str, out_dir: Path, *, source, workers: int = 4,
         only_area: set[str] | None = None, resume: bool = False,
         period: Mapping[str, str] | None = None, started_at: str | None = None, echo: bool = True) -> ScanReport:
    """Run every (area, component) check for every provider contract and write artifacts.

    `source` is a SnowflakeSource (real Runner) or FakeSource (offline tests).
    Returns the ScanReport with `exit_code` filled (0 PASS / 1 otherwise).
    """
    if not pdf_paths:
        return _fail_report(profile, tin, out_dir, "no PDF to validate: --pdf path missing or not a PDF")
    started = started_at or now_iso()
    sid = scan_id(tin)
    scan_dir = out_dir / sid
    scan_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = Checkpoint(scan_dir / f"{sid}.jsonl", resume=resume)

    contracts = _isolated(lambda: source.contracts(profile, tin, period), what="provider/contract query", checkpoint=None)
    if isinstance(contracts, CheckResult) or not contracts:
        return _fail_report(profile, tin, out_dir, getattr(contracts, "error", None)
                            or "the provider query returned no contracts")
    audit = _isolated(lambda: source.audit(profile), what="audit dates", checkpoint=None) or {}

    # What every area should say, for every contract: needed first, because it decides which sections have a page.
    def expectations(pc):
        return {a.name: _isolated(lambda a=a: source.expected(profile, a, pc), what=f"{a.name} expected", checkpoint=None)
                for a in profile.areas if not (a.level == "provider" and pc is not contracts[0])}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        expected_by = dict(zip((pc.key() for pc in contracts), pool.map(expectations, contracts)))

    def present(pc, area):
        got = expected_by.get((contracts[0] if area.level == "provider" else pc).key(), {}).get(area.name)
        body = ((got.text or "").replace(got.header, "", 1).strip() if got.header else (got.text or "")) if got is not None and not isinstance(got, CheckResult) else ""
        nothing = got is not None and not isinstance(got, CheckResult) and not body and not got.tables and not got.table_headers      # the header is not the body
        optional = all(str(t).lower().endswith("_optnl") for c in area.components for t in c.component_types) and bool(area.components)
        return not (nothing and optional)

    def plan():
        """Every contract's pages, by walking the template's parts in order, and whether those pages name the contract."""
        with open(pdf_paths[0], "rb") as fh:
            data = fh.read()
        doc = pymupdf.open(stream=data, filetype="pdf")
        try:
            laid = resolve_layout(doc, profile, contracts, present)
            used = convention_used(doc, profile, contracts)
            return laid, {pc.key(): (names_contract(doc, profile, pc, laid[pc.key()]) if used else None) for pc in contracts}
        finally:
            doc.close()
    try:
        layout, names = plan()
    except Exception:
        layout, names = {}, {}           # an unreadable PDF is reported per contract below

    areas_flat: list[AreaResult] = []
    lock = threading.Lock()
    only = {a.strip() for a in only_area} if only_area else None

    def one_contract(pc):
        checks_by_area: dict[str, tuple[list[int], list[CheckResult]]] = {}

        def add(area_name, result: CheckResult, pages: list[int] | None = None):
            with lock:
                current = checks_by_area.setdefault(area_name, (list(pages or []), []))
                current[1].append(result)

        with _pdfread_lock:
            try:
                with open(pdf_paths[0], "rb") as fh:
                    doc_bytes = fh.read()
            except OSError as exc:
                for area in profile.areas:
                    if only and area.name not in only:
                        continue
                    add(area.name, CheckResult(area=area.name, pc_key=pc.key(), kind="pdf",
                                               status=ERROR, error=f"cannot read {pdf_paths[0]}: {exc}"))
                return pc, checks_by_area

        try:
            doc = pymupdf.open(stream=doc_bytes, filetype="pdf")
        except Exception as exc:
            for area in profile.areas:
                if only and area.name not in only:
                    continue
                add(area.name, CheckResult(area=area.name, pc_key=pc.key(), kind="pdf",
                                           status=ERROR, error=f"cannot open PDF: {exc}"))
            return pc, checks_by_area

        doc.close()
        page_ranges = layout.get(pc.key(), {})
        lost = names.get(pc.key()) is False
        if lost:
            first = next((a for a in profile.areas if a.level == "contract" and not (only and a.name not in only)), None)
            if first is not None:
                add(first.name, CheckResult(area=first.name, pc_key=pc.key(), kind="pages", status=ERROR, error=(
                    f"none of the pages predicted for {pc.cntrct_nm or pc.cntrct_id} (pages "
                    f"{sorted({n for r in page_ranges.values() for n in r.pages()})}) names it; the PDF is not laid out the way the "
                    "template says (an area running onto a second page?). Set extra_pages for it in a profile.")))

        for area in profile.areas:
            if only and area.name not in only:
                continue
            if area.level == "provider" and pc is not contracts[0]:
                continue            # drawn once, bound to the first contract (as the renderer does): checked once
            if lost and area.level == "contract":
                continue            # its pages are not where the template puts them: one error above, not false mismatches
            page_range = page_ranges.get(area.name) or AreaPageRange(area.name, area.level, 0, 0)
            pages = page_range.pages()
            if not present(pc, area):
                continue            # an optional section with nothing to draw for this contract has no page
            expected = expected_by[(contracts[0] if area.level == "provider" else pc).key()][area.name]
            for comp in area.components:
                key = f"{area.name}|{pc.key()}|{comp.kind}"
                if resume and checkpoint.is_done(key):
                    stored = checkpoint.stored(key)
                    if stored:
                        add(area.name, stored, pages)
                    continue
                if not comp.enabled:
                    add(area.name, CheckResult.from_compare(area.name, pc.key(), comp.kind, SKIPPED), pages)
                    continue
                if isinstance(expected, CheckResult):
                    add(area.name, CheckResult.from_compare(area.name, pc.key(), comp.kind, ERROR,
                                                            error=expected.error), pages)
                    continue
                started_ms = _ms()
                try:
                    result_result = _run_check(profile, area, comp, doc_bytes, pages, expected, pc)
                except Exception as exc:
                    result_result = CheckResult.from_compare(area.name, pc.key(), comp.kind, ERROR,
                                                             error=f"{type(exc).__name__}: {str(exc)[:300]}")
                result_result.elapsed_ms = _ms() - started_ms
                checkpoint.append(result_result)
                add(area.name, result_result, pages)
        return pc, checks_by_area

    if workers > 1 and len(contracts) > 1:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futures = [pool.submit(one_contract, pc) for pc in contracts]
            for fut in futures:
                _pc, checks = fut.result()
                _merge_area_results(areas_flat, checks, profile, lock)
    else:
        for pc in contracts:
            _pc, checks = one_contract(pc)
            _merge_area_results(areas_flat, checks, profile, lock)

    if echo:
        _print_checks(areas_flat)
    report = ScanReport(
        scan={"id": sid, "profile": profile.name, "tin": tin,
              "pdf": str(pdf_paths[0]), "started_at": started, "ended_at": now_iso(),
              "pdfreport_version": _version()},
        audit=audit if isinstance(audit, dict) else {},
        areas=sorted(areas_flat, key=lambda a: (a.name, a.pages[:1] or [0])),
    )
    report.exit_code = 0 if report.summary["overall"] == "PASS" else 1
    from pdfreport.validate.report import write_csv, write_manifest
    manifest = write_manifest(report, scan_dir)
    write_csv(report, scan_dir)
    summary = report.summary
    verdict = "PASS" if summary["overall"] == "PASS" else "FAIL"
    if echo:
      print(f"{verdict}   {summary['checks_total']} checks ({summary['checks_passed']} passed, "
            f"{summary['checks_failed']} failed, {summary['checks_skipped']} skipped, "
            f"{summary['checks_error']} error); manifest in {manifest}")
    return report


def _merge_area_results(areas_flat: list[AreaResult], checks: dict[str, tuple[list[int], list[CheckResult]]],
                        profile, lock) -> None:
    with lock:
        for area in profile.areas:
            entry = checks.get(area.name)
            if entry and entry[1]:
                areas_flat.append(AreaResult(name=area.name, level=area.level,
                                             pages=entry[0], checks=entry[1]))


def _key(table) -> tuple:
    return tuple(" ".join(str(h).lower().split()) for h in table.headers)


def _pair(found: list, expected: list) -> tuple[list, list]:
    """Pair each expected table with the page table that has the same header labels (not the same position).

    pymupdf only recognizes some tables (a one-row table is invisible to it), so an expected table can be unlocatable;
    that is a limit of the tool, returned separately so it is neither a failure nor silently dropped."""
    pool, pairs, unlocated = list(found), [], []
    for table in expected:
        at = next((i for i, f in enumerate(pool) if _key(f) == _key(table)), None)
        if at is None:
            unlocated.append(table)
        else:
            pairs.append((pool.pop(at), table))
    return pairs, unlocated


def _run_check(profile, area, comp, doc_bytes: bytes, pages: list[int],
               expected: ComponentExpected, pc) -> CheckResult:
    """Extract the PDF side of one component and compare it to the expected side."""
    first, last = (pages[0], pages[-1]) if pages else (0, 0)
    exp_tables = expected.tables or []
    if comp.kind in ("text", "header_text"):
        headers = expected.table_headers or ([t.headers for t in exp_tables] or None)
        extracted_text = extract_text(
            doc_bytes, first, last,
            header_y_threshold=area.header_y_threshold,
            header_indc="header" if comp.kind == "header_text" else "body",
            exclude_table_bboxes=bool(headers), expected_headers=headers,
            cleanup=comp.cleanup, ignore_bands=area.ignore_bands)
        text = expected.text or ""
        if exp_tables and expected.owned_text:
            found = extract_tables(doc_bytes, first, last, expected_headers=[t.headers for t in exp_tables])
            for table in _pair(found, exp_tables)[1]:       # not locatable on the page: its values are checked as text
                text = (text + " " + expected.owned_text.get(table.source_row, "")).strip()
        out = compare_text(extracted_text, text, dash_as_empty=True, allow_reorder=True)
        result = CheckResult.from_compare(area.name, pc.key(), comp.kind, out["status"],
                                          expected=ComponentExpected(text=text),
                                          extracted=ComponentExpected(text=extracted_text))
        result.first_diff = out.get("first_diff")
        return result

    if comp.kind in ("tables", "table_headers"):
        expected_headers = expected.table_headers or [t.headers for t in exp_tables]
        found = extract_tables(doc_bytes, first, last, expected_headers=expected_headers,
                               sub_measures=comp.sub_measures)
        pairs, unlocated = _pair(found, exp_tables)
        out = compare_table([f.sub_list() for f, _ in pairs], [e.sub_list() for _, e in pairs], dash_as_empty=True)
        result = CheckResult.from_compare(area.name, pc.key(), comp.kind, out["status"],
                                          expected=ComponentExpected(tables=[e for _, e in pairs] or None),
                                          extracted=ComponentExpected(tables=[f for f, _ in pairs] or None))
        result.mismatched_cells = out.get("mismatched_cells", [])
        result.header_mismatches = out.get("header_mismatches", [])
        if unlocated:
            result.expected["unlocated_tables"] = len(unlocated)
        return result

    return CheckResult.from_compare(area.name, pc.key(), comp.kind, ERROR,
                                    error=f"component kind {comp.kind!r} is not implemented in the core")


def _tbl_from_sub(sub):
    from pdfreport.validate.model import Table
    return Table.from_sub_list(sub)


def _isolated(fn, what: str, checkpoint):
    """Run `fn` in a per-rule envelope: on failure return a CheckResult(status=ERROR)."""
    try:
        return fn()
    except Exception as exc:
        return CheckResult(area=what, pc_key="", kind=what, status=ERROR,
                           error=f"{type(exc).__name__}: {str(exc)[:300]}")


def _ms() -> int:
    return int(round(time.time() * 1000))


def _version() -> str:
    try:
        from importlib.metadata import version
        return version("pdfreport")
    except Exception:
        return "0.1.0"


def _print_checks(areas: list[AreaResult]) -> None:
    for area in sorted(areas, key=lambda a: (a.name, a.pages[:1] or [0])):
        for check in area.checks:
            line = f"{'ok  ' if check.status not in ('MISMATCH', 'MISSING', 'ERROR') else 'FAIL'}   " \
                   f"{check.area:34s} {check.kind:12s} {check.status}"
            if check.error:
                line += f"  {check.error}"
            print(line)


def _fail_report(profile, tin: str, out_dir: Path, message: str) -> ScanReport:
    print(f"FIX    {message}")
    return ScanReport(scan={"id": scan_id(tin), "profile": profile.name, "tin": tin, "pdf": "",
                            "started_at": now_iso(), "ended_at": now_iso(), "pdfreport_version": _version()},
                      audit={}, areas=[], exit_code=1)


def _open(args):
    """(profile, source, runner, close): from --template (derived from the metadata) or --profile (hand-written)."""
    from pdfreport.config import load_snowflake
    from pdfreport.data.connection import connect
    from pdfreport.data.engine import QueryEngine
    from pdfreport.errors import ConfigError
    from pdfreport.metadata.repository import SnowflakeRepository
    from pdfreport.report import load_report
    from pdfreport.validate.derive import derive_profile

    if bool(args.template) == bool(args.profile):
        raise ConfigError("give exactly one of --template NAME (derive from the metadata) or --profile NAME (hand-written)")
    if args.source == "fake":
        if args.template:
            raise ConfigError("--template reads the metadata from Snowflake; --source fake is for hand-written profiles")
        return profile_mod.load(args.profile), FakeSource(), None, lambda: None
    settings = load_snowflake(args.env)
    engine = QueryEngine(lambda: connect(settings, paramstyle="qmark"))
    runner = Runner(engine, settings.database, {})
    if args.profile:
        return profile_mod.load(args.profile), SnowflakeSource(runner), runner, engine.close
    conn = connect(settings, paramstyle="qmark")
    repo = SnowflakeRepository(conn, settings.database)
    report = load_report(repo, args.template)
    profile = derive_profile(report, repo)

    def close():
        engine.close()
        conn.close()
    return profile, RepoSource(runner, repo, report), runner, close


def run(args) -> int:
    """pdfreport validate dispatch: returns the process exit code (0 PASS)."""
    close = lambda: None
    try:
        profile, source, runner, close = _open(args)
        pdfs = resolve_pdfs(args, profile)
        report = scan(profile, pdfs, args.tin, args.out, source=source, workers=args.workers,
                      only_area={a.strip() for a in (args.only_area or "").split(",")} - {""}, resume=args.resume)
        report.scan["runner"] = ({"executed_queries": getattr(runner.engine, "executed", 0),
                                  "cached": getattr(runner.engine, "cached", 0)} if runner else {})
        from pdfreport.validate.report import write_manifest
        write_manifest(report, args.out / report.scan["id"])
        return report.exit_code
    except Exception as exc:
        print(f"FIX    {type(exc).__name__}: {str(exc)[:300]}")
        return 1
    finally:
        close()
