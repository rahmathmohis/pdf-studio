// Properties of the selected row. Phase 2 keeps every field the old page had, grouped; Phase 3 refines the grouping.
import { h, clear } from "../ui/dom.js";
import { baseType } from "../canvas/interact.js";
import { control, field, objectForm, jsonEditor } from "./forms/controls.js";
import { stepper } from "../ui/pick.js";
import { rulesForm } from "./forms/rules.js";
import { cellsForm, secondaryForm } from "./forms/cells.js";
import { tableStyleForm } from "./forms/tablestyle.js";
import { post } from "../core/api.js";
import { toast } from "../ui/toast.js";
import { icon } from "../ui/icons.js";
import { kindOf } from "./palette.js";
import { chartBuilder, chartFor } from "./chartbuilder.js";
import { chartDesigner, guideTarget } from "./chartdesigner.js";
import { guideFor } from "./chartguides.js";
import { queryBuilder } from "./querybuilder.js";
import { tableDesigner } from "./tabledesigner.js";
import { partCard } from "./partinspector.js";

const openState = new Map();      // which sections the user opened or closed, kept across redraws

export function renderInspector(el, state, commands) {
  const top = el.scrollTop;
  requestAnimationFrame(() => { el.scrollTop = top; });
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
  const body = h("div", {});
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
  const [kname, kico, kgroup] = kindOf(base);
  body.append(h("div", { class: "kind-head g-" + kgroup }, h("span", { class: "pal-ico" }, icon(kico, 22)),
    h("div", {}, h("b", {}, kname), h("span", { class: "hint" }, `Page ${f.PAGE_NMBR} · frame ${f.FRM_NUM} · row ${f.ROW_ORDR}${optional ? " · optional" : ""}`))));
  const piece = partCard(state, commands, r);
  if (piece) body.append(piece);
  const section = (title, open, ...kids) => {
    const d = h("details", { class: "section", open: openState.get(title) ?? open, ontoggle: () => openState.set(title, d.open) }, h("summary", {}, title), h("div", { class: "body" }, ...kids));
    body.append(d); return d.lastChild;
  };
  if (base === "image" && guideFor(f.IMG_TYP)) body.append(h("div", { class: "kind-actions" }, h("button", { class: "btn primary", type: "button", onclick: async () => { try { chartDesigner(state, commands, await guideTarget(state, r)); } catch (e) { toast(e.message, "error"); } } }, icon("edit", 16), "Design this chart"),
    h("span", { class: "hint" }, "Queries, colours and words in one window, with a test for each query.")));
  if (base === "image" && String(f.IMG_TYP || "").startsWith("simple_")) body.append(h("div", { class: "kind-actions" }, h("button", { class: "btn primary", onclick: async () => { const ex = await chartFor(state, r); if (ex) chartBuilder(state, commands, ex); else toast("This chart has no settings row.", "error"); } }, icon("edit", 16), "Edit chart")));
  if (base === "image" && !String(f.IMG_TYP || "").startsWith("simple_") && !state.view.rows.some((x) => x.table === "chart" && String(x.page) === String(f.PAGE_NMBR) && String(x.frame) === String(f.FRM_NUM) && String(x.order) === String(f.ROW_ORDR)))
    body.append(h("div", { class: "kind-actions" }, h("button", { class: "btn primary", type: "button", onclick: () => commands.addRow("chart", { PAGE_NMBR: f.PAGE_NMBR, FRM_NUM: f.FRM_NUM, ROW_ORDR: f.ROW_ORDR }).catch(() => {}) }, icon("plus", 16), "Create chart settings"),
      h("span", { class: "hint" }, "This chart type reads its look from a settings row.")));
  section("Placement and type", false,
    field("Component", h("select", { onchange: (e) => save("CMPNT_TYPE")(e.target.value + (optional ? "_optnl" : "")) },
      ...Object.keys(schema.components).map((c) => h("option", { value: c, selected: c === base }, c))), errors("CMPNT_TYPE")),
    field("Optional", h("label", { style: { display: "flex", gap: "6px", alignItems: "center" } },
      h("input", { type: "checkbox", checked: optional, onchange: (e) => save("CMPNT_TYPE")(base + (e.target.checked ? "_optnl" : "")) }),
      h("span", { class: "hint" }, "left out when its first query returns no rows")), []),
    field("Page · frame · row", h("div", { style: { display: "flex", gap: "6px" } },
      ...pos.map((c) => stepper({ value: f[c], min: 1, step: c === "ROW_ORDR" ? 0.5 : 1, label: c === "PAGE_NMBR" ? "page" : c === "FRM_NUM" ? "frame" : "row", onchange: (v) => commands.setField(r.id, c, v).catch(() => {}) }))), errors("ROW_ORDR")),
    field("Page section", h("input", { value: f.PAGE_SUB_AREA_NM ?? "", onchange: (e) => save("PAGE_SUB_AREA_NM")(e.target.value) }), []));
  const specs = schema.components[base] || [];
  const widget = (spec) => {
    const value = f[spec.name];
    if (spec.kind === "cond") return rulesForm(value, save(spec.name), redraw(spec.name));
    if (spec.kind === "cells") return cellsForm(schema.cell_fields, value, save(spec.name), redraw(spec.name));
    if (spec.kind === "secondary") return secondaryForm(value, save(spec.name), redraw(spec.name));
    if (spec.kind === "rules") return tableStyleForm(value, save(spec.name), redraw(spec.name));
    if (spec.kind === "sql" && spec.name === "QRY_TXT") return h("div", {}, control(spec, value, save(spec.name)),
      h("button", { class: "btn small qb-open", type: "button", onclick: async () => { const sql = await queryBuilder({ tin: state.tin, values: state.params || {}, filters: state.filterDefs || [], sql: String(value || "") }); if (sql) save(spec.name)(sql); } }, icon("data", 14), "Build query"));
    return control(spec, value, save(spec.name));
  };
  const rowOf = (spec) => field(spec.label, widget(spec), errors(spec.name));
  const isData = (s) => s.kind === "sql" || s.kind === "secondary";
  const isTable = (s) => ["list", "rules", "cond", "cells"].includes(s.kind) || s.name === "CLM_WDTH";
  const data = specs.filter(isData), tableSpecs = specs.filter(isTable), style = specs.filter((s) => !isData(s) && !isTable(s));
  if (base === "table") body.append(h("div", { class: "kind-actions" }, h("button", { class: "btn primary", type: "button", onclick: () => tableDesigner(state, commands, r).catch((e) => toast(e.message, "error")) }, icon("table", 16), "Design table")));
  if (data.length) section(base === "table" ? "Data and columns" : "Content", true, ...data.map(rowOf), columnPicker(r, f.QRY_TXT));
  if (style.length) section("Look and feel", true, ...style.map(rowOf));
  if (tableSpecs.length) section("Table layout and rules", base === "table", ...tableSpecs.map(rowOf));
  const inner = section("Advanced: page, frame and header", false, h("p", { class: "hint" }, "Page-wide settings. Only the first row that sets one of these needs it."));
  for (const column of schema.settings) {
    const fields = schema.objects[column];
    const pages = [...new Set(state.view.rows.filter((x) => x.table === "layout").map((x) => Number(x.page)))].sort((a, b) => a - b);
    const widgetEl = fields ? objectForm(fields.map((x) => (x.kind === "pages" ? { ...x, pages } : x)), f[column], save(column), errors(column)) : control({ kind: "list" }, f[column], save(column));
    inner.append(h("details", { open: !!f[column] }, h("summary", {}, column.replace(/_CNFG$/, "").replace(/_/g, " ").toLowerCase()), widgetEl, fields ? jsonEditor(f[column], save(column), "Edit as JSON (empty it to clear)") : null));
  }
}

// Field picker: the columns a row's query returns (a dry run, no rows are read), numbered the way table rules count them.
const picked = new Map();
function columnPicker(row, query) {
  if (!query || !String(query).trim()) return null;
  const key = row.id + "|" + query;
  const box = h("div", {});
  const draw = (cols) => {
    clear(box).append(cols
      ? h("div", { class: "chips", "aria-label": "Query columns" }, ...cols.map((c, i) => h("button", { class: "chip", title: "Copy name",
          onclick: () => navigator.clipboard?.writeText(c).then(() => toast(`Copied ${c}`)) }, h("span", { class: "i" }, i), c)))
      : h("button", { class: "btn small", onclick: async () => {
          try { const r = await post("/api/columns", { id: row.id }); picked.set(key, r.columns); draw(r.columns); }
          catch (e) { toast(e.message, "error"); }
        } }, "Show query columns"));
  };
  draw(picked.get(key));
  return box;
}
