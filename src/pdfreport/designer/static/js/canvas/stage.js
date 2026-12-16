// Draws the preview pages and the clickable row boxes on top of them. It only reads the store.
import { h, clear } from "../ui/dom.js";
import { pageUrl } from "../core/api.js";
import { baseType, resizeColumns } from "./interact.js";
import { kindName, partKey, partOrder, partStyle } from "./parts.js";

const PT = 1;      // preview rectangles are in points; boxes are placed in percent of the page, so zoom never moves them

export function renderStage(stage, state) {
  const inner = stage.querySelector(".stage-inner") || stage.appendChild(h("div", { class: "stage-inner" }));
  const p = state.preview;
  if (!state.view) return void clear(inner).append(h("div", { class: "placeholder" }, "Choose a page section in the toolbar to start."));
  if (!p.pages.length) {
    clear(inner).append(h("div", { class: "placeholder" }, p.loading ? "Rendering the page" : p.error ? p.error : "Press Preview to draw the page. Rows become clickable on it."));
    return;
  }
  const key = p.at + "|" + state.zoom;
  if (inner.dataset.key !== key) {                      // new pictures or zoom: rebuild the pages
    inner.dataset.key = key;
    clear(inner);
    p.pages.forEach((pg, i) => inner.append(h("div", { class: "page", dataset: { page: i + 1, w: pg.width, h: pg.height }, style: { width: `${pg.width * state.zoom}px` } },
      h("div", { class: "num-badge" }, `Page ${i + 1}`), h("img", { src: pageUrl(pg.file, p.at), alt: `Report page ${i + 1}`, draggable: false }), h("div", { class: "layer" }))));
  }
  inner.querySelectorAll(".page").forEach((el) => el.classList.toggle("stale", p.stale || p.loading));
  renderLayers(inner, state);
}

function renderLayers(inner, state) {
  const sel = new Set(state.selection);
  const rows = new Map(state.view.rows.map((r) => [r.id, r]));
  const single = state.selection.length === 1 ? rows.get(state.selection[0]) : null;
  const resize = single ? resizeColumns(single.type) : null;
  inner.querySelectorAll(".page").forEach((pageEl) => {
    const n = +pageEl.dataset.page, W = +pageEl.dataset.w, H = +pageEl.dataset.h;
    const layer = clear(pageEl.querySelector(".layer"));
    for (const r of state.preview.rects.filter((x) => x.page === n)) {
      const row = rows.get(r.row);
      if (!row) continue;
      const type = baseType(row.type);
      const classes = ["rowbox", type === "empty_space" ? "spacer" : "", sel.has(r.row) ? "sel" : "", row.problems.length ? "bad" : ""];
      const box = h("div", { class: classes.filter(Boolean).join(" "), dataset: { row: r.row }, title: `${row.type}: ${row.label}`,
        style: { left: `${(r.x / W) * 100 * PT}%`, top: `${(r.y / H) * 100}%`, width: `${(r.w / W) * 100}%`, height: `${(r.h / H) * 100}%` } });
      if (sel.has(r.row)) box.append(h("span", { class: "tag" }, `${row.type} · row ${row.order}`));
      if (single && single.id === r.row && resize) {
        if (resize.h) box.append(h("span", { class: "handle s", dataset: { axis: "h" } }));
        if (resize.w) box.append(h("span", { class: "handle e", dataset: { axis: "w" } }));
      }
      const chosen = state.part && state.part.row === r.row ? state.part.key : null;
      for (const p of partOrder(r.parts || [])) {
        const key = partKey(p), on = key === chosen;
        box.append(h("span", { class: `partbox k-${p.kind}${on ? " sel" : ""}${p.kind === "cell" && p.row === 0 ? " head" : ""}`, dataset: { part: key, kind: p.kind },
          title: `${kindName(p.kind)}${p.label ? ": " + p.label : ""}${p.kind === "cell" ? ` (row ${p.row + 1}, column ${p.col + 1})` : ""}`, style: partStyle(r, p) },
          on ? h("span", { class: "ptag" }, kindName(p.kind) + (p.label ? " · " + p.label.slice(0, 24) : "")) : null,
          on && p.kind === "cell" ? h("span", { class: "handle e cellh", dataset: { axis: "col" }, title: "Drag to change the column width" }) : null,
          on && p.kind === "cell" ? h("span", { class: "handle s cellh", dataset: { axis: "row" }, title: "Drag to change the row height (all rows)" }) : null));
      }
      layer.append(box);
    }
  });
}
