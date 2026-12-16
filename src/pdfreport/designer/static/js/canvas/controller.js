// Pointer interaction on the stage: select, drag to reorder, drag handles to resize.
import { dragSize, dropTarget, planMove, resizeColumns } from "./interact.js";
import { findPart, setColumnWidth, columnCount } from "./parts.js";

export function attachCanvas({ stage, store, commands }) {
  let gesture = null;

  const pageAt = (x, y) => [...stage.querySelectorAll(".page")].find((el) => {
    const b = el.getBoundingClientRect();
    return x >= b.left && x <= b.right && y >= b.top && y <= b.bottom;
  });
  const toPt = (pageEl, x, y) => {
    const b = pageEl.getBoundingClientRect(), k = b.width / +pageEl.dataset.w;
    return { x: (x - b.left) / k, y: (y - b.top) / k, k };
  };
  const layoutRows = () => store.get().view.rows.filter((r) => r.table === "layout");

  function select(id, e) {
    const s = store.get();
    if (e.shiftKey || e.ctrlKey || e.metaKey) {
      const has = s.selection.includes(id);
      return commands.select(has ? s.selection.filter((x) => x !== id) : [...s.selection, id]);
    }
    if (!s.selection.includes(id)) return commands.select([id]);
  }

  stage.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    const handle = e.target.closest(".handle");
    const box = e.target.closest(".rowbox");
    if (handle && handle.classList.contains("cellh") && box) {       // a cell's edge: column width or row height
      const pb = handle.closest(".partbox"), s = store.get(), id = box.dataset.row, pageEl = box.closest(".page");
      const part = findPart(s.preview.rects, id, pb.dataset.part), k = pageEl.getBoundingClientRect().width / +pageEl.dataset.w, axis = handle.dataset.axis;
      gesture = { kind: "cellsize", id, axis, pb, k, part, start: axis === "col" ? part.w : part.h, x0: e.clientX, y0: e.clientY, value: null };
      e.preventDefault();
      return;
    }
    if (handle && box) {
      const id = box.dataset.row, s = store.get();
      const row = s.view.rows.find((r) => r.id === id);
      const rect = s.preview.rects.find((r) => r.row === id && String(r.page) === box.closest(".page").dataset.page);
      const axis = handle.dataset.axis, column = resizeColumns(row.type)[axis];
      const pageEl = box.closest(".page"), k = pageEl.getBoundingClientRect().width / +pageEl.dataset.w;
      gesture = { kind: "resize", id, axis, column, box, k, start: axis === "h" ? rect.h : rect.w, x0: e.clientX, y0: e.clientY, value: null };
      e.preventDefault();
      return;
    }
    if (box) {
      const id = box.dataset.row, wasSelected = store.get().selection.includes(id);
      const part = e.target.closest(".partbox"), plain = !(e.shiftKey || e.ctrlKey || e.metaKey);
      if (part && plain && !e.altKey) { gesture = { kind: "press", id, wasSelected, part: part.dataset.part, x0: e.clientX, y0: e.clientY, moved: false, modifier: false }; e.preventDefault(); return; }
      select(id, e);
      gesture = { kind: "press", id, wasSelected, x0: e.clientX, y0: e.clientY, moved: false, modifier: e.shiftKey || e.ctrlKey || e.metaKey };
      e.preventDefault();
    } else if (!e.target.closest(".overlay-msg")) {
      commands.select([]);
    }
  });

  const onMove = (e) => {
    if (!gesture) return;
    if (gesture.kind === "resize") {
      const d = gesture.axis === "h" ? e.clientY - gesture.y0 : e.clientX - gesture.x0;
      gesture.value = dragSize(gesture.start, d, gesture.k, e.altKey);
      gesture.box.style[gesture.axis === "h" ? "height" : "width"] = `${gesture.value * gesture.k}px`;
      gesture.box.querySelector(".tag")?.replaceChildren(`${gesture.axis === "h" ? "height" : "width"} ${gesture.value} pt`);
      return;
    }
    if (gesture.kind === "cellsize") {
      const col = gesture.axis === "col";
      gesture.value = dragSize(gesture.start, col ? e.clientX - gesture.x0 : e.clientY - gesture.y0, gesture.k, e.altKey);
      const row = store.get().preview.rects.find((r) => r.row === gesture.id);
      gesture.pb.style[col ? "width" : "height"] = `${(gesture.value / (col ? row.w : row.h)) * 100}%`;
      return;
    }
    if (!gesture.moved && Math.hypot(e.clientX - gesture.x0, e.clientY - gesture.y0) < 5) return;
    gesture.moved = true;
    if (gesture.part && !store.get().selection.includes(gesture.id)) commands.select([gesture.id]);
    document.body.classList.add("dragging");
    stage.querySelectorAll(".drop-line").forEach((el) => el.remove());
    const pageEl = pageAt(e.clientX, e.clientY);
    gesture.target = null;
    if (!pageEl) return;
    const { x, y } = toPt(pageEl, e.clientX, e.clientY), s = store.get();
    const ids = s.selection.includes(gesture.id) ? s.selection : [gesture.id];
    const rects = s.preview.rects.filter((r) => String(r.page) === pageEl.dataset.page && !ids.includes(r.row));
    const t = dropTarget(rects, x, y);
    if (!t) return;
    gesture.target = { ...t, ids };
    const W = +pageEl.dataset.w, H = +pageEl.dataset.h;
    pageEl.querySelector(".layer").append(Object.assign(document.createElement("div"), { className: "drop-line",
      style: `left:${(t.x / W) * 100}%;width:${(t.w / W) * 100}%;top:calc(${(t.lineY / H) * 100}% - 1px)` }));
  };
  window.addEventListener("pointermove", onMove);

  const onUp = async () => {
    const g = gesture; gesture = null;
    if (!g) return;
    document.body.classList.remove("dragging");
    stage.querySelectorAll(".drop-line").forEach((el) => el.remove());
    try {
      if (g.kind === "cellsize") {
        const s = store.get(), f = s.row && s.row.id === g.id ? s.row.fields : null;
        if (g.value === null || g.value === g.start || !f) return store.set({});
        if (g.axis === "col") {
          const cols = columnCount(s.preview.rects.filter((r) => r.row === g.id).flatMap((r) => r.parts || []));
          await commands.setField(g.id, "CLM_WDTH", setColumnWidth(f.CLM_WDTH, g.part.col, g.value, cols));
        } else await commands.setField(g.id, "ELMNT_HGHT", Math.max(1, Math.round(g.value / Math.max(1, g.rows || 1))));
      } else if (g.kind === "resize") {
        if (g.value !== null && g.value !== g.start) await commands.setField(g.id, g.column, g.value);
        else store.set({});                       // nothing changed: redraw the box at its old size
      } else if (g.moved && g.target) {
        const ops = planMove(layoutRows(), g.target.ids, g.target.row, g.target.side);
        if (ops.length) await commands.batch(ops, g.target.ids);
      } else if (!g.moved && g.part) {
        await commands.selectPart(g.id, g.part);  // a click on a cell or a chart element selects it (and its row)
      } else if (!g.moved && !g.modifier) {
        store.set({ part: null });
        if (g.wasSelected) await commands.select([g.id]);   // a plain click on part of a multi-selection selects just that row
      }
    } catch (e) { /* the status bar already shows the message */ }
  };
  window.addEventListener("pointerup", onUp);
  return () => { window.removeEventListener("pointermove", onMove); window.removeEventListener("pointerup", onUp); };
}
