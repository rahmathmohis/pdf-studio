// Pure geometry and planning for the canvas. No DOM here, so it can be tested with plain `node`.

/** Which column a handle changes, per component type. */
export const RESIZABLE = {
  empty_space: { h: "SPC_HGHT" },
  image: { h: "IMG_HGHT_PX", w: "IMG_WDTH_PX" },
  static_image: { h: "IMG_HGHT", w: "IMG_WDTH" },
};
export const baseType = (t) => String(t || "").toLowerCase().replace(/_optnl$/, "");
export const resizeColumns = (type) => RESIZABLE[baseType(type)] || null;

export const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
export const round = (v, step) => Math.round(v / step) * step;

/** Snap a page-space value to the nearest grid step (0 = free). */
export const gridSnap = (v, step) => (step > 0 ? round(v, step) : v);

/** Move a free-position header/logo value by one arrow-key tick (1 pt, or .1 with `fine`). */
export const nudge = (v, dir, fine = false) => +(v + (dir > 0 ? 1 : -1) * (fine ? 0.1 : 1)).toFixed(1);

/** New size in points after dragging `deltaPx` on a page shown at `pxPerPt`. Whole points, or tenths with `fine`. */
export function dragSize(startPt, deltaPx, pxPerPt, fine = false) {
  const step = fine ? 0.1 : 1;
  return Math.max(0, +round(startPt + deltaPx / pxPerPt, step).toFixed(1));
}

/** The rectangle under a point (page coordinates in points), smallest first so nested rows win. */
export function hit(rects, x, y) {
  return rects.filter((r) => x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h)
    .sort((a, b) => a.w * a.h - b.w * b.h)[0] || null;
}

/** Where a dragged row would land: the rectangle nearest to the pointer and whether it goes before or after it. */
export function dropTarget(rects, x, y) {
  if (!rects.length) return null;
  const over = hit(rects, x, y);
  const target = over || rects.reduce((best, r) => {
    const d = Math.abs(r.y + r.h / 2 - y);
    return !best || d < best.d ? { r, d } : best;
  }, null).r;
  const side = y < target.y + target.h / 2 ? "before" : "after";
  return { row: target.row, side, lineY: side === "before" ? target.y : target.y + target.h, x: target.x, w: target.w };
}

/** A row order that sorts strictly between two others (two decimals, as ROW_ORDR stores), or null when there is no room. */
export function orderBetween(prev, next) {
  if (prev == null && next == null) return 1;
  if (prev == null) return next > 1 ? Math.floor(next) - 1 || next / 2 : +(next - 0.5).toFixed(2);
  if (next == null) return Math.floor(prev) + 1;
  const mid = +((prev + next) / 2).toFixed(2);
  return mid > prev && mid < next ? mid : null;
}

/**
 * Operations that move `ids` before or after `targetId`.
 * rows: [{id, page, frame, order}] of layout rows. Returns a list of {op:"move_row", args}, to run as ONE batch.
 */
export function planMove(rows, ids, targetId, side) {
  const target = rows.find((r) => r.id === targetId);
  if (!target || ids.includes(targetId)) return [];
  const moving = rows.filter((r) => ids.includes(r.id)).sort((a, b) => a.page - b.page || a.frame - b.frame || a.order - b.order);
  const column = rows.filter((r) => r.page === target.page && r.frame === target.frame && !ids.includes(r.id))
    .sort((a, b) => a.order - b.order);
  const at = column.findIndex((r) => r.id === targetId) + (side === "after" ? 1 : 0);
  const move = (r, order) => ({ op: "move_row", args: { id: r.id, page: target.page, frame: target.frame, order } });
  if (moving.length === 1) {
    const order = orderBetween(column[at - 1]?.order ?? null, column[at]?.order ?? null);
    if (order !== null && order !== moving[0].order) return [move(moving[0], order)];
    if (order !== null) return [];
  }
  const sequence = [...column.slice(0, at), ...moving, ...column.slice(at)];     // no gap: number the whole frame 1..n
  const ops = [];
  sequence.forEach((r, i) => {
    const wanted = i + 1;
    if (ids.includes(r.id) || r.order !== wanted) ops.push(move(r, wanted));
  });
  return ops;
}

/** The row to select after Up/Down on a row that cannot be resized: the previous or next layout row in reading order. */
export function neighbour(rows, id, step) {
  const sorted = [...rows].sort((a, b) => a.page - b.page || a.frame - b.frame || a.order - b.order);
  const i = sorted.findIndex((r) => r.id === id);
  return i < 0 ? null : (sorted[clamp(i + step, 0, sorted.length - 1)] || null).id;
}
