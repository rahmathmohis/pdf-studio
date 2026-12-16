import test from "node:test";
import assert from "node:assert/strict";
import { defaults, rulesOut, rulesIn, widthsOut, widthsIn, labelsOut, boldOf } from "../../src/pdfreport/designer/static/js/panels/tablemodel.js";

test("settings written as rules read back to the same settings", () => {
  const s = defaults(["A", "B", "C"], ["Name", "Qty", "Cost"]);
  s.header = { on: true, fill: "#e8eefc", text: "#111b2c", bold: true };
  s.zebra = "#f3f6fb"; s.lines = "rows"; s.columns[1].align = "RIGHT"; s.columns[2].align = "RIGHT"; s.columns[2].bold = true;
  const rules = rulesOut(s, "Helvetica");
  const back = rulesIn(rules, ["A", "B", "C"], ["Name", "Qty", "Cost"]);
  assert.deepEqual(back, s);
});
test("rules the designer does not manage are kept as typed", () => {
  const s = rulesIn(["SPAN,0,2,1,2", "BOX,0,0,-1,-1,1,black", "ALIGN,0,0,0,-1,CENTER"], ["A", "B"]);
  assert.deepEqual(s.other, ["SPAN,0,2,1,2", "BOX,0,0,-1,-1,1,black"]);
  assert.equal(s.columns[0].align, "CENTER");
  assert.ok(rulesOut(s).includes("SPAN,0,2,1,2"));
});
test("zebra stripes start below the header only when there is one", () => {
  const s = defaults(["A"]); s.zebra = "#f3f6fb";
  assert.match(rulesOut(s)[0], /^ROWBACKGROUNDS,0,0,/);
  s.header.on = true; assert.ok(rulesOut(s).some((r) => r.startsWith("ROWBACKGROUNDS,0,1,")));
});
test("widths: blank means share the rest, nothing set stores nothing", () => {
  assert.equal(widthsOut([{ width: "" }, { width: "" }]), "");
  assert.equal(widthsOut([{ width: "380" }, { width: "" }]), "380,*");
  assert.deepEqual(widthsIn("380,*", 2), ["380", ""]);
});
test("a blank label falls back to the column name; the bold font follows the table font", () => {
  assert.deepEqual(labelsOut([{ label: "" }, { label: "Rate" }], ["MEASURE", "RATE"]), ["MEASURE", "Rate"]);
  assert.equal(boldOf("calibri"), "calibrib");
  assert.equal(boldOf("Helvetica"), "Helvetica-Bold");
});
