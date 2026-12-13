from pathlib import Path

import pytest

from pdfreport.data import script
from pdfreport.errors import QueryError, RowError
from pdfreport.metadata import loader

ROOT = Path(__file__).resolve().parents[1]


def test_sample_files_match_expected_counts():
    layout, chart = loader.SOURCES
    assert len(loader.read(ROOT / "data/metadata" / layout.file, layout)[1]) == 357
    assert len(loader.read(ROOT / "data/metadata" / chart.file, chart)[1]) == 14


def test_null_tokens_become_none_and_empty_cells_stay_empty(tmp_path):
    src = loader.SOURCES[0]
    cols = "|".join(["PDF_SUB_AREA_NM", "PAGE_SUB_AREA_NM", "PAGE_NMBR", "FRM_NUM", "ROW_ORDR", "CMPNT_TYPE", "X"])
    f = tmp_path / "f.txt"
    f.write_text(f"{cols}\nA|B|1|1|1|text|NULL\nA|B|1|1|2|text|null\nA|B|1|1|3|text|\n", encoding="utf-8")
    rows = loader.read(f, src)[1]
    assert [r[-1] for r in rows] == [None, None, ""]   # empty cell stays an empty string


def test_duplicate_key_reports_line(tmp_path):
    src = loader.SOURCES[0]
    cols = "|".join(src.required)
    f = tmp_path / "f.txt"
    f.write_text(f"{cols}\nA|B|1|1|1|text\nA|B|1|1|1|text\n", encoding="utf-8")
    with pytest.raises(RowError, match="line 3.*duplicate"):
        loader.read(f, src)


def test_missing_required_reports_column(tmp_path):
    src = loader.SOURCES[0]
    cols = "|".join(src.required)
    f = tmp_path / "f.txt"
    f.write_text(f"{cols}\nA|B|1|1||text\n", encoding="utf-8")
    with pytest.raises(RowError, match="ROW_ORDR"):
        loader.read(f, src)


def test_ddl_script_only_creates_and_has_no_policy_or_legacy_db():
    stmts = script.statements(ROOT / "sql/ddl.sql", "X_DB")
    assert len(stmts) == 17 and all(s.startswith("CREATE ") for s in stmts)
    assert not any("ROW ACCESS" in s or "D01_" in s for s in stmts)


def test_script_refuses_destructive_statement(tmp_path):
    f = tmp_path / "bad.sql"
    f.write_text("DROP TABLE {db_name}.X;", encoding="utf-8")
    with pytest.raises(QueryError):
        script.statements(f, "X_DB")
