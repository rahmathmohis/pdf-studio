import test from "node:test";
import assert from "node:assert/strict";
import { waitingOn, resetAfter, complete } from "../../src/pdfreport/designer/static/js/views/filter-form.js";
import { filterProblems } from "../../src/pdfreport/designer/static/js/views/filters-editor.js";

const month = { name: "report_month", label: "Report month", sql: "SELECT 1", level: "run", required: true, default: "" };
const contract = { name: "contract", label: "Contract", sql: "SELECT 1 WHERE m = '{report_month}' AND t = '{temp_prov_tin}'", level: "provider", required: false, default: "" };

test("a provider-level filter waits for a provider and for the filters it names", () => {
  assert.deepEqual(waitingOn([month, contract], 1, {}, ""), ["a provider", "Report month"]);
  assert.deepEqual(waitingOn([month, contract], 1, { report_month: "x" }, "123456789"), []);
  assert.deepEqual(waitingOn([month, contract], 0, {}, ""), []);
});
test("a blank optional filter does not hold back the filters after it", () => {
  const period = { ...month, name: "period", label: "Period", required: false };
  const run = { ...month, name: "run_end", label: "Run end", sql: "SELECT 1 WHERE p = '{period}'", required: false };
  assert.deepEqual(waitingOn([period, run], 1, {}, ""), []);
});
test("changing a filter clears the ones after it", () => {
  assert.deepEqual(resetAfter([month, contract], 0, { report_month: "x", contract: "c" }), { report_month: "x" });
});
test("a run is ready when every required filter has a value or a default", () => {
  assert.equal(complete([month, contract], {}), false);
  assert.equal(complete([month, contract], { report_month: "x" }), true);
  assert.equal(complete([{ ...month, default: "d" }], {}), true);
});
test("filter problems name the bad filter", () => {
  assert.deepEqual(filterProblems([month, contract]), {});
  assert.ok(filterProblems([{ ...month, name: "Bad Name" }])[0]);
  assert.ok(filterProblems([month, { ...contract, name: "report_month" }])[1]);
  assert.ok(filterProblems([{ ...month, sql: "DROP TABLE x" }])[0]);
});
