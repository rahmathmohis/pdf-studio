import test from "node:test";
import assert from "node:assert/strict";
import { parseRule, formatRule } from "../../src/pdfreport/designer/static/js/panels/forms/tablestyle.js";
import { insertionPoint, RECIPES } from "../../src/pdfreport/designer/static/js/panels/palette.js";

test("a style rule survives parse and format, including values with commas", () => {
  for (const text of ["BACKGROUND,0,0,-1,0,#4472C4", "LINEBELOW,0,0,-1,0,0.5,white", "SPAN,0,0,1,0", "FONTNAME,0,0,-1,0,Helvetica-Bold"]) {
    assert.equal(formatRule(parseRule(text)), text);
  }
  assert.deepEqual(parseRule("GRID,0,0,-1,-1,0.5,black").range, ["0", "0", "-1", "-1"]);
  assert.equal(parseRule("GRID,0,0,-1,-1,0.5,black").value, "0.5,black");
});
test("a malformed rule keeps its text instead of throwing", () => {
  assert.equal(parseRule("BOX").cmd, "BOX");
  assert.equal(formatRule(parseRule("BOX")), "BOX,0,0,-1,-1");
});
test("new rows go right after the selected one, inside its frame", () => {
  const rows = [1, 2, 3].map((o) => ({ id: "r" + o, table: "layout", page: 2, frame: 1, order: o }));
  const p = insertionPoint(rows, "r1");
  assert.equal(p.PAGE_NMBR, 2); assert.ok(p.ROW_ORDR > 1 && p.ROW_ORDR < 2);
  assert.equal(insertionPoint(rows, "r3").ROW_ORDR, 4);
  assert.equal(insertionPoint(rows, null).ROW_ORDR, 4);
});
test("when the gap is used up the row goes to the end of the frame", () => {
  const rows = [{ id: "a", table: "layout", page: 1, frame: 1, order: 1 }, { id: "b", table: "layout", page: 1, frame: 1, order: 1.01 }];
  assert.equal(insertionPoint(rows, "a").ROW_ORDR, 2);
});
test("every recipe names a component", () => { assert.ok(RECIPES.every(([, , d]) => d.CMPNT_TYPE)); });
