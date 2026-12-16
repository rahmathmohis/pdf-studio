// Chart builder: pick a chart, say what the data is, choose colours, done. Writes the page row AND its chart settings.
import { h, clear } from "../ui/dom.js";
import { modal } from "../ui/dialog.js";
import { icon } from "../ui/icons.js";
import { post } from "../core/api.js";
import { insertionPoint } from "./palette.js";
import { orderBetween } from "../canvas/interact.js";

export const TYPES = [
  ["simple_bar", "Columns", "Compare values side by side", "chart-bar"], ["simple_hbar", "Bars", "Ranked lists with long names", "chart-hbar"],
  ["simple_line", "Trend", "Change over time", "trend"], ["simple_pie", "Share", "Parts of a whole", "donut"],
  ["simple_column", "Column set", "Grouped or stacked columns", "chart-column"], ["simple_area", "Area set", "Trends with filled areas", "chart-area"],
  ["simple_scatter", "Scatter", "Two measures, point by point", "chart-scatter"], ["simple_gauge", "Gauge", "One measure against a target", "chart-gauge"],
  ["simple_sparkline", "Sparkline", "A tiny trend in a small space", "chart-sparkline"],
];
export const PALETTES = [["Ocean", ["#2563eb", "#0f766e", "#f59e0b", "#7c3aed"]], ["Sunset", ["#ea580c", "#db2777", "#7c3aed", "#0891b2"]], ["Forest", ["#15803d", "#65a30d", "#0f766e", "#ca8a04"]],
  ["Slate", ["#334155", "#64748b", "#94a3b8", "#cbd5e1"]], ["Report", ["#418cf0", "#33cc33", "#ff9900", "#ff0000"]]];
export const SIZES = [["Small", 250, 170], ["Medium", 380, 210], ["Wide", 520, 220], ["Tall", 520, 300]];
export const SAMPLE = "SELECT 'Q1' AS LABEL, 12 AS VALUE UNION ALL SELECT 'Q2', 19 UNION ALL SELECT 'Q3', 15 UNION ALL SELECT 'Q4', 24";
export const SAMPLE2 = "SELECT 'Q1' AS LABEL, 12 AS VALUE, 9 AS SECOND UNION ALL SELECT 'Q2', 19, 14 UNION ALL SELECT 'Q3', 15, 11 UNION ALL SELECT 'Q4', 24, 18";
const DATA = [["Q1", 12], ["Q2", 19], ["Q3", 15], ["Q4", 24]];
const NS = "http://www.w3.org/2000/svg", s = (t, a = {}, ...k) => { const e = document.createElementNS(NS, t); for (const [x, v] of Object.entries(a)) e.setAttribute(x, v); e.append(...k); return e; };

/** What the chart will look like, drawn from sample numbers so the choice is instant. */
export function sketch(kind, colors, w, hgt, title) {
  const W = 300, H = Math.round((300 * hgt) / w), top = title ? 26 : 10, base = H - 22, max = 24, bh = (v) => ((base - top) * v) / max;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, class: "cb-sketch", role: "img", "aria-label": "Chart preview" }, s("rect", { width: W, height: H, fill: "#fff" }));
  if (title) svg.append(s("text", { x: 8, y: 16, "font-size": 10, "font-weight": 700, fill: "#1f2937" }, title));
  if (kind === "simple_pie") {
    const tot = DATA.reduce((a, d) => a + d[1], 0), r = Math.min(H - top - 8, 120) / 2, cx = 80, cy = top + r + 2, C = 2 * Math.PI * (r * .72); let off = 0;
    DATA.forEach((d, i) => { const len = (d[1] / tot) * C; svg.append(s("circle", { cx, cy, r: r * .72, fill: "none", stroke: colors[i % colors.length], "stroke-width": r * .5, "stroke-dasharray": `${len} ${C - len}`, "stroke-dashoffset": -off, transform: `rotate(-90 ${cx} ${cy})` })); off += len;
      svg.append(s("rect", { x: 180, y: top + 8 + i * 18, width: 9, height: 9, rx: 2, fill: colors[i % colors.length] }), s("text", { x: 195, y: top + 16 + i * 18, "font-size": 9, fill: "#1f2937" }, `${d[0]}  ${d[1]}`)); });
    return svg;
  }
  if (kind === "simple_gauge") {
    const cx = 132, cy = H - 30, R = Math.min((W - 80) / 2, 90);
    svg.append(s("path", { d: `M${cx - R} ${cy} A${R} ${R} 0 0 1 ${cx + R} ${cy}`, fill: "none", stroke: "#e7edf5", "stroke-width": 18 }));
    svg.append(s("path", { d: `M${cx - R} ${cy} A${R} ${R} 0 0 1 ${cx + R * .5} ${cy}`, fill: "none", stroke: colors[0], "stroke-width": 18 }),
      s("path", { d: `M${cx + R * .5} ${cy} A${R} ${R} 0 0 1 ${cx + R} ${cy}`, fill: "none", stroke: colors[1], "stroke-width": 18 }));
    const a = Math.PI * .8, tip = [cx + R * Math.cos(a), cy - R * Math.sin(a)];
    svg.append(s("line", { x1: cx, y1: cy, x2: tip[0], y2: tip[1], stroke: "#1f3864", "stroke-width": 2.5 }),
      s("circle", { cx, cy, r: 4, fill: "#1f3864" }), s("text", { x: cx, y: cy - R - 14, "font-size": 13, "font-weight": 700, "text-anchor": "middle", fill: "#1f2937" }, "62%"));
    return svg;
  }
  if (kind === "simple_sparkline") {
    const pts = DATA.map((d, i) => [30 + ((W - 64) * i) / (DATA.length - 1), base - bh(d[1])]);
    svg.append(s("polyline", { points: pts.map((p) => p.join(",")).join(" "), fill: "none", stroke: colors[0], "stroke-width": 2, "stroke-linejoin": "round" }),
      ...pts.map((p, i) => s("circle", { cx: p[0], cy: p[1], r: i === pts.length - 1 ? 3 : 1.6, fill: colors[i === pts.length - 1 ? 1 : 0] })));
    return svg;
  }
  if (kind === "simple_scatter") {
    svg.append(s("line", { x1: 30, y1: top + 6, x2: 30, y2: base, stroke: "#9ca3af" }), s("line", { x1: 30, y1: base, x2: W - 10, y2: base, stroke: "#9ca3af" }));
    DATA.forEach((d, i) => { const x = 40 + ((W - 70) * i) / 3, y = base - bh(d[1]) + 6; svg.append(s("circle", { cx: x, cy: y, r: 4.5, fill: colors[i % colors.length] })); });
    return svg;
  }
  for (let i = 0; i <= 3; i++) svg.append(s("line", { x1: 28, x2: W - 8, y1: base - ((base - top) * i) / 3, y2: base - ((base - top) * i) / 3, stroke: "#e5e7eb" }));
  const step = (W - 40) / DATA.length;
  if (kind === "simple_line") {
    const pts = DATA.map((d, i) => [34 + step * i + step / 2, base - bh(d[1])]);
    svg.append(s("polygon", { points: `${pts.map((p) => p.join(",")).join(" ")} ${pts[3][0]},${base} ${pts[0][0]},${base}`, fill: colors[0], opacity: ".12" }), s("polyline", { points: pts.map((p) => p.join(",")).join(" "), fill: "none", stroke: colors[0], "stroke-width": 2.5, "stroke-linejoin": "round" }),
      ...pts.map((p) => s("circle", { cx: p[0], cy: p[1], r: 3.5, fill: colors[0] })));
  } else if (kind === "simple_area") {
    const series = [DATA.map((d) => d[1]), DATA.map((d) => Math.round(d[1] * 0.6))];
    series.forEach((vals, si) => {
      const pts = vals.map((v, i) => [34 + step * i + step / 2, base - bh(v)]);
      svg.append(s("polygon", { points: `${pts.map((p) => p.join(",")).join(" ")} ${pts[3][0]},${base} ${pts[0][0]},${base}`, fill: colors[si], opacity: ".14" }),
        s("polyline", { points: pts.map((p) => p.join(",")).join(" "), fill: "none", stroke: colors[si], "stroke-width": 2.5, "stroke-linejoin": "round" }));
    });
  } else if (kind === "simple_column") {
    const series = [DATA.map((d) => d[1]), DATA.map((d) => Math.round(d[1] * 0.6))];
    DATA.forEach((d, i) => series.forEach((vals, si) => {
      const bw = step * .34, gap = step * .08, cx = 34 + step * i + step / 2;
      const x = cx - bw - gap / 2 + si * (bw + gap), v = vals[i], y = base - bh(v);
      svg.append(s("rect", { x, y, width: bw, height: bh(v), rx: 2, fill: colors[si] }));
    }));
  } else if (kind === "simple_hbar") {
    DATA.forEach((d, i) => { const y = top + 4 + i * ((base - top) / 4); svg.append(s("rect", { x: 40, y, width: ((W - 70) * d[1]) / max, height: 14, rx: 2, fill: colors[0] }), s("text", { x: 6, y: y + 11, "font-size": 9, fill: "#6b7280" }, d[0])); });
    return svg;
  } else DATA.forEach((d, i) => svg.append(s("rect", { x: 34 + step * i + step * .18, y: base - bh(d[1]), width: step * .64, height: bh(d[1]), rx: 2, fill: colors[0] })));
  DATA.forEach((d, i) => svg.append(s("text", { x: 34 + step * i + step / 2, y: H - 8, "text-anchor": "middle", "font-size": 9, fill: "#6b7280" }, d[0])));
  return svg;
}

/**
 * Open the builder. `existing` ({id, chartId, fields, chart}) edits a chart; otherwise a new one is added after `state`'s selected row.
 */
export function chartBuilder(state, commands, existing = null, preset = "simple_bar") {
  const old = existing ? JSON.parse(existing.chart.CHRT_CNTRLS || "{}") : {};
  const MULTI = new Set(["simple_column", "simple_area", "simple_scatter", "simple_line"]);
  const sampleFor = (t) => (MULTI.has(t) ? SAMPLE2 : SAMPLE);
  const MODES = { simple_column: [["grouped", "Side by side"], ["stacked", "Stacked"]], simple_area: [["area", "Filled areas"], ["line", "Plain lines"]] };
  const m = { type: existing ? existing.fields.IMG_TYP : preset, title: old.title || "", x: old.x_label || "", y: old.y_label || "", sql: existing ? existing.fields.QRY_TXT || "" : SAMPLE,
    colors: old.colors || PALETTES[0][1], values: old.show_values !== false, mode: old.mode || "",
    hole: old.hole != null ? old.hole : 0.42, size: existing ? [Number(existing.fields.IMG_WDTH_PX) || 520, Number(existing.fields.IMG_HGHT_PX) || 220] : [520, 220] };
  return modal((close) => {
    const stage = h("div", { class: "cb-stage" }), err = h("div", { class: "field-error", role: "alert" });
    const draw = () => { stage.replaceChildren(sketch(m.type, m.colors, m.size[0], m.size[1], m.title)); typeBox.replaceChildren(...typeTiles()); palBox.replaceChildren(...palTiles()); sizeBox.replaceChildren(...sizeTiles()); drawModes(); };
    const typeTiles = () => TYPES.map(([k, name, hint, ico]) => h("button", { type: "button", class: "cb-type" + (m.type === k ? " on" : ""), "aria-pressed": String(m.type === k), onclick: () => { m.type = k; if (!m.mode && MODES[k]) m.mode = k === "simple_area" ? "area" : "grouped"; if (m.sql === SAMPLE || m.sql === SAMPLE2) { m.sql = sampleFor(k); sql.value = m.sql; } draw(); } },
        icon(ico, 22), h("b", {}, name), h("span", {}, hint)));
    const palTiles = () => PALETTES.map(([name, cols]) => h("button", { type: "button", class: "cb-pal" + (m.colors === cols ? " on" : ""), title: name, "aria-label": name + " colours", "aria-pressed": String(m.colors === cols), onclick: () => { m.colors = cols; draw(); } },
      ...cols.map((c) => h("i", { style: { background: c } }))));
    const sizeTiles = () => SIZES.map(([name, w, hh]) => h("button", { type: "button", class: "chip cb-size" + (m.size[0] === w && m.size[1] === hh ? " on" : ""), onclick: () => { m.size = [w, hh]; draw(); } }, name));
    const typeBox = h("div", { class: "cb-types" }), palBox = h("div", { class: "cb-pals" }), sizeBox = h("div", { class: "cb-sizes" });
    const modeRow = h("div", { class: "form-row" });
    const drawModes = () => {
      const opts = MODES[m.type];
      clear(modeRow);
      if (!opts) return;
      modeRow.append(h("label", { class: "field-label" }, m.type === "simple_column" ? "How are the series shown?" : "Draw as"),
        h("div", { class: "cb-modes" }, ...opts.map(([k, t]) => h("button", { type: "button", class: "chip cb-mode" + (m.mode === k ? " on" : ""), "aria-pressed": String(m.mode === k), onclick: () => { m.mode = k; } }, t))));
    };
    const text = (label, key, ph, help) => h("div", { class: "form-row" }, h("label", { class: "field-label" }, label), h("input", { type: "text", value: m[key], placeholder: ph, autocomplete: "off", oninput: (e) => { m[key] = e.target.value; if (key === "title") stage.replaceChildren(sketch(m.type, m.colors, m.size[0], m.size[1], m.title)); } }), help ? h("div", { class: "field-help" }, help) : null);
    const sql = h("textarea", { rows: 5, spellcheck: false, class: "mono", oninput: (e) => (m.sql = e.target.value) }, m.sql);
    async function save() {
      err.textContent = "";
      if (!m.sql.trim()) return (err.textContent = "Add the query that returns your numbers.");
      const ctl = JSON.stringify({ title: m.title, x_label: m.x, y_label: m.y, colors: m.colors, show_values: m.values,
        ...(m.type === "simple_pie" ? { hole: m.hole ?? 0.42, percent: false } : {}),
        ...(m.type === "simple_column" ? { mode: m.mode || "grouped" } : {}),
        ...(m.type === "simple_area" ? { mode: m.mode || "area" } : {}),
        ...(m.type === "simple_scatter" ? { point_size: 3 } : {}),
        ...(m.type === "simple_gauge" ? { gauge_min: 0, gauge_max: 100 } : {}),
        ...(m.type === "simple_sparkline" ? { area_fill: false } : {}) });
      try {
        if (existing) {
          await commands.batch([{ op: "set_field", args: { id: existing.id, column: "IMG_TYP", value: m.type } }, { op: "set_field", args: { id: existing.id, column: "QRY_TXT", value: m.sql } },
            { op: "set_field", args: { id: existing.id, column: "IMG_WDTH_PX", value: m.size[0] } }, { op: "set_field", args: { id: existing.id, column: "IMG_HGHT_PX", value: m.size[1] } },
            { op: "set_field", args: { id: existing.chartId, column: "CHRT_CNTRLS", value: ctl } }], [existing.id]);
        } else {
          const at = insertionPoint(state.view.rows, state.selection[state.selection.length - 1]);
          // A small spacer goes above the chart so it never touches the row before it.
          const frame = state.view.rows.filter((r) => r.table === "layout" && r.page === at.PAGE_NMBR && r.frame === at.FRM_NUM);
          const prev = frame.filter((r) => r.order < at.ROW_ORDR).sort((a, b) => b.order - a.order)[0];
          const next = frame.filter((r) => r.order > at.ROW_ORDR).sort((a, b) => a.order - b.order)[0];
          const gap = prev && !prev.type.startsWith("empty_space");
          const chartAt = gap ? (orderBetween(at.ROW_ORDR, next ? next.order : null) ?? at.ROW_ORDR + 0.0001) : at.ROW_ORDR;
          const ops = [];
          if (gap) ops.push({ op: "add_row", args: { table: "layout", data: { ...at, CMPNT_TYPE: "empty_space", SPC_HGHT: 10 } } });
          ops.push({ op: "add_row", args: { table: "layout", data: { ...at, ROW_ORDR: chartAt, CMPNT_TYPE: "image", IMG_TYP: m.type, QRY_TXT: m.sql, IMG_WDTH_PX: m.size[0], IMG_HGHT_PX: m.size[1] } } },
            { op: "add_row", args: { table: "chart", data: { PAGE_NMBR: at.PAGE_NMBR, FRM_NUM: at.FRM_NUM, ROW_ORDR: chartAt, CHRT_CNTRLS: ctl } } });
          const view = await commands.batch(ops);
          const made = view && view.rows.find((x) => x.table === "layout" && x.page === at.PAGE_NMBR && x.frame === at.FRM_NUM && Math.abs(x.order - chartAt) < 1e-6);
          if (made) await commands.select([made.id]);
        }
        close(true);
      } catch (e) { err.textContent = e.message; }
    }
    draw();
    drawModes();
    return { title: existing ? "Edit chart" : "Add a chart", icon: "chart-bar", wide: true, focus: () => sql,
      body: h("div", { class: "cb" }, h("div", { class: "cb-form" },
        h("div", { class: "form-row" }, h("label", { class: "field-label" }, "1. What kind of chart?"), typeBox),
        h("div", { class: "form-row" }, h("label", { class: "field-label" }, "2. Where do the numbers come from?"), sql,
          h("div", { class: "field-help" }, "The first column is the label, every other column is a number. The sample below shows the shape."),
          h("button", { type: "button", class: "btn small", onclick: () => { const s = sampleFor(m.type); sql.value = s; m.sql = s; } }, "Use sample data")),
        text("3. Title (optional)", "title", "e.g. Cost per quarter"),
        h("div", { class: "cb-two" }, text("Label under the chart", "x", "e.g. Quarter"), text("Label beside the chart", "y", "e.g. Dollars")),
        modeRow,
        h("div", { class: "form-row" }, h("label", { class: "field-label" }, "4. Colours and size"), palBox, sizeBox),
        err), h("div", { class: "cb-side" }, h("div", { class: "field-label" }, "Preview"), stage, h("div", { class: "field-help" }, "Drawn with sample numbers. Your real data appears in the page preview."))),
      actions: [h("button", { class: "btn", onclick: () => close() }, "Cancel"), h("button", { class: "btn primary", onclick: save }, icon("check", 16), existing ? "Save chart" : "Add chart to page")] };
  }).done;
}

/** For the inspector: the chart row beside a page row, with the settings it needs for editing. */
export async function chartFor(state, row) {
  const mate = state.view.rows.find((x) => x.table === "chart" && x.page === row.fields.PAGE_NMBR && x.frame === row.fields.FRM_NUM && String(x.order) === String(row.fields.ROW_ORDR));
  if (!mate) return null;
  const c = await post("/api/row", { id: mate.id });
  return { id: row.id, chartId: mate.id, fields: row.fields, chart: c.fields };
}
