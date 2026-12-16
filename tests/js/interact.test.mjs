// Run with: node --test tests/js
import test from "node:test";
import assert from "node:assert/strict";
import { baseType, clamp, dragSize, gridSnap, hit, nudge, orderBetween, planMove, neighbour, resizeColumns } from "../../src/pdfreport/designer/static/js/canvas/interact.js";
import { createStore, initialState, primary } from "../../src/pdfreport/designer/static/js/core/store.js";

test("base type drops the optional suffix and only spacers and pictures resize", () => {
  assert.equal(baseType("Table_OPTNL"), "table");
  assert.equal(resizeColumns("empty_space_optnl").h, "SPC_HGHT");
  assert.equal(resizeColumns("table"), null);
});
test("clamp bounds", () => { assert.equal(clamp(5, 1, 3), 3); assert.equal(clamp(-1, 1, 3), 1); });
test("grid snap snaps to the nearest step and is free at step 0", () => {
  assert.equal(gridSnap(47, 10), 50);
  assert.equal(gridSnap(47.4, 10), 50);
  assert.equal(gridSnap(42, 10), 40);
  assert.equal(gridSnap(42, 0), 42);
});
test("nudge moves one point per tick and tenths with fine", () => {
  assert.equal(nudge(10, 1), 11);
  assert.equal(nudge(10, -1), 9);
  assert.equal(nudge(10, 1, true), 10.1);
  assert.equal(nudge(10.1, -1, true), 10);
});
test("drag size follows the pointer and never goes below 0", () => {
  assert.ok(dragSize(20, 10, 2) > 20);
  assert.equal(dragSize(5, -1000, 2), 0);
});
test("hit picks the rectangle under the point", () => {
  const rects = [{ row: "a", x: 0, y: 0, w: 10, h: 10 }, { row: "b", x: 0, y: 10, w: 10, h: 10 }];
  assert.equal(hit(rects, 5, 15).row, "b");
  assert.equal(hit(rects, 50, 50), null);
});
test("order between two neighbours is strictly between", () => {
  const v = orderBetween(1, 2); assert.ok(v > 1 && v < 2);
  assert.ok(orderBetween(null, 1) < 1); assert.ok(orderBetween(3, null) > 3);
});
test("moving a row to the front of its frame gives it the smallest order", () => {
  const rows = [1, 2, 3].map((o) => ({ id: "r" + o, page: 1, frame: 1, order: o }));
  const ops = planMove(rows, ["r3"], "r1", "before");
  const mv = ops.find((o) => o.args.id === "r3");
  assert.ok(mv, "r3 is moved");
  const others = ops.filter((o) => o.args.id !== "r3").map((o) => o.args.order);
  assert.ok(others.every((x) => mv.args.order < x));
});
test("neighbour walks the outline and stays on the last row at the end", () => {
  const rows = [{ id: "a", page: 1, frame: 1, order: 1 }, { id: "b", page: 1, frame: 1, order: 2 }];
  assert.equal(neighbour(rows, "a", 1), "b");
  assert.equal(neighbour(rows, "b", 1), "b");
});
test("store notifies subscribers and selection primary is the last id", () => {
  const s = createStore(structuredClone(initialState)); let n = 0;
  s.subscribe(() => n++); s.set({ selection: ["x", "y"] });
  assert.equal(n, 1); assert.equal(primary(s.get()), "y");
});
