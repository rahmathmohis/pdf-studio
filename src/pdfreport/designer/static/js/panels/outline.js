import { h, clear } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { baseType } from "../canvas/interact.js";
import { palette, kindOf } from "./palette.js";
import { modal } from "../ui/dialog.js";

let adding = false;

export function renderOutline(el, state, commands) {
  clear(el);
  el.append(h("div", { class: "panel-head" }, "Outline",
    h("span", { class: "grow", style: { flex: 1 } }),
    h("button", { class: "btn small" + (adding ? " on" : ""), title: "Add a row", disabled: !state.view, onclick: () => { adding = !adding; renderOutline(el, state, commands); } }, icon(adding ? "x" : "plus", 12), adding ? "Close" : "Add")));
  if (state.view && !adding) el.append(h("button", { class: "add-hero", onclick: () => { adding = true; renderOutline(el, state, commands); } }, icon("plus", 16), "Add component", h("span", { class: "grow", style: { flex: 1 } }), h("span", { class: "hint" }, "text · table · chart · image")));
  if (adding && state.view) el.append(palette(state, commands, () => { adding = false; renderOutline(el, state, commands); }));
  if (!state.view) return el.append(h("div", { class: "empty" }, "Choose a sub-area."));
  const sel = new Set(state.selection);
  const body = h("div", { class: "panel-body" });
  let group = "";
  for (const r of state.view.rows.filter((x) => x.table === "layout")) {
    const g = `Page ${r.page} · frame ${r.frame}`;
    if (g !== group) { body.append(h("div", { class: "outline-group" }, g)); group = g; }
    body.append(h("div", { class: "orow" + (sel.has(r.id) ? " sel" : "") + (r.problems.length ? " bad" : ""), dataset: { row: r.id },
      title: r.problems.map((p) => p.message).join("\n") || r.label,
      onclick: (e) => commands.select(e.ctrlKey || e.metaKey || e.shiftKey ? (sel.has(r.id) ? state.selection.filter((x) => x !== r.id) : [...state.selection, r.id]) : [r.id]) },
      h("span", { class: "pos" }, String(r.order)), h("span", { class: "kico g-" + kindOf(baseType(r.type))[2], title: kindOf(baseType(r.type))[0] }, icon(kindOf(baseType(r.type))[1], 14)), h("span", { class: "type" }, kindOf(baseType(r.type))[0] + (r.type.endsWith("_optnl") ? " ?" : "")),
      h("span", { class: "txt" }, r.label.replace(/^[a-z_]+:\s*/i, "")), r.problems.length ? h("span", { class: "dot", "aria-label": "has problems" }) : null));
  }
  const charts = state.view.rows.filter((x) => x.table === "chart");
  body.append(h("div", { class: "outline-group" }, "Chart settings", h("button", { class: "btn small ghost", type: "button", title: "Add a chart settings row for a chart drawn on a page, or inside a table cell", onclick: () => addSettings(state, commands) }, icon("plus", 12), "Add settings row")));
  for (const r of charts) body.append(h("div", { class: "orow" + (sel.has(r.id) ? " sel" : ""), onclick: () => commands.select([r.id]) },
    h("span", { class: "pos" }, `p${r.page}`), h("span", { class: "txt" }, `Settings for chart in row ${r.order}`)));
  el.append(body);
  const current = body.querySelector(".orow.sel");
  if (current && !current.dataset.seen) current.scrollIntoView({ block: "nearest" });
}

/** Ask which chart the settings are for (page, frame, row: the same numbers a table cell chart names) and add the row. */
function addSettings(state, commands) {
  const last = state.view.rows.filter((r) => r.table === "layout").slice(-1)[0] || { page: 1, frame: 1, order: 1 };
  const num = (label, value) => h("input", { type: "text", inputMode: "decimal", value: String(value), "aria-label": label, class: "tnum" });
  const page = num("Page", last.page), frame = num("Frame", last.frame), row = num("Row", last.order), err = h("div", { class: "field-error", role: "alert" });
  let shut = () => {};
  modal((close) => (shut = close, { title: "Add chart settings", icon: "chart-bar", focus: () => page,
    body: h("form", { onsubmit: (e) => { e.preventDefault(); go.click(); } }, h("p", { class: "hint" }, "The chart finds its settings by page, frame and row. For a chart inside a table cell use the numbers written in the cell's chart settings."),
      h("div", { class: "range-grid" }, h("label", {}, "Page", page), h("label", {}, "Frame", frame), h("label", {}, "Row", row)), err),
    actions: [h("button", { class: "btn", onclick: () => close() }, "Cancel"), h("button", { class: "btn primary", id: "add-settings-go", onclick: () => go.click() }, "Add settings row")] }));
  const go = { click: async () => {
    if (![page, frame, row].every((i) => i.value.trim() !== "" && !isNaN(Number(i.value)))) return (err.textContent = "Page, frame and row must be numbers.");
    try { await commands.addRow("chart", { PAGE_NMBR: Number(page.value), FRM_NUM: Number(frame.value), ROW_ORDR: Number(row.value) }); shut(); } catch (e) { err.textContent = e.message; }
  } };
}
