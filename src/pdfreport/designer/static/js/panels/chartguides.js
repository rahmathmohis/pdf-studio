// Guides for the report-style charts (IMG_TYP area_graph, bar_graph): which query goes where, what each must return, which colour is which.
// Pure data and functions, no DOM. The guide window (chartdesigner.js) draws them; every value is stored in the legacy columns the renderer reads.

/** Split / join the comma lists some columns hold (COLORS "a,b,c", AREA_LN_PARAMS "colour,width,marker,size"). */
export const splitList = (text) => String(text ?? "").split(",").map((s) => s.trim());
export const joinList = (items) => items.map((s) => String(s ?? "").trim()).join(",");

/** QRY_TXT_SCNDRY holds named queries: {mode:"named", queries:[{name, sql}]}; a python-dict text from an older row is read too. */
export function readNamed(value) {
  if (value && typeof value === "object" && Array.isArray(value.queries)) return Object.fromEntries(value.queries.map((q) => [q.name, q.sql || ""]));
  if (typeof value === "string" && value.trim().startsWith("{")) {
    try { const o = JSON.parse(value.replace(/'/g, '"')); if (o && typeof o === "object") return Object.fromEntries(Object.entries(o).map(([k, v]) => [k, String(v)])); } catch { /* not readable: start empty */ }
  }
  return {};
}
export const writeNamed = (map, order) => ({ mode: "named", queries: order.filter((n) => (map[n] || "").trim()).map((name) => ({ name, sql: map[name] })) });

const AREA_SQL = "SELECT x_values, y_values FROM (\n  SELECT 'Period 1' AS x_values, 410 AS y_values UNION ALL SELECT 'Period 2', 520 UNION ALL SELECT 'Period 3', 465\n) t";
const LBL = (edge, size = 11, pad = 0.45) => `${size},normal,square,${pad},white,${edge},1.3`;

export const GUIDES = {
  area_graph: {
    name: "Cost trend with zones", sketch: "area",
    summary: "A line over three coloured zones (for example commendable, acceptable, not acceptable) with a legend box on the right.",
    layout: { IMG_WDTH_PX: 521, IMG_HGHT_PX: 155, H_ALGN: "LEFT" },
    pads: { COLORS: ["#ADEBAD", "#F0F0F0", "#FFDAC2"], AREA_LN_PARAMS: ["#0066CC", "2.25", "D", "7.7"], YLABLE_PARAM_B: ["-0.0112", "0.55", "left", "center", "13", "90", "black", "bold"] },
    chart: {
      IMG_WIDTH: 12.23, IMG_HEIGHT: 3.45, IMG_BG_CLR: "white", TICK_LABL_SIZE: "12", SUBPLOT_LEFT: 0.08, SUBPLOT_RIGHT: 1, SUBPLOT_TOP: 0.95, SUBPLOT_BOTTOM: 0.2,
      TOP_LN: 0, RIGHT_LN: 0, LEFT_LN: 1, BOTTOM_LN: 1, TOP_LN_WIDTH: 1, RIGHT_LN_WIDTH: 1, LEFT_LN_WIDTH: 1, BOTTOM_LN_WIDTH: 1,
      THRSHLD_LN_STYL: "-", THRSHLD_LN_WID: 3.15, THRSHLD_LN_CLR: "#FF9999", FILL_AREA_IND: 1,
      YLABLE_PARAM_B: "-0.0112,0.55,left,center,13,90,black,bold",
      THRSHLD_VAL_LBL_PARAMS: JSON.stringify([LBL("#33CC33"), LBL("#D3D3D3"), LBL("#FF988B"), LBL("#6495ED", 12, 0.3)]),
    },
    queries: [
      { id: "data", label: "Your numbers over time", where: { column: "QRY_TXT" }, required: true, columns: ["label under each point", "value (a number)"],
        help: "One row per point on the line. First column is the text under the point (put CHAR(10) in it for a second line), second column is the value.", example: AREA_SQL },
      { id: "cost_zones", label: "Zone limits", where: { column: "QRY_TXT_SCNDRY", key: "cost_zones" }, required: true, columns: ["top of the first zone", "top of the second zone"], rows: 1,
        help: "One row, two numbers. The first zone runs from 0 to the first number, the second up to the second number; the third zone goes up to the chart top.", example: "SELECT 400 AS first_zone_top, 600 AS second_zone_top" },
      { id: "max_y_limit", label: "Chart top (optional)", where: { column: "QRY_TXT_SCNDRY", key: "max_y_limit" }, required: false, columns: ["highest value shown"], rows: 1,
        help: "One row, one number. Leave empty and the top is four times the second zone limit (or 15% above the highest point, whichever is larger).", example: "SELECT 900" },
    ],
    colors: [
      { id: "zone1", label: "Zone 1 (lowest)", column: "COLORS", index: 0, fallback: "#ADEBAD" }, { id: "zone2", label: "Zone 2", column: "COLORS", index: 1, fallback: "#F0F0F0" },
      { id: "zone3", label: "Zone 3 (highest)", column: "COLORS", index: 2, fallback: "#FFDAC2" },
      { id: "line", label: "Your line", column: "AREA_LN_PARAMS", index: 0, fallback: "#0066CC" },
      { id: "limits", label: "Zone limit lines", column: "THRSHLD_LN_CLR", fallback: "#FF9999" },
    ],
    fields: [
      { id: "zones", label: "Zone names", column: "ZONE_LABELS", kind: "list3", fallback: "Commendable cost zone,Acceptable cost zone,Not acceptable cost zone", help: "Shown in the legend, lowest zone first." },
      { id: "title", label: "Chart title", column: "TITLE", kind: "text", fallback: "" },
      { id: "box", label: "Legend box heading", column: "TEXT_BOX_TITLE", kind: "text", fallback: "", help: "Type \\n for a line break." },
      { id: "ycap", label: "Caption beside the axis", column: "YLABEL_B", kind: "text", fallback: "" },
      { id: "width", label: "Line width", column: "AREA_LN_PARAMS", index: 1, kind: "stepper", min: 0.5, max: 8, step: 0.25, fallback: "2.25" },
      { id: "marker", label: "Point shape", column: "AREA_LN_PARAMS", index: 2, kind: "chips", fallback: "D", choices: [["D", "Diamond"], ["o", "Circle"], ["s", "Square"], ["^", "Triangle"], ["", "None"]] },
      { id: "msize", label: "Point size", column: "AREA_LN_PARAMS", index: 3, kind: "stepper", min: 3, max: 14, step: 0.5, fallback: "7.7" },
    ],
    looks: [
      { title: "Size and margins", items: [
        { id: "w", label: "Chart width", column: "IMG_WIDTH", kind: "stepper", min: 6, max: 20, step: 0.1, unit: " in", fallback: "12.23" },
        { id: "h", label: "Chart height", column: "IMG_HEIGHT", kind: "stepper", min: 2, max: 8, step: 0.05, unit: " in", fallback: "3.45" },
        { id: "bg", label: "Background", column: "IMG_BG_CLR", kind: "color", fallback: "white" },
        { id: "tick", label: "Axis number size", column: "TICK_LABL_SIZE", kind: "stepper", min: 8, max: 20, step: 1, fallback: "12" },
        { id: "mleft", label: "Space on the left", column: "SUBPLOT_LEFT", kind: "stepper", min: 0.02, max: 0.3, step: 0.01, fallback: "0.08" },
        { id: "mbottom", label: "Space below", column: "SUBPLOT_BOTTOM", kind: "stepper", min: 0.05, max: 0.4, step: 0.01, fallback: "0.2" },
        { id: "mtop", label: "Top of the plot", column: "SUBPLOT_TOP", kind: "stepper", min: 0.6, max: 1, step: 0.01, fallback: "0.95" },
        { id: "mright", label: "Right edge of the legend", column: "SUBPLOT_RIGHT", kind: "stepper", min: 0.8, max: 1, step: 0.01, fallback: "1" } ] },
      { title: "Frame lines", items: [
        { id: "ltop", label: "Top line", column: "TOP_LN", kind: "toggle", fallback: "0" }, { id: "lright", label: "Right line", column: "RIGHT_LN", kind: "toggle", fallback: "0" },
        { id: "lleft", label: "Left line", column: "LEFT_LN", kind: "toggle", fallback: "1" }, { id: "lbottom", label: "Bottom line", column: "BOTTOM_LN", kind: "toggle", fallback: "1" },
        { id: "wleft", label: "Left line width", column: "LEFT_LN_WIDTH", kind: "stepper", min: 0, max: 5, step: 0.5, fallback: "1" }, { id: "wbottom", label: "Bottom line width", column: "BOTTOM_LN_WIDTH", kind: "stepper", min: 0, max: 5, step: 0.5, fallback: "1" } ] },
      { title: "Zone limit lines", items: [
        { id: "lstyle", label: "Line style", column: "THRSHLD_LN_STYL", kind: "chips", choices: [["-", "Solid"], ["--", "Dashed"], [":", "Dotted"], ["-.", "Dash-dot"]], fallback: "-" },
        { id: "lwidth", label: "Line width", column: "THRSHLD_LN_WID", kind: "stepper", min: 0.5, max: 8, step: 0.25, fallback: "3.15" } ] },
      ...[["Zero line", 0], ["Lower limit label", 1], ["Upper limit label", 2], ["Your values", 3]].map(([title, i]) => ({ title: `Value box: ${title}`, items: [
        { id: `vb${i}size`, label: "Text size", column: "THRSHLD_VAL_LBL_PARAMS", json: i, part: 0, kind: "stepper", min: 7, max: 18, step: 1, fallback: "11" },
        { id: `vb${i}weight`, label: "Text weight", column: "THRSHLD_VAL_LBL_PARAMS", json: i, part: 1, kind: "chips", choices: [["normal", "Normal"], ["bold", "Bold"]], fallback: "normal" },
        { id: `vb${i}shape`, label: "Box corners", column: "THRSHLD_VAL_LBL_PARAMS", json: i, part: 2, kind: "chips", choices: [["square", "Square"], ["round", "Round"]], fallback: "square" },
        { id: `vb${i}edge`, label: "Box border", column: "THRSHLD_VAL_LBL_PARAMS", json: i, part: 5, kind: "color", fallback: "#6495ED" } ] })),
      { title: "Caption beside the axis", items: [
        { id: "csize", label: "Caption size", column: "YLABLE_PARAM_B", index: 4, kind: "stepper", min: 8, max: 24, step: 1, fallback: "13" },
        { id: "cweight", label: "Caption weight", column: "YLABLE_PARAM_B", index: 7, kind: "chips", choices: [["normal", "Normal"], ["bold", "Bold"]], fallback: "bold" },
        { id: "crot", label: "Caption direction", column: "YLABLE_PARAM_B", index: 5, kind: "chips", choices: [["90", "Upwards"], ["0", "Flat"]], fallback: "90" } ] },
    ],
  },
  bar_graph: {
    name: "Bars with optional marked bar", sketch: "bars",
    summary: "Vertical bars. Optional queries colour bars by band, mark one bar, or label the x axis with price ranges.",
    layout: { IMG_WDTH_PX: 260, IMG_HGHT_PX: 110, H_ALGN: "CENTER" },
    pads: {},
    chart: {
      IMG_WIDTH: 12.7, IMG_HEIGHT: 6, IMG_BG_CLR: "white", COLOR_IND: 1, BAR_WIDTH: 0.8, BAR_SPACING: 0.1, BAR_EDGECOLOR: "black", BAR_LINEWIDTH: 0, BAR_CLR_IND: 0, BAR_CLR: "blue",
      SHOW_XLABLE: 1, XLABLE_VISIBLE: 1, XLABLE_PARAM_L: "0.50,0.02,center,center,30,#000000,normal", XLABLE_PARAM_R: "0.95,-0.1,center,top,23,#000000,normal", SPLIT_IND: 0,
      YLABLE_PARAM_B: "0.03,0.50,center,center,35,vertical,#000000,normal", YLABLE_PARAM_T: "-0.1,1,center,top,23,vertical,#000000,normal",
      TOP_LN: 0, RIGHT_LN: 0, LEFT_LN: 1, BOTTOM_LN: 1, TOP_LN_WIDTH: 0, RIGHT_LN_WIDTH: 0, LEFT_LN_WIDTH: 4, BOTTOM_LN_WIDTH: 4,
      GRD_LN_IND: 1, GRD_LN_STYL: "-", GRD_LN_WIDTH: 2, GRD_LN_CLR: "lightgray", GRD_LN_TRNSPRCY: 1, THRSHLD_LN_IND: 0, THRSHLD_LN_VAL: 0, THRSHLD_LN_CLR: "black", THRSHLD_LN_STYL: "--", THRSHLD_LN_WID: 2,
      THRSHLD_XMIN: 0.02, THRSHLD_XMAX: 0.98, THRSHLD_SYMBL_IND: 0, THRSHLD_VAL_IND: 0, SPCFD_BAR_POS: 2, THRSHLD_SYMBL_CLR: "blue", THRSHLD_SYMBL_SIZE: 200, THRSHLD_PARAMS: "0,20,center,bottom,black,21,bold",
      TIC_LEN: "[15,7]", TICK_LABL_SIZE: "[27,29]", PADING_Y: 10, PADING_X: 3, XLIM_EXT: 0, Y_AXIS_GAP: 0, SUBPLOT_LEFT: 0.13, SUBPLOT_RIGHT: 0.95, SUBPLOT_TOP: 0.8, SUBPLOT_BOTTOM: 0.15,
      BAR_NUM_IND: 1, BAR_NUM_PARAM: "20,black,bold,center,bottom", FILL_AREA_IND: 0, DISCM_IND: 0, IMG_DESC_IND: 0,
      CHRT_CNTRLS: JSON.stringify({ prfx: "", sufx: "", conversion: 1, y_tick_mode: "nice", y_top_ratio: 0.92, y_axis_font: "calibri" }),
    },
    queries: [
      { id: "data", label: "Your bars", where: { column: "QRY_TXT" }, required: true, columns: ["label under the bar", "bar height (a number)"],
        help: "One row per bar. First column is the label, second column is the height.", example: "SELECT 'A' AS label, 12 AS height UNION ALL SELECT 'B', 30 UNION ALL SELECT 'C', 22" },
      { id: "color_thresholds", label: "Colour bands (optional)", where: { column: "QRY_TXT_SCNDRY", key: "color_thresholds" }, required: false, columns: ["band limit", "band limit…"], rows: 1,
        help: "One row of numbers. Use together with colour mode “by band”.", example: "SELECT 10, 20" },
      { id: "spcfd_bar_pos", label: "Marked bar (optional)", where: { column: "QRY_TXT_SCNDRY", key: "spcfd_bar_pos" }, required: false, columns: ["bar number, counting from 0"], rows: 1,
        help: "One row, one number: which bar gets the marker symbol. No row means no marker.", example: "SELECT 2" },
      { id: "x_axis_query", label: "Axis range labels (optional)", where: { column: "QRY_TXT_SCNDRY", key: "x_axis_query" }, required: false, columns: ["lowest", "highest"], rows: 1,
        help: "One row, two numbers. The axis shows 7 price ranges between them (needs exactly 7 bars).", example: "SELECT 0, 7000" },
    ],
    colors: [{ id: "bars", label: "Bar colour", column: "COLORS", index: 0, fallback: "#418cf0" }],
    fields: [
      { id: "ycap", label: "Caption beside the axis", column: "YLABEL_B", kind: "text", fallback: "" },
      { id: "nums", label: "Show the number on each bar", column: "BAR_NUM_IND", kind: "bool", fallback: "1" },
    ],
  },
};
export const guideFor = (type) => GUIDES[String(type || "").toLowerCase()] || null;

/** Every slot a guide edits: the colours, the words and shape, and the detailed look groups. */
export const allSlots = (guide) => [...guide.colors, ...guide.fields, ...(guide.looks || []).flatMap((g) => g.items)];

const jsonList = (text) => { try { const v = JSON.parse(String(text || "[]")); return Array.isArray(v) ? v.map(String) : []; } catch { return []; } };

/** Value of one colour / field slot from the chart-settings columns. */
export function readSlot(slot, chart) {
  if (slot.json != null) {            // a column holding a list of comma texts: slot.json picks the entry, slot.part the field in it
    const entry = jsonList(chart[slot.column])[slot.json] ?? "";
    const got = entry.split(",")[slot.part];
    return got == null || got === "" ? slot.fallback ?? "" : got;
  }
  const raw = chart[slot.column];
  const base = raw == null || raw === "" ? "" : String(raw);
  if (slot.index == null) return base || slot.fallback || "";
  const part = splitList(base)[slot.index];
  return part == null || part === "" ? (slot.index > 0 && slot.id === "marker" ? "" : slot.fallback ?? "") : part;
}
/** The column text after setting this slot to `value`; list columns keep their other entries. */
export function writeSlot(slot, value, chart, pads = {}) {
  if (slot.json != null) {
    const list = jsonList(chart[slot.column]);
    while (list.length <= slot.json) list.push(list[list.length - 1] ?? "");
    const parts = (list[slot.json] || "").split(",");
    while (parts.length <= slot.part) parts.push("");
    parts[slot.part] = String(value);
    list[slot.json] = parts.join(",");
    return JSON.stringify(list);
  }
  if (slot.index == null) return value;
  const old = splitList(chart[slot.column] ?? "");
  const length = Math.max(old.length, slot.index + 1, (pads[slot.column] || []).length);
  const items = [...old, ...Array(length - old.length).fill("")];
  const filled = items.map((v, i) => (v === "" && i !== slot.index ? (pads[slot.column]?.[i] ?? "") : v));
  filled[slot.index] = value;
  return joinList(filled);
}

/** The editable state of a guide from the page row's fields and its chart-settings row. */
export function readModel(guide, layout, chart) {
  const named = readNamed(layout.QRY_TXT_SCNDRY);
  const queries = Object.fromEntries(guide.queries.map((q) => [q.id, q.where.key ? named[q.where.key] || "" : String(layout[q.where.column] ?? "")]));
  const slots = Object.fromEntries(allSlots(guide).map((s) => [s.id, readSlot(s, chart)]));
  return { queries, slots, size: [Number(layout.IMG_WDTH_PX) || guide.layout.IMG_WDTH_PX, Number(layout.IMG_HGHT_PX) || guide.layout.IMG_HGHT_PX] };
}

/**
 * The column values to write, as {layout:{COL:v}, chart:{COL:v}}: only what differs from `before` (a readModel of the saved state).
 * List columns are rebuilt from their slots so editing one colour keeps the rest.
 */
export function changes(guide, model, before, layout, chart) {
  const out = { layout: {}, chart: {} };
  const named = readNamed(layout.QRY_TXT_SCNDRY), keys = guide.queries.filter((q) => q.where.key).map((q) => q.where.key);
  let secondaryChanged = false;
  for (const q of guide.queries) {
    if (model.queries[q.id] === before.queries[q.id]) continue;
    if (q.where.key) { named[q.where.key] = model.queries[q.id]; secondaryChanged = true; } else out.layout[q.where.column] = model.queries[q.id];
  }
  if (secondaryChanged) out.layout.QRY_TXT_SCNDRY = writeNamed(named, [...keys, ...Object.keys(named).filter((k) => !keys.includes(k))]);
  const working = { ...chart };
  for (const s of allSlots(guide)) {
    if (model.slots[s.id] === before.slots[s.id]) continue;
    const next = writeSlot(s, model.slots[s.id], working, guide.pads);
    working[s.column] = next; out.chart[s.column] = next;
  }
  if (model.size[0] !== before.size[0]) out.layout.IMG_WDTH_PX = model.size[0];
  if (model.size[1] !== before.size[1]) out.layout.IMG_HGHT_PX = model.size[1];
  return out;
}

/** Plain-language problems with the query boxes before saving; [] when the chart can be drawn. */
export function problems(guide, model) {
  const out = [];
  for (const q of guide.queries) {
    const sql = (model.queries[q.id] || "").trim();
    if (!sql) { if (q.required) out.push(`Fill in “${q.label}”: ${q.help.split(".")[0]}.`); continue; }
    if (!/^\s*(with|select|\()/i.test(sql)) out.push(`“${q.label}” must start with SELECT or WITH.`);
  }
  return out;
}

/** Compare the columns a test run returned with what the box expects: a sentence for the user, or "" when it fits. */
export function checkColumns(q, columns, rows) {
  const need = q.columns.length, optionalTail = q.id === "color_thresholds";
  if (!optionalTail && columns.length < need) return `Returns ${columns.length} column${columns.length === 1 ? "" : "s"}, but this box needs ${need}: ${q.columns.join(", ")}.`;
  if (q.rows === 1 && rows.length > 1) return `Returns ${rows.length} rows, but only the first row is used.`;
  if (q.rows === 1 && !rows.length) return "Returns no rows, so this setting is skipped.";
  if (!q.rows && !rows.length) return "Returns no rows, so the chart is left out of the page.";
  return "";
}
