"""Snowflake expected side over a fake query layer (test_engine.py fixture style):
the real Runner compiles + guards + binds, the fake cursor answers by SQL substring."""
import re

import pytest

from pdfreport.data.access import Runner
from pdfreport.errors import QueryError
from pdfreport.validate import source
from pdfreport.validate.model import AreaSpec, ComponentSpec
from pdfreport.validate.profile import CleanupChain, load


class Cursor:
    def __init__(self, conn):
        self.conn = conn
        self.description = []
        self._rows = []

    def execute(self, sql, params=()):
        self.conn.calls.append((sql, params))
        answer = self.conn.answer_for(sql)
        if answer is None:
            raise RuntimeError(f"no fake answer for: {sql.strip()[:120]!r}")
        columns, rows = answer
        self.description = [(c,) for c in columns]
        self._rows = [tuple(r) for r in rows]

    def fetchall(self):
        return self._rows

    def close(self):
        pass


class Conn:
    def __init__(self, answers):
        self.calls = []
        self._answers = [(str(sub).lower(), list(cols), [list(r) for r in rows]) for sub, cols, rows in answers]

    def cursor(self):
        return Cursor(self)

    def is_closed(self):
        return False

    def close(self):
        pass

    def answer_for(self, sql):
        lowered = sql.lower()
        for substr, cols, rows in self._answers:
            if substr in lowered:
                return cols, rows
        return None


PROVIDER_COLUMNS = ["PRNCPL_ACCTBL_PROV_TIN", "PRNCPL_ACCTBL_PROV_NM", "CNTRCT_ID", "CNTRCT_NM",
                    "CNTRCT_SHRT_NM", "MSRMNT_PRD_STRT_DT", "CNTRCT_SQNC_NBR", "RUN_PRD_END_DT",
                    "EPSD_INFRMTNL_IND"]


def _runner(answers) -> tuple[Runner, Conn]:
    conn = Conn(answers)
    runner = Runner(conn, "DB1", {"temp_prov_tin": "123456789"})
    return runner, conn


def test_iter_provider_contracts_binds_tin_and_dedups():
    runner, conn = _runner([
        ("VB_DX_PROV_ORG_CNTRCT_SMRY_QTRLY S", PROVIDER_COLUMNS, [
            ["123456789", "P1", "C1", "Contract A", "CA", "2025-01-01", 1, "2025-12-31", "N"],
            ["123456789", "P1", "C2", "Contract B", "CB", "2025-01-01", 2, "2025-12-31", "N"],
            ["123456789", "P1", "C3", "Contract C", "CC", "2025-01-01", 3, "2025-12-31", "N"],
        ]),
    ])
    profile = load("interim")
    pcs = source.iter_provider_contracts(runner, profile, "123456789")
    assert [pc.cntrct_id for pc in pcs] == ["C1", "C2", "C3"]
    assert pcs[0].cntrct_nm == "Contract A" and pcs[0].cntrct_seq_nbr == "1"
    assert pcs[0].tin == "123456789"

    # dedup on (TIN, MSRMNT_PRD_STRT_DT): duplicate period rows collapse
    runner2, conn2 = _runner([
        ("VB_DX_PROV_ORG_CNTRCT_SMRY_QTRLY S", PROVIDER_COLUMNS, [
            ["123456789", "P1", "C1", "Contract A", "CA", "2025-01-01", 1, "2025-12-31", "N"],
            ["123456789", "P1", "C1", "Contract A", "CA", "2025-01-01", 1, "2025-12-31", "N"],
        ]),
    ])
    assert len(source.iter_provider_contracts(runner2, profile, "123456789")) == 1

    # the tin is bound, never string-interpolated
    sql, params = conn.calls[0]
    assert "?" in sql and "123456789" not in sql.replace("?", "")
    assert params[0] == "123456789"


def test_audit_dates_returns_first_row_columns():
    runner, conn = _runner([
        ("EOC_AUDT_DT_QTRLY", ["LOAD_DTM", "RPT_DT"], [["2026-12-16 00:00:00", "2025-12-31"]]),
    ])
    profile = load("interim")
    assert source.audit_dates(runner, profile) == {"load_dtm": "2026-12-16 00:00:00", "rpt_dt": "2025-12-31"}


def test_fetch_metadata_returns_dict_rows():
    runner, conn = _runner([
        ("CRCA_DX_AUDT_PDF_MTDT_STG", ["CMPNT_TYPE", "QRY_TXT", "HDR_LST"], [
            ["BOX_TEXT", "SELECT 1", ""],
            ["TABLE", "SELECT 2", '["H1","H2"]'],
        ]),
    ])
    profile = load("interim")
    rows = source.fetch_metadata(runner, profile, profile.areas[0])
    assert rows[0] == {"CMPNT_TYPE": "BOX_TEXT", "QRY_TXT": "SELECT 1", "HDR_LST": ""}
    sql, params = conn.calls[0]
    assert "FIRST_LOGO_PAGE" not in sql and "FIRST_LOGO_PAGE" in params        # the area is bound, not interpolated


def test_area_expected_text_joins_components_in_order_and_cleans():
    runner, conn = _runner([
        ("FROM T1", ["X"], [["Hello  World"]]),
        ("SELECT 1", ["N"], [["7"]]),
        ("FROM T3", ["C"], [["alpha"]]),
    ])
    profile = load("interim")
    area = profile.areas[0]                  # FIRST_LOGO_PAGE: text, box_text/table/...
    mtdt_rows = [
        {"CMPNT_TYPE": "BOX_TEXT", "QRY_TXT": "SELECT X FROM T1", "HDR_LST": ""},
        {"CMPNT_TYPE": "TABLE", "QRY_TXT": "SELECT 1", "HDR_LST": '["H1", "H2"]'},
        {"CMPNT_TYPE": "TEXT_OPTNL", "QRY_TXT": "SELECT C FROM T3", "HDR_LST": ""},
    ]
    expected = source.area_expected(runner, profile, area, mtdt_rows)
    # a table row draws its header labels and then its cells; cleanup compresses "Hello  World".
    assert expected.text == "Hello World H1 H2 7 alpha"


def test_area_expected_table_shape_with_row_filter_and_single_row():
    comp = ComponentSpec(kind="tables", component_types=["TABLE"], query_col="QRY_TXT", header_col="HDR_LST",
                         single_row_components=["TABLE"])
    area = AreaSpec(name="QUALITY_METRICS_SECTION", level="contract", indicator="tables", components=(comp,))
    runner, _ = _runner([
        ("FROM T5", ["M", "V"], [["A", "1.5"], ["B", "2.5"]]),
    ])
    expected = source.area_expected(runner, load("interim"), area,
                                    [{"CMPNT_TYPE": "TABLE", "QRY_TXT": "SELECT M, V FROM T5", "HDR_LST": '["M", "V"]'}])
    assert expected.tables is not None and len(expected.tables) == 1
    table = expected.tables[0]
    assert table.headers == ["M", "V"]
    assert table.rows == [["A", "1.5"]]      # single_row_components keeps row 0 only


def test_area_expected_skip_indices_row_filtering_and_value_filter():
    comp = ComponentSpec(kind="text", component_types=["A", "B"], query_col="QRY_TXT", header_col="HDR_LST",
                         skip_indices=[0], row_filtering={"1": [1]},
                         value_filter=[{"match": "^\\.$", "replace": ""}])
    area = AreaSpec(name="X", level="provider", indicator="text", components=(comp,))
    runner, _ = _runner([
        ("FROM T4", ["A", "B"], [["keep", "."], [".", "x"]]),
    ])
    mtdt = [
        {"CMPNT_TYPE": "A", "QRY_TXT": "SELECT 1", "HDR_LST": ""},             # index 0: skipped
        {"CMPNT_TYPE": "B", "QRY_TXT": "SELECT A, B FROM T4", "HDR_LST": ""},   # index 1: keep column A
    ]
    expected = source.area_expected(runner, load("interim"), area, mtdt)
    # Row 0 "keep|." -> row_filtering drops col B; row 1 ".|x" -> the kept col A
    # cell "." is blanked by value_filter, so only "keep" survives.
    assert expected.text == "keep"


def test_area_expected_bad_query_wraps_as_query_error():
    comp = ComponentSpec(kind="text", component_types=["B"], query_col="QRY_TXT", header_col="HDR_LST")
    area = AreaSpec(name="X", level="provider", indicator="text", components=(comp,))
    runner, _ = _runner([("no answer for this", ["A"], [])])
    with pytest.raises(QueryError):
        source.area_expected(runner, load("interim"), area,
                             [{"CMPNT_TYPE": "B", "QRY_TXT": "SELECT A FROM nope_thing", "HDR_LST": ""}])


def test_fake_source_serves_canned_data_without_sql():
    fake = source.FakeSource(text={"TEXT_AREA": "expected body"},
                             tables={"TABLES_AREA": [[["M", "V"], ["A", "1.5"]]]})
    profile = load("interim")
    pc = fake.contracts(profile, "123456789")[0]
    area = AreaSpec(name="TEXT_AREA", level="provider", indicator="text")
    assert fake.expected(profile, area, pc).text == "expected body"
    tbl = AreaSpec(name="TABLES_AREA", level="contract", indicator="tables")
    assert fake.expected(profile, tbl, pc).tables[0].sub_list() == [["M", "V"], ["A", "1.5"]]


def test_snowflake_source_binds_contract_values_and_scopes_metadata_per_area():
    """The live path: provider-level areas bind the FIRST contract (as the renderer draws them once), contract-level
    areas bind their own contract, and metadata is fetched per area with the area name bound."""
    runner, conn = _runner([
        ("FROM T9", ["X"], [["hello"]]),
        ("CRCA_DX_AUDT_PDF_MTDT_STG", ["CMPNT_TYPE", "QRY_TXT", "HDR_LST"], [
            ["TEXT", "SELECT X FROM T9 WHERE ID = '{temp_cntrct_id}'", ""]]),
    ])
    src = source.SnowflakeSource(runner)
    profile = load("interim")
    c1 = source.ProviderContract(tin="1", prov_nm="P", cntrct_id="C1", cntrct_nm="A", cntrct_seq_nbr="1")
    c2 = source.ProviderContract(tin="1", prov_nm="P", cntrct_id="C2", cntrct_nm="B", cntrct_seq_nbr="2")
    src._first = c1
    provider_area = next(a for a in profile.areas if a.level == "provider")
    contract_area = next(a for a in profile.areas if a.level == "contract")

    assert src.expected(profile, provider_area, c2).text == "hello"
    assert src.expected(profile, contract_area, c2).text == "hello"
    bound = [params for sql, params in conn.calls if "FROM T9" in sql]
    assert bound[0] == ("C1",)                      # provider-level: first contract
    assert bound[1] == ("C2",)                      # contract-level: its own
    meta = [params for sql, params in conn.calls if "CRCA_DX_AUDT_PDF_MTDT_STG" in sql]
    assert provider_area.name in meta[0] and contract_area.name in meta[1]
    src.expected(profile, provider_area, c2)        # cached: no second metadata query for the same area
    assert len([1 for sql, _ in conn.calls if "CRCA_DX_AUDT_PDF_MTDT_STG" in sql]) == 2


def test_a_table_without_header_labels_is_text_not_a_structured_table():
    """Nothing to find it by on the page: its cells count as text, and no structured table is expected."""
    comp_text = ComponentSpec(kind="text", component_types=["TABLE"])
    comp_tables = ComponentSpec(kind="tables", component_types=["TABLE"])
    area = AreaSpec(name="X", level="provider", indicator="text_table", components=(comp_text, comp_tables))
    runner, _ = _runner([("FROM T7", ["A", "B"], [["Wellpoint", "Vanderbilt"]])])
    expected = source.area_expected(runner, load("interim"), area,
                                    [{"CMPNT_TYPE": "table", "QRY_TXT": "SELECT A, B FROM T7", "HDR_LST": None}])
    assert expected.text == "Wellpoint Vanderbilt"
    assert expected.tables is None


def test_header_labels_may_be_a_python_literal_list():
    comp = ComponentSpec(kind="table_headers", component_types=["TABLE"])
    runner, _ = _runner([])
    assert source._header_labels(runner, {"HDR_LST": "['A', 'B']"}, comp, None) == ["A", "B"]
    assert source._header_labels(runner, {"HDR_LST": '["A", ""]'}, comp, None) == ["A", ""]
    assert source._header_labels(runner, {"HDR_LST": None}, comp, None) == []


def test_table_cells_lose_the_query_html_like_text_does():
    """`<font size="11">1. X<br/>&nbsp;&nbsp;01/01</font>` is drawn as `1. X 01/01`: structured tables must compare that."""
    from pdfreport.validate.profile import DEFAULT_CLEANUP, CleanupChain
    cleanup = CleanupChain.compile(DEFAULT_CLEANUP, "t")
    comp = ComponentSpec(kind="tables", component_types=["TABLE"], cleanup=cleanup)
    area = AreaSpec(name="X", level="provider", indicator="tables", components=(comp,))
    runner, _ = _runner([("FROM T8", ["EPS", "N"], [['<font size="11">1. Bypass<br/>&nbsp;&nbsp;&nbsp;01/01/2025</font>', "5"]])])
    expected = source.area_expected(runner, load("interim"), area,
                                    [{"CMPNT_TYPE": "table", "QRY_TXT": "SELECT EPS, N FROM T8", "HDR_LST": '["Episode", "Count"]'}])
    assert expected.tables[0].rows == [["1. Bypass 01/01/2025", "5"]]


def test_header_texts_are_expected_first_and_once_per_page_of_the_section():
    from dataclasses import replace
    from pdfreport.validate.profile import DEFAULT_CLEANUP, CleanupChain
    comp = ComponentSpec(kind="text", component_types=["TEXT"], cleanup=CleanupChain.compile(DEFAULT_CLEANUP, "t"))
    area = AreaSpec(name="X", level="provider", indicator="text", header_sql=("SELECT 'Report Date: Feb' FROM H1",), extra_pages=1, components=(comp,))
    runner, _ = _runner([("FROM H1", ["C"], [["Report Date: Feb"]]), ("FROM T1", ["X"], [["Body"]])])
    expected = source.area_expected(runner, load("interim"), area, [{"CMPNT_TYPE": "text", "QRY_TXT": "SELECT X FROM T1", "HDR_LST": ""}])
    assert expected.text == "Report Date: Feb Report Date: Feb Body"          # two pages, header first
    none = source.area_expected(runner, load("interim"), replace(area, header_sql=()), [{"CMPNT_TYPE": "text", "QRY_TXT": "SELECT X FROM T1", "HDR_LST": ""}])
    assert none.text == "Body"
