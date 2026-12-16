from pdfreport.designer import savedqueries as sq


def test_placeholders_and_tables():
    sql = "SELECT A FROM {db_name}.S.T1 x JOIN db.s.t2 y ON 1=1 WHERE T = '{temp_prov_tin}' AND M = '{report_month}' AND T2 = '{temp_prov_tin}'"
    assert sq.placeholders(sql) == ["temp_prov_tin", "report_month"]
    assert sq.tables_in(sql) == ["{db_name}.S.T1", "DB.S.T2"]


def test_fill_writes_known_values_only():
    out = sq.fill("SELECT '{a}', '{b}' FROM {db_name}.S.T", {"a": "1"}, "DB")
    assert out == "SELECT '1', '{b}' FROM DB.S.T"
