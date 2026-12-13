import pytest

from pdfreport.data.guard import check_read_only
from pdfreport.data.template import compile_template
from pdfreport.errors import QueryError

ALLOWED = {"temp_prov_tin", "temp_cntrct_nm", "cntrct_seq_nbr"}


def test_quoted_placeholder_alone_becomes_one_bind_marker():
    c = compile_template("SELECT 1 FROM {db_name}.S.T WHERE TIN = '{temp_prov_tin}'", "DB1", ALLOWED)
    assert c.sql == "SELECT 1 FROM DB1.S.T WHERE TIN = ?" and c.names == ("temp_prov_tin",)


def test_placeholder_inside_a_longer_literal_is_split_and_bound():
    c = compile_template("SELECT '[{cntrct_seq_nbr}. {temp_cntrct_nm}] C'", "DB1", ALLOWED)
    assert c.sql == "SELECT ('[' || ? || '. ' || ? || '] C')" and c.names == ("cntrct_seq_nbr", "temp_cntrct_nm")


def test_dollar_quoted_text_is_treated_as_a_literal():
    c = compile_template("SELECT $$it's {temp_cntrct_nm}$$", "DB1", ALLOWED)
    assert c.sql == "SELECT ('it''s ' || ?)"


def test_quote_in_a_bound_value_cannot_change_the_statement():
    c = compile_template("SELECT 1 WHERE N = '{temp_cntrct_nm}'", "DB1", ALLOWED)
    assert "?" in c.sql and "O'Brien" not in c.sql


def test_placeholder_outside_a_literal_is_refused():
    with pytest.raises(QueryError):
        compile_template("SELECT {temp_prov_tin}", "DB1", ALLOWED)


def test_unknown_placeholder_is_refused():
    with pytest.raises(QueryError, match="unknown placeholder"):
        compile_template("SELECT '{nope}'", "DB1", ALLOWED)


def test_database_name_must_be_an_identifier():
    with pytest.raises(QueryError):
        compile_template("SELECT 1", "DB1; DROP", ALLOWED)


@pytest.mark.parametrize("sql", ["SELECT 1", "with a as (select 1) select * from a", "SELECT 'a;b' -- note;",
                                 "SELECT UPDATE_DT FROM T", "SELECT REPLACE(X, 'a', 'b') FROM T;"])
def test_guard_accepts_read_only_queries(sql):
    check_read_only(sql)


@pytest.mark.parametrize("sql", ["DELETE FROM T", "SELECT 1; SELECT 2", "SELECT 1; DROP TABLE T", "CREATE TABLE T (A INT)",
                                 "WITH a AS (SELECT 1) INSERT INTO T SELECT * FROM a", "SELECT $$x$$", "SELECT 1 /* open"])
def test_guard_refuses_anything_else(sql):
    with pytest.raises(QueryError):
        check_read_only(sql)
