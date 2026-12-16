// Add-component catalog: grouped, searchable tiles with an icon and a plain description. Each recipe is a ready-to-edit
// starting point that passes the same validator as any other row. [name, hint, data, group, icon]
import { h } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { orderBetween } from "../canvas/interact.js";
import { chartBuilder } from "./chartbuilder.js";
import { chartDesigner } from "./chartdesigner.js";

export const GROUPS = [["words", "Words", "paragraph"], ["data", "Data", "table"], ["charts", "Charts", "chart-bar"], ["pictures", "Pictures", "image"], ["layout", "Layout", "spacer"]];
const CHART = (type, w = 520, hgt = 220) => ({ CMPNT_TYPE: "image", IMG_TYP: type, QRY_TXT: "SELECT 'A' AS LABEL, 10 AS VALUE", IMG_WDTH_PX: w, IMG_HGHT_PX: hgt });

export const RECIPES = [
  ["Heading", "Large bold title", { CMPNT_TYPE: "text", QRY_TXT: "SELECT 'Section title' AS TXT", FNT_NM: "Helvetica-Bold", FNT_SIZE: 14 }, "words", "heading"],
  ["Text line", "One line from a query", { CMPNT_TYPE: "text", QRY_TXT: "SELECT 'New text' AS TXT", FNT_NM: "Helvetica", FNT_SIZE: 10 }, "words", "type"],
  ["Callout box", "Text in a shaded, bordered box", { CMPNT_TYPE: "box_text", QRY_TXT: "SELECT 'Key message goes here' AS TXT", FNT_NM: "Helvetica", FNT_SIZE: 10, BX_BRDR_WDTH: 0.75, BX_BRDR_CLR: "#2563eb", BX_BG_CLR: "#eaf0fe", BOX_PDDNG: 6, SPC_HGHT: 30, TXT_CLR: "#111b2c", ALGNMNT: "LEFT" }, "words", "callout"],
  ["Table", "Rows and columns from a query", { CMPNT_TYPE: "table", QRY_TXT: "SELECT 'A' AS C1, 'B' AS C2", HDR_LST: ["Column 1", "Column 2"], FNT_NM: "Helvetica", FNT_SIZE: 9 }, "data", "table"],
  ["Column chart", "Compare values side by side", { CMPNT_TYPE: "image", chart: "simple_bar" }, "charts", "chart-bar"],
  ["Bar chart", "Ranked list with long names", { CMPNT_TYPE: "image", chart: "simple_hbar" }, "charts", "chart-hbar"],
  ["Trend line", "Change over time", { CMPNT_TYPE: "image", chart: "simple_line" }, "charts", "trend"],
  ["Share (donut)", "Parts of a whole", { CMPNT_TYPE: "image", chart: "simple_pie" }, "charts", "donut"],
  ["Column set", "Grouped or stacked columns", { CMPNT_TYPE: "image", chart: "simple_column" }, "charts", "chart-column"],
  ["Area set", "Trends with filled areas", { CMPNT_TYPE: "image", chart: "simple_area" }, "charts", "chart-area"],
  ["Scatter plot", "Two measures, point by point", { CMPNT_TYPE: "image", chart: "simple_scatter" }, "charts", "chart-scatter"],
  ["Gauge", "One measure against a target", { CMPNT_TYPE: "image", chart: "simple_gauge" }, "charts", "chart-gauge"],
  ["Sparkline", "A tiny trend in a small space", { CMPNT_TYPE: "image", chart: "simple_sparkline" }, "charts", "chart-sparkline"],
  ["Cost zones chart", "Line over coloured zones with a legend", { CMPNT_TYPE: "image", guided: "area_graph" }, "charts", "chart-area"],
  ["Report bar chart", "Bars with optional marked bar and colour bands", { CMPNT_TYPE: "image", guided: "bar_graph" }, "charts", "chart-bar"],
  ["Advanced chart", "Report-specific chart with a settings row", CHART("bar_graph"), "charts", "chart-rect"],
  ["Image", "Logo or picture from the asset library", { CMPNT_TYPE: "static_image", QRY_TXT: "SELECT 'logo.png' AS FILE_NM", IMG_WDTH: 120, IMG_HGHT: 40, H_ALGN: "LEFT" }, "pictures", "image"],
  ["Spacer", "Empty vertical space", { CMPNT_TYPE: "empty_space", SPC_HGHT: 12 }, "layout", "spacer"],
];

/** Look up the catalog entry for a component type, to label rows in the outline and inspector. */
export const KIND = {
  text: ["Text", "type", "words"], box_text: ["Callout box", "callout", "words"], table: ["Table", "table", "data"],
  image: ["Chart", "chart-bar", "charts"], static_image: ["Image", "image", "pictures"], empty_space: ["Spacer", "spacer", "layout"],
};
export const kindOf = (base) => KIND[base] || [base, "file", "layout"];

/** Where a new row goes: right after the selected row in its frame (or at the end of the first frame). */
export function insertionPoint(rows, selectedId) {
  const layout = rows.filter((r) => r.table === "layout");
  const at = layout.find((r) => r.id === selectedId) || layout[layout.length - 1];
  const frame = layout.filter((r) => r.page === at.page && r.frame === at.frame).sort((a, b) => a.order - b.order);
  const next = frame[frame.findIndex((r) => r.id === at.id) + 1];
  const between = orderBetween(at.order, next ? next.order : null);   // null when the gap is too small: go to the end of the frame
  return { PAGE_NMBR: at.page, FRM_NUM: at.frame, ROW_ORDR: between ?? Math.floor(frame[frame.length - 1].order) + 1 };
}

export const matches = (recipe, q) => { const n = q.trim().toLowerCase(); return !n || n.split(/\s+/).every((w) => [recipe[0], recipe[1], recipe[3]].join(" ").toLowerCase().includes(w)); };

export function palette(state, commands, close) {
  const at = state.selection[state.selection.length - 1], rows = state.view.rows.filter((r) => r.table === "layout"), sel = rows.find((r) => r.id === at);
  const where = () => insertionPoint(state.view.rows, at);
  const grid = h("div", { class: "pal-groups" });
  const add = (data) => { if (data.guided) { close(); return chartDesigner(state, commands, null, data.guided); } if (data.chart) { close(); return chartBuilder(state, commands, null, data.chart); } close(); commands.addRow("layout", { ...data, ...where() }).catch(() => {}); };
  const search = h("input", { type: "search", class: "pal-search", placeholder: "Search components: chart, table, image…", "aria-label": "Search components", autocomplete: "off",
    oninput: draw, onkeydown: (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } if (e.key === "Enter") grid.querySelector(".pal-tile")?.click(); } });
  function draw() {
    const out = [];
    for (const [key, label, ico] of GROUPS) {
      const list = RECIPES.filter((r) => r[3] === key && matches(r, search.value));
      if (!list.length) continue;
      out.push(h("div", { class: "pal-group g-" + key }, h("div", { class: "pal-title" }, icon(ico, 14), label),
        h("div", { class: "pal-grid" }, ...list.map((r) => h("button", { class: "pal-tile g-" + key, role: "menuitem", title: r[1], onclick: () => add(r[2]) },
          h("span", { class: "pal-ico" }, icon(r[4], 20)), h("span", { class: "pal-name" }, r[0]), h("span", { class: "pal-hint" }, r[1]))))));
    }
    grid.replaceChildren(...(out.length ? out : [h("div", { class: "hint" }, "No component matches that search.")]));
  }
  draw();
  setTimeout(() => search.focus(), 0);
  return h("div", { class: "palette", role: "menu" }, search,
    h("div", { class: "hint pal-where" }, icon("plus", 12), sel ? `Added after the selected row (page ${sel.page}, frame ${sel.frame}).` : "Added at the end of the page."), grid);
}
