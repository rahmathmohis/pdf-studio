import { h, clear } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { baseType } from "../canvas/interact.js";
import { palette } from "./palette.js";

let adding = false;

export function renderOutline(el, state, commands) {
  clear(el);
  el.append(h("div", { class: "panel-head" }, "Outline",
    h("span", { class: "grow", style: { flex: 1 } }),
    h("button", { class: "btn small" + (adding ? " on" : ""), title: "Add a row", disabled: !state.view, onclick: () => { adding = !adding; renderOutline(el, state, commands); } }, icon("plus", 12), "Add")));
  if (adding && state.view) el.append(palette(state, commands, () => { adding = false; }));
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
      h("span", { class: "pos" }, String(r.order)), h("span", { class: "type" }, baseType(r.type) + (r.type.endsWith("_optnl") ? " ?" : "")),
      h("span", { class: "txt" }, r.label.replace(/^[a-z_]+:\s*/i, "")), r.problems.length ? h("span", { class: "dot", "aria-label": "has problems" }) : null));
  }
  const charts = state.view.rows.filter((x) => x.table === "chart");
  if (charts.length) body.append(h("div", { class: "outline-group" }, "Chart settings"));
  for (const r of charts) body.append(h("div", { class: "orow" + (sel.has(r.id) ? " sel" : ""), onclick: () => commands.select([r.id]) },
    h("span", { class: "pos" }, `p${r.page}`), h("span", { class: "txt" }, r.label)));
  el.append(body);
  const current = body.querySelector(".orow.sel");
  if (current && !current.dataset.seen) current.scrollIntoView({ block: "nearest" });
}
