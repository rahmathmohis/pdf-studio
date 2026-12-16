import test from "node:test";
import assert from "node:assert/strict";
import { GUIDES, readModel, changes, problems, checkColumns, readNamed, writeNamed, writeSlot, splitList } from "../../src/pdfreport/designer/static/js/panels/chartguides.js";

const area = GUIDES.area_graph;
const layout = { QRY_TXT: "SELECT 1, 2", QRY_TXT_SCNDRY: { mode: "named", queries: [{ name: "cost_zones", sql: "SELECT 1, 2" }] }, IMG_WDTH_PX: 521, IMG_HGHT_PX: 155 };
const chart = { COLORS: "#ADEBAD,#F0F0F0,#FFDAC2", AREA_LN_PARAMS: "#0066CC,2.25,D,7.7", THRSHLD_LN_CLR: "#FF9999", ZONE_LABELS: "a,b,c" };

test("the model reads each query from the column the renderer reads it from", () => {
  const m = readModel(area, layout, chart);
  assert.equal(m.queries.data, "SELECT 1, 2");
  assert.equal(m.queries.cost_zones, "SELECT 1, 2");
  assert.equal(m.queries.max_y_limit, "");
  assert.equal(m.slots.zone2, "#F0F0F0");
  assert.equal(m.slots.marker, "D");
  assert.equal(m.slots.width, "2.25");
});

test("changing one colour rewrites only that entry of its list column", () => {
  const before = readModel(area, layout, chart), m = readModel(area, layout, chart);
  m.slots.zone2 = "#112233";
  const out = changes(area, m, before, layout, chart);
  assert.deepEqual(out, { layout: {}, chart: { COLORS: "#ADEBAD,#112233,#FFDAC2" } });
});

test("two edits to one list column both land", () => {
  const before = readModel(area, layout, chart), m = readModel(area, layout, chart);
  m.slots.line = "#ff0000"; m.slots.msize = "9";
  assert.equal(changes(area, m, before, layout, chart).chart.AREA_LN_PARAMS, "#ff0000,2.25,D,9");
});

test("a second query is saved as a named query next to the others", () => {
  const before = readModel(area, layout, chart), m = readModel(area, layout, chart);
  m.queries.max_y_limit = "SELECT 900";
  const out = changes(area, m, before, layout, chart);
  assert.deepEqual(out.layout.QRY_TXT_SCNDRY.queries.map((q) => q.name), ["cost_zones", "max_y_limit"]);
});

test("an emptied optional query is dropped, a short list column is padded from the guide", () => {
  const before = readModel(area, layout, chart), m = readModel(area, layout, chart);
  m.queries.cost_zones = "";
  assert.deepEqual(changes(area, m, before, layout, chart).layout.QRY_TXT_SCNDRY.queries, []);
  assert.equal(writeSlot(area.colors[1], "#000000", { COLORS: "#111111" }, area.pads), "#111111,#000000,#FFDAC2");
});

test("problems name the box and say what to do", () => {
  const m = readModel(area, {}, {});
  assert.match(problems(area, m)[0], /Your numbers over time/);
  m.queries.data = "DROP TABLE x"; m.queries.cost_zones = "SELECT 1,2";
  assert.match(problems(area, m)[0], /must start with SELECT/);
});

test("checkColumns tells too few columns, extra rows and empty results apart", () => {
  const zones = area.queries[1];
  assert.match(checkColumns(zones, ["a"], [[1]]), /needs 2/);
  assert.match(checkColumns(zones, ["a", "b"], [[1, 2], [3, 4]]), /only the first row/);
  assert.match(checkColumns(zones, ["a", "b"], []), /skipped/);
  assert.equal(checkColumns(zones, ["a", "b"], [[1, 2]]), "");
  assert.match(checkColumns(area.queries[0], ["a", "b"], []), /left out/);
});

test("named queries round-trip, including an older python-dict text", () => {
  assert.deepEqual(readNamed("{'cost_zones': 'SELECT 1'}"), { cost_zones: "SELECT 1" });
  assert.deepEqual(writeNamed({ a: "x", b: " " }, ["a", "b"]), { mode: "named", queries: [{ name: "a", sql: "x" }] });
  assert.deepEqual(splitList("a, b ,c"), ["a", "b", "c"]);
});

import { GUIDES as G2, readSlot as rs2, writeSlot as ws2, allSlots as all2 } from "../../src/pdfreport/designer/static/js/panels/chartguides.js";
test("a slot inside a list column (value box entries) reads and writes one field and keeps the rest", () => {
  const slot = G2.area_graph.looks.flatMap((g) => g.items).find((i) => i.id === "vb1size");
  const chart = { THRSHLD_VAL_LBL_PARAMS: JSON.stringify(["11,normal,square,0.45,white,#33CC33,1.3", "11,normal,square,0.45,white,#D3D3D3,1.3"]) };
  assert.equal(rs2(slot, chart), "11");
  const next = JSON.parse(ws2(slot, "14", chart, G2.area_graph.pads));
  assert.equal(next[1], "14,normal,square,0.45,white,#D3D3D3,1.3");
  assert.equal(next[0], "11,normal,square,0.45,white,#33CC33,1.3");
  assert.ok(all2(G2.area_graph).length > 30);
});
