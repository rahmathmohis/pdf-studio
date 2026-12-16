import test from "node:test";
import assert from "node:assert/strict";
import { buildSql, condition, quickConditions } from "../../src/pdfreport/designer/static/js/panels/querysql.js";

const base = { schema: "CRCA_ANTM_DX", table: "T", cols: [{ name: "A" }, { name: "B" }] };

test("a plain select lists the chosen columns", () => {
  assert.equal(buildSql(base), "SELECT A, B\nFROM {db_name}.CRCA_ANTM_DX.T");
});
test("run values become quoted placeholders the engine binds", () => {
  const sql = buildSql({ ...base, where: [{ col: "TIN", op: "=", mode: "run", value: "temp_prov_tin" }, { col: "A", op: "LIKE", mode: "text", value: "it's" }] });
  assert.match(sql, /WHERE TIN = '\{temp_prov_tin\}'\n {2}AND A LIKE '%it''s%'/);
});
test("an aggregate groups by the other columns and sorts by its label", () => {
  const sql = buildSql({ ...base, cols: [{ name: "A" }, { name: "B", agg: "SUM", alias: "TOTAL_B" }], order: { col: "B", dir: "DESC" }, limit: 5 });
  assert.equal(sql, "SELECT A, SUM(B) AS TOTAL_B\nFROM {db_name}.CRCA_ANTM_DX.T\nGROUP BY A\nORDER BY TOTAL_B DESC\nLIMIT 5");
});
test("numbers must be numbers and names must be identifiers", () => {
  assert.throws(() => condition({ col: "A", op: ">", mode: "number", value: "x" }));
  assert.throws(() => buildSql({ ...base, cols: [{ name: "A; DROP TABLE X" }] }));
  assert.throws(() => buildSql({ ...base, table: "T; DELETE" }));
});
test("empty choices make no query", () => {
  assert.equal(buildSql({ ...base, cols: [] }), "");
  assert.equal(buildSql({ ...base, table: "" }), "");
});
test("quick conditions follow the table's real columns", () => {
  const q = quickConditions([{ name: "PRNCPL_ACCTBL_PROV_TIN" }, { name: "CNTRCT_ID" }, { name: "X" }]);
  assert.deepEqual(q.map((x) => x.c.value), ["temp_prov_tin", "temp_cntrct_id"]);
  assert.deepEqual(quickConditions([{ name: "X" }]), []);
});
