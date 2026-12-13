// Properties of the selected row. Phase 2 keeps every field the old page had, grouped; Phase 3 refines the grouping.
import { h, clear } from "../ui/dom.js";
import { baseType } from "../canvas/interact.js";
import { control, field, objectForm } from "./forms/controls.js";
import { rulesForm } from "./forms/rules.js";
import { cellsForm, secondaryForm } from "./forms/cells.js";

export function renderInspector(el, state, commands) {
  clear(el);
  const sel = state.selection;
  el.append(h("div", { class: "panel-head" }, "Inspector"));
  if (!state.view) return el.append(h("div", { class: "empty" }, "Nothing open."));
  if (sel.length === 0) return el.append(h("div", { class: "empty" }, "Click a row on the page, or pick one in the outline."));
  if (sel.length > 1) {
    return el.append(h("div", { class: "panel-body" }, h("p", {}, `${sel.length} rows selected.`),
      h("p", { class: "hint" }, "Drag one on the page to move them together. Properties are edited one row at a time."),
      h("div", { style: { display: "flex", gap: "8px" } },
        h("button", { class: "btn small", onclick: () => commands.duplicateRow(sel[sel.length - 1]) }, "Duplicate last"),
        h("button", { class: "btn small danger", onclick: () => commands.deleteRows(sel) }, "Delete all"))));
  }
  const r = state.row;
  if (!r || r.id !== sel[0]) return el.append(h("div", { class: "empty" }, "Loading…"));
  const schema = state.overview.schema, errors = (col) => (state.view.rows.find((x) => x.id === r.id)?.problems || []).filter((p) => p.column === col).map((p) => p.message);
  const save = (column) => (value) => commands.setField(r.id, column, value).catch(() => {});
  const redraw = (column) => (local) => renderInspector(el, { ...state, row: { ...r, fields: { ...r.fields, [column]: local } } }, commands);
  const f = r.fields;
  const body = h("div", { class: "panel-body" });
  el.append(body);

  if (r.table === "chart") {
    body.append(h("div", { class: "group-title" }, "Chart settings"));
    for (const [name, value] of Object.entries(f)) {
      const long = typeof value === "string" && value.length > 60;
      body.append(field(name, control({ kind: long ? "sql" : "text" }, value, save(name)), errors(name)));
    }
    return;
  }
  const type = String(f.CMPNT_TYPE || "").toLowerCase(), optional = type.endsWith("_optnl"), base = baseType(type);
  const pos = ["PAGE_NMBR", "FRM_NUM", "ROW_ORDR"];
  body.append(
    h("div", { class: "group-title" }, "Row"),
    field("Component", h("select", { onchange: (e) => save("CMPNT_TYPE")(e.target.value + (optional ? "_optnl" : "")) },
      ...Object.keys(schema.components).map((c) => h("option", { value: c, selected: c === base }, c))), errors("CMPNT_TYPE")),
    field("Optional", h("label", { style: { display: "flex", gap: "6px", alignItems: "center" } },
      h("input", { type: "checkbox", checked: optional, onchange: (e) => save("CMPNT_TYPE")(base + (e.target.checked ? "_optnl" : "")) }),
      h("span", { class: "hint" }, "left out when its first query returns no rows")), []),
    field("Page · frame · row", h("div", { style: { display: "flex", gap: "6px" } },
      ...pos.map((c) => h("input", { value: f[c], class: "tnum", "aria-label": c, onchange: (e) => commands.setField(r.id, c, e.target.value).catch(() => {}) }))), errors("ROW_ORDR")),
    field("Page section", h("input", { value: f.PAGE_SUB_AREA_NM ?? "", onchange: (e) => save("PAGE_SUB_AREA_NM")(e.target.value) }), []),
    h("div", { class: "group-title" }, "Content"));
  for (const spec of schema.components[base] || []) {
    const value = f[spec.name];
    let input;
    if (spec.kind === "cond") input = rulesForm(value, save(spec.name), redraw(spec.name));
    else if (spec.kind === "cells") input = cellsForm(schema.cell_fields, value, save(spec.name), redraw(spec.name));
    else if (spec.kind === "secondary") input = secondaryForm(value, save(spec.name), redraw(spec.name));
    else input = control(spec, value, save(spec.name));
    body.append(field(spec.label, input, errors(spec.name)));
  }
  const settings = h("details", { class: "section" }, h("summary", {}, "Page, frame and header settings"));
  const inner = h("div", { class: "body" }, h("p", { class: "hint" }, "Only the first row that sets one of these needs it."));
  for (const column of schema.settings) {
    const fields = schema.objects[column];
    const widget = fields ? objectForm(fields, f[column], save(column), errors(column)) : control({ kind: "list" }, f[column], save(column));
    inner.append(h("details", { open: !!f[column] }, h("summary", {}, column.replace(/_CNFG$/, "").replace(/_/g, " ").toLowerCase()), widget));
  }
  settings.append(inner);
  body.append(settings);
}
