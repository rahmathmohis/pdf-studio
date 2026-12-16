// Charts drawn inside table cells (IMG_CLMNS_PARAMS) and the extra queries of a chart (QRY_TXT_SCNDRY).
import { h } from "../../ui/dom.js";
import { control, field, jsonEditor } from "./controls.js";

export function cellsForm(fields, value, save, redraw) {
  const cur = JSON.parse(JSON.stringify(value || []));
  const parts = cur.map((c, i) => h("div", { class: "cell-card" },
    field("Column", h("input", { value: c.column ?? "", class: "tnum", onchange: (e) => { c.column = e.target.value; save(cur); } })),
    ...fields.map((f) => field(f.label, control(f, c[f.name], (v) => { c[f.name] = v; save(cur); }))),
    h("button", { class: "btn small danger", onclick: () => { cur.splice(i, 1); save(cur); } }, "Remove")));
  parts.push(h("button", { class: "btn small", onclick: () => { cur.push({ column: "" }); redraw && redraw(cur); } }, "+ Chart cell"));
  return h("div", {}, ...parts, jsonEditor(value, (v) => save(v || [])));
}

export function secondaryForm(value, save, redraw) {
  const cur = JSON.parse(JSON.stringify(value || { mode: "none" }));
  const push = () => save(cur.mode === "none" ? null : cur);
  const mode = h("select", { onchange: (e) => { cur.mode = e.target.value; if (cur.mode === "named") cur.queries = cur.queries || []; push(); redraw && redraw(cur); } },
    ...[["none", "None"], ["sql", "One query"], ["named", "Named queries"]].map(([v, t]) => h("option", { value: v, selected: (cur.mode || "none") === v }, t)));
  const parts = [mode];
  if (cur.mode === "sql") parts.push(h("textarea", { value: cur.sql ?? "", spellcheck: false, rows: 6, onchange: (e) => { cur.sql = e.target.value; push(); } }));
  if (cur.mode === "named") {
    cur.queries.forEach((q, i) => parts.push(h("div", { class: "cell-card" },
      field("Name", h("input", { value: q.name, placeholder: "cost_zones, color_thresholds, x_axis_query", onchange: (e) => { q.name = e.target.value; push(); } })),
      field("Query", h("textarea", { value: q.sql ?? "", spellcheck: false, rows: 5, onchange: (e) => { q.sql = e.target.value; push(); } })),
      h("button", { class: "btn small danger", onclick: () => { cur.queries.splice(i, 1); push(); } }, "Remove"))));
    parts.push(h("button", { class: "btn small", onclick: () => { cur.queries.push({ name: "", sql: "" }); redraw && redraw(cur); } }, "+ Query"));
  }
  return h("div", {}, ...parts, jsonEditor(value, (v) => save(v)));
}
