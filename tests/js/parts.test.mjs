import test from "node:test";
import assert from "node:assert/strict";
import { partKey, findPart, partStyle, partOrder, upsertRule, ruleValue, rangeOf, setColumnWidth, columnWidth, columnCount, cellChartParams, SIMPLE_KEYS, SIMPLE_KIND, CHART_KEYS, chartKeysFor } from "../../src/pdfreport/designer/static/js/canvas/parts.js";

const cell = (row, col, x = 0, y = 0, w = 10, h = 5) => ({ kind: "cell", row, col, label: `r${row}c${col}`, x, y, w, h });

test("part keys are stable and distinguish cells and chart elements", () => {
  assert.equal(partKey(cell(1, 2)), "cell:1:2");
  assert.notEqual(partKey({ kind: "bar", label: "Shape 1" }), partKey({ kind: "bar", label: "Shape 2" }));
  assert.notEqual(partKey({ kind: "bar", label: "Shape 1", cell: { row: 1, col: 2 } }), partKey({ kind: "bar", label: "Shape 1", cell: { row: 2, col: 2 } }));
});

test("findPart looks through every rectangle of a row (a split table has several)", () => {
  const rects = [{ row: "a", parts: [cell(0, 0)] }, { row: "a", parts: [cell(9, 1)] }, { row: "b", parts: [cell(9, 1)] }];
  assert.equal(findPart(rects, "a", "cell:9:1").row, 9);
  assert.equal(findPart(rects, "a", "cell:3:3"), null);
});

test("partStyle is relative to the row box, in percent", () => {
  assert.deepEqual(partStyle({ w: 200, h: 100 }, { x: 50, y: 10, w: 100, h: 50 }), { left: "25%", top: "10%", width: "50%", height: "50%" });
  assert.equal(partStyle({ w: 0, h: 0 }, cell(0, 0)).left, "0%");
});

test("chart parts are tested before the cell that holds them", () => {
  const order = partOrder([cell(0, 0), { kind: "bar", label: "x" }, cell(0, 1)]);
  assert.deepEqual(order.map((p) => p.kind), ["bar", "cell", "cell"]);
});

test("style rules are replaced per command and range, and an empty value removes one", () => {
  let rules = ["GRID,0,0,-1,-1,0.5,black"];
  rules = upsertRule(rules, "BACKGROUND", ["1", "2", "1", "2"], "#ff0000");
  rules = upsertRule(rules, "BACKGROUND", ["1", "2", "1", "2"], "#00ff00");
  assert.deepEqual(rules, ["GRID,0,0,-1,-1,0.5,black", "BACKGROUND,1,2,1,2,#00ff00"]);
  assert.equal(ruleValue(rules, "BACKGROUND", ["1", "2", "1", "2"]), "#00ff00");
  assert.equal(ruleValue(rules, "BACKGROUND", ["0", "0", "0", "0"]), "");
  assert.deepEqual(upsertRule(rules, "BACKGROUND", ["1", "2", "1", "2"], ""), ["GRID,0,0,-1,-1,0.5,black"]);
});

test("scopes cover a cell, its column or its row", () => {
  const p = cell(3, 2);
  assert.deepEqual(rangeOf("cell", p), ["2", "3", "2", "3"]);
  assert.deepEqual(rangeOf("column", p), ["2", "0", "2", "-1"]);
  assert.deepEqual(rangeOf("row", p), ["0", "3", "-1", "3"]);
});

test("column widths keep the other columns and fill gaps with *", () => {
  assert.equal(setColumnWidth("250,176,*", 1, 100, 3), "250,100,*");
  assert.equal(setColumnWidth("", 2, 80, 4), "*,*,80,*");
  assert.equal(columnWidth("250,176,*", 1), "176");
  assert.equal(columnWidth("", 0), "");
  assert.equal(columnCount([cell(0, 0), cell(0, 3), { kind: "bar" }]), 4);
});

test("the chart of a table column comes from IMG_CLMNS_PARAMS", () => {
  assert.deepEqual(cellChartParams({ 2: { page_nmbr: 1 } }, 2), { page_nmbr: 1 });
  assert.deepEqual(cellChartParams("{'2': {'page_nmbr': 1}}", 2), { page_nmbr: 1 });
  assert.equal(cellChartParams({ 2: {} }, 5), null);
  assert.equal(cellChartParams("not json", 2), null);
});

test("every simple chart type documents the controls it reads", () => {
  const types = ["simple_bar", "simple_hbar", "simple_line", "simple_pie", "simple_scatter", "simple_gauge",
    "simple_sparkline", "simple_column", "simple_area", "simple_cost_band", "simple_quartile_bar",
    "simple_distribution", "simple_icon_badge"];
  for (const t of types) {
    assert.ok(Array.isArray(CHART_KEYS[t]) && CHART_KEYS[t].length >= 0, t);
    for (const k of CHART_KEYS[t]) assert.ok(k in SIMPLE_KIND || k === "decimals" || k === "prefix" || k === "suffix", `${t}.${k}`);
  }
});

test("the inspector shows only the keys a chart type reads for that element kind", () => {
  // wedge parts exist only in pies: hole/percent show up there and nowhere else
  assert.deepEqual(chartKeysFor("wedge", "simple_pie"), ["colors", "hole", "percent", "label_min_frac"]);
  assert.equal(chartKeysFor("wedge", "simple_bar").includes("hole"), false);
  // a column bar cannot edit pie-only controls
  assert.equal(chartKeysFor("bar", "simple_column").includes("hole"), false);
  assert.ok(chartKeysFor("bar", "simple_column").includes("mode"));
  // an icon badge only exposes its own few keys (a box/diamond badge: shape, size, colours)
  assert.deepEqual(chartKeysFor("box", "simple_icon_badge"), ["shape", "size", "color", "fill_color"]);
  assert.deepEqual(chartKeysFor("bar", "simple_icon_badge"), ["color", "shape", "size", "fill_color"]);
  // unknown kinds fall back to the title
  assert.deepEqual(chartKeysFor("sparkle", "simple_line"), ["title"]);
});

test("every SIMPLE_KEYS value names a declared control kind", () => {
  for (const [kind, keys] of Object.entries(SIMPLE_KEYS)) {
    for (const k of keys) assert.ok(k in SIMPLE_KIND, `${kind}.${k} has no kind`);
  }
});
