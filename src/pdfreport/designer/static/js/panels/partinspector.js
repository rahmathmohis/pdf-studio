// The inspector card for ONE clicked piece of a row: a table cell (colour, font, alignment, width of its column ...)
// or a chart element (bar, title, axis label ... with exactly the chart settings that draw it).
import { h, clear } from "../ui/dom.js";
import { post } from "../core/api.js";
import { toast } from "../ui/toast.js";
import { control, field } from "./forms/controls.js";
import { findPart, isChartPart, kindName, CHART_COLUMNS, CHART_COMMON, chartKeysFor, SIMPLE_KIND, SCOPES, rangeOf, upsertRule, ruleValue,
  setColumnWidth, columnWidth, columnCount, cellChartParams } from "../canvas/parts.js";

const SWATCHES = ["#ffffff", "#f2f2f2", "#d9e2f3", "#4472c4", "#1f3864", "#e2efda", "#70ad47", "#fff2cc", "#ffc000", "#fce4d6", "#c00000", "#000000"];
let scope = "cell";       // which cells a cell style applies to; kept while the user clicks from cell to cell

export function partCard(state, commands, r) {
  const sel = state.part;
  if (!sel || sel.row !== r.id) return null;
  const part = findPart(state.preview.rects, r.id, sel.key);
  if (!part) return h("div", { class: "part-card" }, h("p", { class: "hint" }, "That piece is no longer on the page. Refresh the preview or click another."),
    h("button", { class: "btn small", onclick: () => commands.select([r.id]) }, "Back to the whole row"));
  return isChartPart(part) ? chartCard(state, commands, r, part) : cellCard(state, commands, r, part);
}

const back = (commands, r) => h("button", { class: "btn small ghost", type: "button", onclick: () => commands.select([r.id]) }, "Whole row");

function swatchRow(current, onPick) {
  return h("div", { class: "swatches" }, ...SWATCHES.map((c) => h("button", { type: "button", title: c, "aria-label": c, "aria-pressed": String(current === c), style: { background: c }, onclick: () => onPick(c) })),
    h("button", { type: "button", class: "btn small", onclick: () => onPick("") }, "Clear"));
}

function cellCard(state, commands, r, part) {
  const f = r.fields, rules = Array.isArray(f.TBL_STYL) ? f.TBL_STYL : [];
  const cols = columnCount(state.preview.rects.filter((x) => x.row === r.id).flatMap((x) => x.parts || []));
  const range = rangeOf(scope, part);
  const style = (cmd) => (value) => commands.setField(r.id, "TBL_STYL", upsertRule(rules, cmd, range, value)).catch(() => {});
  const colorField = (label, cmd) => {
    const now = ruleValue(rules, cmd, range);
    return field(label, h("div", {}, control({ kind: "color" }, now, style(cmd)), swatchRow(now, style(cmd))));
  };
  const scopeBar = h("div", { class: "scope", role: "group", "aria-label": "Apply style to" }, ...SCOPES.map(([k, t]) =>
    h("button", { type: "button", class: "btn small" + (scope === k ? " on" : ""), "aria-pressed": String(scope === k), onclick: () => { scope = k; commands.selectPart(r.id, state.part.key); } }, t)));
  const header = part.row === 0 && Array.isArray(f.HDR_LST) && f.HDR_LST.length ? f.HDR_LST : null;
  const hdrAt = header ? part.col - (cols - header.length) : -1;
  return h("div", { class: "part-card" },
    h("h4", {}, part.row === 0 && header ? "Table header cell" : "Table cell"),
    h("div", { class: "hint" }, `Row ${part.row + 1}, column ${part.col + 1}${part.label ? " · " + part.label : ""}`),
    h("div", { class: "hint" }, "Style applies to:"), scopeBar,
    colorField("Background", "BACKGROUND"), colorField("Text colour", "TEXTCOLOR"),
    field("Font size", control({ kind: "number" }, ruleValue(rules, "FONTSIZE", range), style("FONTSIZE"))),
    field("Font", control({ kind: "text" }, ruleValue(rules, "FONTNAME", range), style("FONTNAME"))),
    field("Align", control({ kind: "choice", choices: ["LEFT", "CENTER", "RIGHT"] }, ruleValue(rules, "ALIGN", range), style("ALIGN"))),
    field("Vertical align", control({ kind: "choice", choices: ["TOP", "MIDDLE", "BOTTOM"] }, ruleValue(rules, "VALIGN", range), style("VALIGN"))),
    field("Line below", control({ kind: "text" }, ruleValue(rules, "LINEBELOW", range), style("LINEBELOW"))),
    field(`Width of column ${part.col + 1} (pt)`, control({ kind: "number" }, columnWidth(f.CLM_WDTH, part.col), (v) => commands.setField(r.id, "CLM_WDTH", setColumnWidth(f.CLM_WDTH, part.col, v, cols)).catch(() => {}))),
    field("Row height (pt, all rows)", control({ kind: "number" }, f.ELMNT_HGHT, (v) => commands.setField(r.id, "ELMNT_HGHT", v).catch(() => {}))),
    header && hdrAt >= 0 ? field("Header label", control({ kind: "text" }, header[hdrAt], (v) => { const next = header.slice(); next[hdrAt] = v; commands.setField(r.id, "HDR_LST", next).catch(() => {}); })) : null,
    h("div", { class: "hint" }, part.label ? "The words come from the row's query; change the query to change them." : "This cell is empty."),
    h("div", { class: "crumbs" }, back(commands, r)));
}

function chartCard(state, commands, r, part) {
  const f = r.fields, kind = part.kind, box = h("div", {});
  const col = part.cell ? part.cell.col : null;
  const key = col !== null ? (() => { const p = cellChartParams(f.IMG_CLMNS_PARAMS, col); return p ? [p.page_nmbr, p.frame_no, p.row_ordr] : null; })()
    : [f.PAGE_NMBR, f.FRM_NUM, f.ROW_ORDR];
  const mate = key && state.view.rows.find((x) => x.table === "chart" && String(x.page) === String(key[0]) && String(x.frame) === String(key[1]) && String(x.order) === String(key[2]));
  const card = h("div", { class: "part-card chart" }, h("h4", {}, kindName(kind)),
    h("div", { class: "hint" }, `${part.label ? part.label + " · " : ""}drawn by the ${f.IMG_TYP || "table cell"} chart`), box,
    h("div", { class: "crumbs" }, back(commands, r), mate ? h("button", { class: "btn small", type: "button", onclick: () => commands.select([mate.id]) }, "All chart settings") : null));
  if (!mate) {
    box.append(h("p", { class: "hint" }, "This chart has no settings row yet."),
      key ? h("button", { class: "btn small primary", type: "button", onclick: () => commands.addRow("chart", { PAGE_NMBR: key[0], FRM_NUM: key[1], ROW_ORDR: key[2] }).catch(() => {}) }, "Create chart settings") : null);
    return card;
  }
  post("/api/row", { id: mate.id }).then((c) => {
    const cf = c.fields, save = (column) => (value) => commands.setField(mate.id, column, value).catch(() => {});
    const json = (() => { try { return JSON.parse(cf.CHRT_CNTRLS || "{}"); } catch { return {}; } })();
    clear(box);
    const simple = String(f.IMG_TYP || "").startsWith("simple_");
    if (simple) {
      for (const k of chartKeysFor(kind, String(f.IMG_TYP || ""))) {
        const set = (v) => { const next = { ...json, [k]: v }; return save("CHRT_CNTRLS")(JSON.stringify(next)); };
        const type = SIMPLE_KIND[k];
        box.append(field(k.replace(/_/g, " "), type === "bool" ? control({ kind: "bool" }, json[k] !== false && json[k] !== undefined ? !!json[k] : k === "grid" || k === "legend" || k === "show_values", set)
          : type === "colors" || type === "list" ? control({ kind: "list" }, json[k] || [], (v) => set(v))
          : control({ kind: type === "number" ? "number" : type === "color" ? "color" : "text" }, json[k] ?? "", (v) => set(v))));
      }
      return;
    }
    const mine = (CHART_COLUMNS[kind] || []).filter((n) => n in cf);
    if (!mine.length) box.append(h("p", { class: "hint" }, "No single setting draws this element; see the picture settings below."));
    for (const n of mine) box.append(field(n, control({ kind: String(cf[n] ?? "").length > 60 ? "sql" : "text" }, cf[n], save(n))));
    const more = h("details", {}, h("summary", {}, "Picture size and query"));
    for (const n of CHART_COMMON.filter((x) => x in cf)) more.append(field(n, control({ kind: String(cf[n] ?? "").length > 60 ? "sql" : "text" }, cf[n], save(n))));
    box.append(more);
  }).catch((e) => toast(e.message, "error"));
  return card;
}
