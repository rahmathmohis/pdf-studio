// What is clickable INSIDE a row: table cells and the elements of a chart. Pure functions, no DOM, tested with plain `node`.

/** Chart settings columns (CRCA_DX_AUDT_PDF_GRPH_MTDT_STG) that decide how each kind of chart element looks. */
export const CHART_COLUMNS = {
  bar: ["BAR_WIDTH", "BAR_SPACING", "BAR_CLR_IND", "BAR_CLR", "COLOR_IND", "COLORS", "BAR_EDGECOLOR", "BAR_LINEWIDTH", "SORT_ORDR"],
  "bar-label": ["BAR_NUM_IND", "BAR_NUM_PARAM", "HRZNTL_BAR_Y_AXIS"],
  text: ["BAR_NUM_IND", "BAR_NUM_PARAM", "TEXT_BOX_TITLE", "ZONE_LABELS", "THRSHLD_VAL_IND", "THRSHLD_VAL_LBL_PARAMS", "DISCM_TXT", "DISCM_TXT_PARAM"],
  title: ["TITLE", "TITTLE_PARAM", "TEXT_BOX_TITLE"],
  "x-label": ["XLABEL_L", "XLABEL_R", "XLABLE_PARAM_L", "XLABLE_PARAM_R", "XLABLE_PARAM_L_2", "SHOW_XLABLE", "XLABLE_VISIBLE", "SPLIT_IND"],
  "y-label": ["YLABEL_B", "YLABEL_T", "YLABLE_PARAM_B", "YLABLE_PARAM_T"],
  "x-tick": ["SHOW_XLABLE", "XLABLE_VISIBLE", "TIC_LEN", "TICK_LABL_SIZE", "PADING_X", "HRZNTL_BAR_Y_AXIS"],
  "y-tick": ["TIC_LEN", "TICK_LABL_SIZE", "PADING_Y", "Y_AXIS_GAP"],
  plot: ["IMG_BG_CLR", "SUBPLOT_LEFT", "SUBPLOT_RIGHT", "SUBPLOT_TOP", "SUBPLOT_BOTTOM", "XLIM_EXT", "Y_AXIS_GAP", "GRD_LN_IND", "GRD_LN_STYL", "GRD_LN_WIDTH", "GRD_LN_CLR", "GRD_LN_TRNSPRCY",
    "TOP_LN", "RIGHT_LN", "LEFT_LN", "BOTTOM_LN", "TOP_LN_WIDTH", "RIGHT_LN_WIDTH", "LEFT_LN_WIDTH", "BOTTOM_LN_WIDTH"],
  line: ["GRD_LN_IND", "GRD_LN_STYL", "GRD_LN_WIDTH", "GRD_LN_CLR", "THRSHLD_LN_IND", "THRSHLD_LN_VAL", "THRSHLD_LN_CLR", "THRSHLD_LN_STYL", "THRSHLD_LN_WID", "AREA_LN_PARAMS", "VRTCL_LN_PARAM"],
  marker: ["THRSHLD_SYMBL_IND", "THRSHLD_SYMBL", "THRSHLD_SYMBL_CLR", "THRSHLD_SYMBL_SIZE", "SPCFD_BAR_POS", "THRSHLD_PARAMS"],
  area: ["FILL_AREA_IND", "AREA_LN_PARAMS", "COLORS", "COLOR_IND"],
  box: ["COLORS", "COLOR_IND", "ZONE_LABELS"],
  legend: ["CHRT_CNTRLS"],
};
/** The picture itself: size, background and the query behind it, shown for every chart element. */
export const CHART_COMMON = ["IMG_WIDTH", "IMG_HEIGHT", "GRPH_QRY"];

/** Keys of CHRT_CNTRLS (the JSON the simple_* charts read) that control each kind of element. */
export const SIMPLE_KEYS = {
  bar: ["colors", "show_values", "mode", "highlight", "points", "compare_value", "compare_color", "track", "color",
    "report_style", "provider_index", "highlight_color", "band_height", "marker_size", "text_size",
    "shape", "size", "fill_color"],
  "bar-label": ["show_values", "points", "compare_value", "point_prefix", "show_signs"],
  title: ["title"], "x-label": ["x_label"], "y-label": ["y_label"],
  "x-tick": ["grid"], "y-tick": ["grid"], plot: ["grid", "show_grid"],
  line: ["colors", "fill", "series", "highlight", "zones", "mode", "area_fill"],
  marker: ["colors", "series", "highlight", "zones", "markers", "marker_size", "point_size", "thresholds", "points",
    "shape", "size", "color", "fill_color"],
  area: ["colors", "fill", "series", "highlight", "area_fill", "zones"],
  wedge: ["colors", "hole", "percent", "label_min_frac"],
  legend: ["legend", "series"], text: ["show_values", "ranges", "points", "point_prefix", "show_signs", "thresholds",
    "gauge_min", "gauge_max", "value", "provider_index", "band_height", "text_size"],
  box: ["colors", "ranges", "band_height", "marker_size", "text_size", "shape", "size", "color", "fill_color",
    "provider_index", "highlight_color", "points", "track"],
};
export const SIMPLE_KIND = {
  colors: "colors", show_values: "bool", grid: "bool", fill: "bool", legend: "bool", series: "list",
  title: "text", x_label: "text", y_label: "text",
  hole: "number", percent: "bool", label_min_frac: "number", point_size: "number",
  gauge_min: "number", gauge_max: "number", area_fill: "bool", mode: "text", highlight: "text",
  ranges: "list", markers: "list", band_height: "number", marker_size: "number", text_size: "number",
  points: "list", compare_value: "number", compare_color: "color", track: "color", color: "color",
  highlight_color: "color", provider_index: "number", thresholds: "list", shape: "text", size: "number",
  fill_color: "color", point_prefix: "text", show_points: "bool", show_signs: "bool", show_grid: "bool",
  report_style: "bool", point_font_size: "number", label_font_size: "number", value: "number", zones: "list",
};

/** Which CHRT_CNTRLS keys each chart type reads — the JS mirror of charts/registry.py CHART_PROPS. */
export const CHART_KEYS = {
  simple_bar: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "show_values"],
  simple_hbar: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "show_values"],
  simple_line: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "fill"],
  simple_pie: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "hole", "percent", "label_min_frac"],
  simple_scatter: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "point_size", "zones"],
  simple_gauge: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "gauge_min", "gauge_max", "zones"],
  simple_sparkline: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "area_fill", "zones"],
  simple_column: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "mode", "show_values", "highlight", "zones"],
  simple_area: ["title", "x_label", "y_label", "colors", "series", "legend", "grid", "prefix", "suffix", "decimals", "mode", "highlight", "zones"],
  simple_cost_band: ["ranges", "markers", "legend", "band_height", "marker_size", "text_size", "colors"],
  simple_quartile_bar: ["value", "points", "compare_value", "compare_color", "track", "color", "point_prefix", "show_points",
    "show_signs", "show_grid", "report_style", "point_font_size", "label_font_size", "prefix", "suffix", "decimals"],
  simple_distribution: ["colors", "color", "highlight_color", "provider_index", "thresholds", "title", "x_label", "y_label",
    "legend", "grid", "prefix", "suffix", "decimals"],
  simple_icon_badge: ["shape", "size", "color", "fill_color"],
};

/** The CHRT_CNTRLS keys a clicked chart element may edit: the kind's candidates intersected with the chart type's keys. */
export function chartKeysFor(kind, chartType) {
  const typeKeys = CHART_KEYS[chartType];
  const perKind = SIMPLE_KEYS[kind] || ["title"];
  return typeKeys ? perKind.filter((k) => typeKeys.includes(k)) : perKind;
}

export const KIND_NAMES = {
  cell: "Table cell", bar: "Bar", "bar-label": "Bar value", title: "Chart title", "x-label": "X axis label", "y-label": "Y axis label",
  "x-tick": "X axis tick", "y-tick": "Y axis tick", plot: "Plot area", line: "Line", marker: "Marker", area: "Filled area", legend: "Legend", text: "Chart text", box: "Zone box", wedge: "Pie slice",
};
export const kindName = (kind) => KIND_NAMES[kind] || kind;
export const isChartPart = (p) => !!p && p.kind !== "cell";

/** A stable identity for a part inside a row, so a selection survives a redraw of the same page. */
export const partKey = (p) => (p.kind === "cell" ? `cell:${p.row}:${p.col}` : `${p.kind}:${p.label}:${p.cell ? p.cell.row + "." + p.cell.col : ""}`);
export const sameParts = (a, b) => !!a && !!b && partKey(a) === partKey(b);

/** The part with this key from a fresh preview, or null when the page no longer draws it. */
export function findPart(rects, rowId, key) {
  for (const r of rects) if (r.row === rowId) { const p = (r.parts || []).find((x) => partKey(x) === key); if (p) return p; }
  return null;
}

/** Where a part sits inside its row's box, as CSS percentages. */
export function partStyle(rect, p) {
  const pc = (v, of) => `${of > 0 ? +((v / of) * 100).toFixed(3) : 0}%`;
  return { left: pc(p.x, rect.w), top: pc(p.y, rect.h), width: pc(p.w, rect.w), height: pc(p.h, rect.h) };
}

/** Smaller things on top: chart parts (and the cell they sit in) are tested before the cell. */
export function partOrder(parts) {
  return parts.map((p, i) => ({ p, i })).sort((a, b) => (a.p.kind === "cell") - (b.p.kind === "cell") || a.i - b.i).map((x) => x.p);
}

// ---- table cells ----

/** "BACKGROUND,0,0,0,0,#fff" style rules touching one range. */
export const rangeOf = (scope, p) => (scope === "column" ? [p.col, 0, p.col, -1] : scope === "row" ? [0, p.row, -1, p.row] : [p.col, p.row, p.col, p.row]).map(String);
export const SCOPES = [["cell", "This cell"], ["column", "Whole column"], ["row", "Whole row"]];

/** Replace the rule with the same command and range, or add it. An empty value removes it. */
export function upsertRule(rules, cmd, range, value) {
  const same = (r) => { const p = String(r).split(","); return p[0].trim() === cmd && p.slice(1, 5).map((x) => x.trim()).join(",") === range.join(","); };
  const rest = (rules || []).filter((r) => !same(r));
  return value === "" || value == null ? rest : [...rest, [cmd, ...range, value].join(",")];
}

/** The current value of a rule exactly on this range, or "". */
export function ruleValue(rules, cmd, range) {
  for (const r of [...(rules || [])].reverse()) {
    const p = String(r).split(",");
    if (p[0].trim() === cmd && p.slice(1, 5).map((x) => x.trim()).join(",") === range.join(",")) return p.slice(5).join(",").trim();
  }
  return "";
}

/** CLM_WDTH ("250,176,*") with column `col` set to `width`; `n` columns, missing ones become "*". */
export function setColumnWidth(text, col, width, n) {
  const cur = String(text || "").split(",").map((x) => x.trim()).filter((x, i, a) => x !== "" || a.length > 1);
  const out = Array.from({ length: Math.max(n, col + 1, cur.length) }, (_, i) => cur[i] || "*");
  out[col] = String(width);
  return out.join(",");
}
export const columnWidth = (text, col) => { const v = String(text || "").split(",")[col]; return v == null ? "" : v.trim(); };
export const columnCount = (parts) => parts.reduce((m, p) => (p.kind === "cell" ? Math.max(m, p.col + 1) : m), 0);
export const rowCount = (parts) => parts.reduce((m, p) => (p.kind === "cell" ? Math.max(m, p.row + 1) : m), 0);

/** Which key of IMG_CLMNS_PARAMS ({"2": {...}}) belongs to a chart drawn in table column `col`. */
export function cellChartParams(raw, col) {
  let obj = raw;
  if (typeof raw === "string") { try { obj = JSON.parse(raw.replace(/'/g, '"')); } catch { return null; } }
  return obj && typeof obj === "object" ? obj[String(col)] || null : null;
}
