// Run with: node --test tests/js
import test from "node:test";
import assert from "node:assert/strict";
import { contractOf, detailLines, isProblem, pagesLabel, rowsFromReport, summaryTiles, verdict, worst } from "../../src/pdfreport/designer/static/js/views/validate-model.js";

const check = (status, extra = {}) => ({ area: "A", pc_key: "1.C1.2025-01-01", kind: "text", status, expected: {}, extracted: {}, mismatched_cells: [], header_mismatches: [], ...extra });

test("passes, reorders and nothing-to-compare are not problems; differences and errors are", () => {
  for (const s of ["MATCH", "MATCHED_NORMALIZED", "MATCHED_REORDERED", "NO_DATA", "SKIPPED"]) assert.equal(isProblem(s), false, s);
  for (const s of ["MISMATCH", "MISSING", "ERROR", "SOMETHING_NEW"]) assert.equal(isProblem(s), true, s);
});

test("the worst status wins", () => {
  assert.equal(worst(["MATCH", "MISMATCH", "NO_DATA"]), "MISMATCH");
  assert.equal(worst(["MATCH", "MATCHED_REORDERED"]), "MATCHED_REORDERED");
  assert.equal(worst([]), "NO_DATA");
});

test("the contract id comes from the scan unit key", () => {
  assert.equal(contractOf("352528741.CNTRCT_ASTHMA.2025-01-01"), "CNTRCT_ASTHMA");
  assert.equal(contractOf(""), "");
});

test("rows follow the page order of the PDF, not the area name", () => {
  const report = { areas: [
    { name: "B_LATE", level: "contract", pages: [7], checks: [check("MATCH")] },
    { name: "Z_COVER", level: "provider", pages: [1], checks: [check("MATCH")] },
    { name: "A_MID", level: "contract", pages: [4, 5], checks: [check("MISMATCH"), check("MATCH", { kind: "tables" })] },
  ] };
  const rows = rowsFromReport(report);
  assert.deepEqual(rows.map((r) => r.area), ["Z_COVER", "A_MID", "B_LATE"]);
  assert.equal(rows[1].status, "MISMATCH");
  assert.equal(rows[1].problems, 1);
  assert.equal(rows[1].contract, "C1");
  assert.equal(rows[0].contract, "");                                  // provider-level areas have no contract
});

test("pages read as a short label", () => {
  assert.equal(pagesLabel([3]), "p. 3");
  assert.equal(pagesLabel([3, 4, 5]), "pp. 3-5");
  assert.equal(pagesLabel([0]), "not found");
  assert.equal(pagesLabel([]), "not found");
});

test("summary tiles count errors with failures", () => {
  const tiles = summaryTiles({ checks_total: 48, checks_passed: 31, checks_failed: 1, checks_error: 2, checks_skipped: 14 });
  assert.deepEqual(tiles.map((t) => t[1]), [48, 31, 3, 14]);
  assert.equal(tiles[2][2], "bad");
  assert.equal(summaryTiles({ checks_total: 1, checks_passed: 1 })[2][2], "");
});

test("a text difference lists what is missing and what is extra", () => {
  const lines = detailLines(check("MISMATCH", { first_diff: { pdf_snippet: "a", sf_snippet: "b", tokens: { missing: ["x"], extra: ["y", "z"], missing_total: 1, extra_total: 2 } } }));
  assert.deepEqual(lines.map((l) => l.label), ["Expected but not on the page (1)", "On the page but not expected (2)"]);
  assert.equal(lines[1].text, "y  z");
});

test("a table difference names the row, the column and both values", () => {
  const lines = detailLines(check("MISMATCH", { kind: "tables", mismatched_cells: [{ row: 2, col: "You", col_index: 2, pdf_value: "$136,808", sf_value: "$136,807" }] }));
  assert.equal(lines[0].label, "Row 2, You");
  assert.match(lines[0].text, /\$136,808.*\$136,807/);
});

test("many mismatched cells are capped and an unlocated table is explained", () => {
  const cells = Array.from({ length: 20 }, (_, i) => ({ row: i + 1, col: "c", col_index: 0, pdf_value: "a", sf_value: "b" }));
  const lines = detailLines(check("MISMATCH", { mismatched_cells: cells, expected: { unlocated_tables: 1 } }));
  assert.equal(lines.filter((l) => l.label.startsWith("Row")).length, 12);
  assert.ok(lines.some((l) => /8 more cells/.test(l.text)));
  assert.ok(lines.some((l) => l.label === "Note" && /could not be located/.test(l.text)));
});

test("an error is shown as the error", () => {
  assert.deepEqual(detailLines(check("ERROR", { error: "boom" })), [{ label: "Error", text: "boom" }]);
  assert.deepEqual(detailLines(check("MATCH")), []);
});

test("the verdict reads for each state", () => {
  assert.deepEqual(verdict({ state: "done", summary: { overall: "PASS" } }), { tone: "ok", text: "Passed" });
  assert.equal(verdict({ state: "done", summary: { overall: "FAIL", checks_failed: 2, checks_error: 1 } }).text, "3 to look at");
  assert.equal(verdict({ state: "error" }).tone, "bad");
  assert.equal(verdict({ state: "running" }).text, "Running");
});
