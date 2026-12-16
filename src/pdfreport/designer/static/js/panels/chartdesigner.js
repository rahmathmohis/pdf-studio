// Chart designer: one window per report-style chart. Every query box says what it must return and where it is used, every colour has a name,
// and "Test" runs the query and checks its columns. Writes the page row and the chart settings row (the legacy columns the renderer reads).
import { h, fill } from "../ui/dom.js";
import { modal } from "../ui/dialog.js";
import { icon } from "../ui/icons.js";
import { post } from "../core/api.js";
import { insertionPoint } from "./palette.js";
import { orderBetween } from "../canvas/interact.js";
import { queryBuilder } from "./querybuilder.js";
import { guideFor, readModel, changes, problems, checkColumns, splitList, allSlots } from "./chartguides.js";
import { stepper, chips, toggle, swatches } from "../ui/pick.js";

const NS = "http://www.w3.org/2000/svg", s = (t, a = {}, ...k) => { const e = document.createElementNS(NS, t); for (const [x, v] of Object.entries(a)) e.setAttribute(x, v); e.append(...k); return e; };

/** A drawing of the chart from sample numbers and the colours picked so far, so a colour choice shows at once. */
export function sketch(guide, m) {
  const W = 360, H = Math.round((W * m.size[1]) / m.size[0]), svg = s("svg", { viewBox: `0 0 ${W} ${Math.max(H, 150)}`, class: "cb-sketch", role: "img", "aria-label": "Chart preview" });
  const HH = Math.max(H, 150), plotW = guide.sketch === "area" ? 230 : W - 40, top = 14, base = HH - 24;
  svg.append(s("rect", { width: W, height: HH, fill: m.slots.bg || "#fff" }));
  if (guide.sketch === "area") {
    const bands = [[0, 0.30, m.slots.zone1], [0.30, 0.58, m.slots.zone2], [0.58, 1, m.slots.zone3]], at = (f) => base - (base - top) * f;
    bands.forEach(([lo, hi, c]) => svg.append(s("rect", { x: 30, y: at(hi), width: plotW - 30, height: at(lo) - at(hi), fill: c })));
    const dash = { "--": "6 3", ":": "2 3", "-.": "6 3 2 3" }[m.slots.lstyle] || null;
    [0.30, 0.58].forEach((f) => svg.append(s("line", { x1: 30, x2: plotW, y1: at(f), y2: at(f), stroke: m.slots.limits, "stroke-width": 2, ...(dash ? { "stroke-dasharray": dash } : {}) })));
    if (m.slots.lleft !== "0") svg.append(s("line", { x1: 30, x2: 30, y1: top, y2: base, stroke: "#374151" }));
    if (m.slots.lbottom !== "0") svg.append(s("line", { x1: 30, x2: plotW, y1: base, y2: base, stroke: "#374151" }));
    const data = [0.22, 0.4, 0.34, 0.7], xs = data.map((_, i) => 30 + 20 + ((plotW - 80) * i) / 3), pts = data.map((v, i) => `${xs[i]},${at(v)}`).join(" ");
    svg.append(s("polyline", { points: pts, fill: "none", stroke: m.slots.line, "stroke-width": 2.5 }), ...data.map((v, i) => s("circle", { cx: xs[i], cy: at(v), r: 3.5, fill: m.slots.line })));
    xs.forEach((x, i) => svg.append(s("text", { x, y: HH - 8, "text-anchor": "middle", "font-size": 8, fill: "#6b7280" }, `Period ${i + 1}`)));
    const names = splitList(m.slots.zones);
    svg.append(s("rect", { x: plotW + 8, y: top, width: W - plotW - 16, height: 38, fill: "#fff", stroke: "#6495ED", "stroke-width": 1.2 }), s("text", { x: plotW + 8 + (W - plotW - 16) / 2, y: top + 22, "text-anchor": "middle", "font-size": 8, "font-weight": 700 }, (m.slots.box || m.slots.title || "Legend heading").replace(/\\n/g, " ").slice(0, 26)));
    [m.slots.zone3, m.slots.zone2, m.slots.zone1].forEach((c, i) => svg.append(s("rect", { x: plotW + 12, y: top + 60 + i * 20, width: 14, height: 12, fill: c, stroke: "#999" }), s("text", { x: plotW + 32, y: top + 70 + i * 20, "font-size": 7.5 }, (names[2 - i] || "").slice(0, 24))));
  } else {
    [18, 30, 22, 36, 14].forEach((v, i) => { const bw = (plotW - 20) / 5; svg.append(s("rect", { x: 30 + i * bw + bw * 0.1, y: base - v * ((base - top) / 40), width: bw * 0.8, height: v * ((base - top) / 40), fill: m.slots.bars })); });
    svg.append(s("line", { x1: 28, x2: W - 10, y1: base, y2: base, stroke: "#374151" }), s("line", { x1: 28, x2: 28, y1: top, y2: base, stroke: "#374151" }));
  }
  return svg;
}

/** The page row (and its chart-settings row, if it has one) behind a selected chart, for editing. */
export async function guideTarget(state, row) {
  const f = row.fields;
  const mate = state.view.rows.find((x) => x.table === "chart" && String(x.page) === String(f.PAGE_NMBR) && String(x.frame) === String(f.FRM_NUM) && String(x.order) === String(f.ROW_ORDR));
  return { id: row.id, chartId: mate ? mate.id : null, fields: f, chart: mate ? (await post("/api/row", { id: mate.id })).fields : {}, page: [f.PAGE_NMBR, f.FRM_NUM, f.ROW_ORDR] };
}

const SIZES = [["Small", 0.75], ["As designed", 1], ["Larger", 1.25]];

/** Open the designer for a new chart of `type`, or for `existing` (see guideTarget). Resolves true when saved. */
export function chartDesigner(state, commands, existing = null, type = "area_graph") {
  const kind = existing ? String(existing.fields.IMG_TYP || type).toLowerCase() : type, guide = guideFor(kind);
  if (!guide) return Promise.resolve(false);
  const layout = existing ? existing.fields : {}, chart = existing ? existing.chart : {};
  const before = readModel(guide, layout, chart);
  if (!existing) for (const q of guide.queries) before.queries[q.id] = "";
  const m = { queries: { ...before.queries }, slots: { ...before.slots }, size: [...before.size] };
  if (!existing) for (const q of guide.queries) if (q.required) m.queries[q.id] = q.example;
  const baseSize = [...before.size];
  return modal((close) => {
    const stage = h("div", { class: "cb-stage" }), err = h("div", { class: "field-error", role: "alert" }), sizeBox = h("div", { class: "cb-sizes" });
    const redraw = () => { stage.replaceChildren(sketch(guide, m)); sizeBox.replaceChildren(...SIZES.map(([name, k]) => {
      const on = Math.abs(m.size[0] - baseSize[0] * k) < 1;
      return h("button", { type: "button", class: "chip cb-size" + (on ? " on" : ""), "aria-pressed": String(on), onclick: () => { m.size = [Math.round(baseSize[0] * k), Math.round(baseSize[1] * k)]; redraw(); } }, name);
    })); };

    const queryCard = (q, n) => {
      const box = h("textarea", { rows: q.required ? 6 : 3, spellcheck: false, class: "mono", "aria-label": q.label, placeholder: q.required ? "SELECT …" : "Leave empty to skip", oninput: (e) => { m.queries[q.id] = e.target.value; result.replaceChildren(); } }, m.queries[q.id]);
      const result = h("div", { class: "cd-result", "aria-live": "polite" });
      const set = (sql) => { box.value = sql; m.queries[q.id] = sql; result.replaceChildren(); };
      async function test() {
        const sql = box.value.trim();
        if (!sql) return result.replaceChildren(h("p", { class: "muted" }, "Write the query first."));
        result.replaceChildren(h("p", { class: "muted" }, h("span", { class: "spinner" }), " Running…"));
        try {
          const r = await post("/api/query/run", { sql, tin: state.tin, values: state.params || {}, limit: 5 }), note = checkColumns(q, r.columns, r.rows);
          fill(result, h("div", { class: note ? "cd-warn" : "cd-ok" }, icon(note ? "alert" : "check", 14), " ", note || `Returns ${r.columns.length} column${r.columns.length === 1 ? "" : "s"} and ${r.rows.length} row${r.rows.length === 1 ? "" : "s"}. ${q.required || q.rows ? "This fits." : ""}`),
            r.rows.length ? h("div", { class: "table-wrap" }, h("table", { class: "ttable" }, h("thead", {}, h("tr", {}, ...r.columns.map((c) => h("th", {}, c)))), h("tbody", {}, ...r.rows.map((row) => h("tr", {}, ...row.map((v) => h("td", {}, v == null ? "" : String(v)))))))) : h("div", { class: "field-help" }, "The test uses the provider and filters chosen for the page preview, so a query that depends on another choice can look empty here."));
        } catch (e) { result.replaceChildren(h("div", { class: "field-error", role: "alert" }, e.message)); }
      }
      return h("div", { class: "cd-card" },
        h("div", { class: "cd-card-head" }, h("span", { class: "cd-n" }, n), h("b", {}, q.label), h("span", { class: "cd-badge" + (q.required ? " req" : "") }, q.required ? "required" : "optional")),
        h("div", { class: "cd-returns" }, h("span", {}, "Must return"), ...q.columns.map((c, i) => h("code", {}, `${i + 1}. ${c}`)), q.rows === 1 ? h("span", { class: "muted" }, "· one row") : null),
        h("div", { class: "field-help" }, q.help), box,
        h("div", { class: "cd-actions" },
          h("button", { type: "button", class: "btn small", onclick: () => set(q.example) }, "Use example"),
          h("button", { type: "button", class: "btn small", onclick: async () => { const sql = await queryBuilder({ tin: state.tin, values: state.params || {}, filters: state.filterDefs || [], sql: box.value }); if (sql) set(sql); } }, icon("data", 14), "Build query"),
          h("button", { type: "button", class: "btn small primary", onclick: test }, icon("play", 14), "Test")),
        result);
    };

    const repaint = () => stage.replaceChildren(sketch(guide, m));
    const swatch = (c) => h("div", { class: "pick-row" }, h("label", {}, c.label), swatches({ value: m.slots[c.id], label: c.label, onchange: (v) => { m.slots[c.id] = v; repaint(); } }));
    /** One setting as the control that fits it: steppers, chips, switches and swatches, never a typing box (except words). */
    const control = (f) => {
      const set = (v) => { m.slots[f.id] = String(v); repaint(); };
      if (f.kind === "color") return swatches({ value: m.slots[f.id], label: f.label, onchange: set });
      if (f.kind === "stepper") return stepper({ value: m.slots[f.id], min: f.min, max: f.max, step: f.step, unit: f.unit || "", label: f.label, onchange: set });
      if (f.kind === "chips" || f.kind === "choice") return chips({ value: m.slots[f.id], options: f.choices, label: f.label, onchange: set });
      if (f.kind === "toggle" || f.kind === "bool") return toggle({ value: m.slots[f.id], label: f.label, onchange: (on) => set(on ? "1" : "0") });
      if (f.kind === "list3") {
        const names = splitList(m.slots[f.id]).concat(["", "", ""]).slice(0, 3), sync = () => { m.slots[f.id] = names.join(","); repaint(); };
        return h("div", { class: "cd-three" }, ...names.map((v, i) => h("input", { type: "text", value: v, "aria-label": `${f.label} ${i + 1}`, oninput: (e) => { names[i] = e.target.value.replace(/,/g, " "); sync(); } })));
      }
      return h("input", { type: "text", value: m.slots[f.id], oninput: (e) => set(e.target.value) });     // words only: a title or a caption
    };
    const fieldRow = (f) => h("div", { class: "form-row" }, h("label", { class: "field-label" }, f.label), control(f), f.help ? h("div", { class: "field-help" }, f.help) : null);
    const lookGroup = (g) => h("div", { class: "pick-group" }, h("h5", {}, g.title), ...g.items.map((f) => h("div", { class: "pick-row" }, h("label", {}, f.label), control(f))));

    async function save() {
      err.textContent = "";
      const bad = problems(guide, m);
      if (bad.length) return (err.textContent = bad[0]);
      try {
        if (existing) {
          const diff = changes(guide, m, before, layout, chart), ops = [];
          for (const [column, value] of Object.entries(diff.layout)) ops.push({ op: "set_field", args: { id: existing.id, column, value } });
          if (Object.keys(diff.chart).length && !existing.chartId) {
            const [PAGE_NMBR, FRM_NUM, ROW_ORDR] = existing.page;
            ops.push({ op: "add_row", args: { table: "chart", data: { PAGE_NMBR, FRM_NUM, ROW_ORDR, ...guide.chart, ...diff.chart } } });
          } else for (const [column, value] of Object.entries(diff.chart)) ops.push({ op: "set_field", args: { id: existing.chartId, column, value } });
          if (ops.length) await commands.batch(ops, [existing.id]);
        } else {
          const blank = { queries: Object.fromEntries(guide.queries.map((q) => [q.id, ""])), slots: Object.fromEntries(allSlots(guide).map((x) => [x.id, "\u0000"])), size: [0, 0] };
          const diff = changes(guide, m, blank, {}, {});
          const at = insertionPoint(state.view.rows, state.selection[state.selection.length - 1]);
          const frame = state.view.rows.filter((r) => r.table === "layout" && r.page === at.PAGE_NMBR && r.frame === at.FRM_NUM);
          const prev = frame.filter((r) => r.order < at.ROW_ORDR).sort((a, b) => b.order - a.order)[0], next = frame.filter((r) => r.order > at.ROW_ORDR).sort((a, b) => a.order - b.order)[0];
          const gap = prev && !prev.type.startsWith("empty_space");
          const chartAt = gap ? (orderBetween(at.ROW_ORDR, next ? next.order : null) ?? at.ROW_ORDR + 0.0001) : at.ROW_ORDR, ops = [];
          if (gap) ops.push({ op: "add_row", args: { table: "layout", data: { ...at, CMPNT_TYPE: "empty_space", SPC_HGHT: 10 } } });
          ops.push({ op: "add_row", args: { table: "layout", data: { ...at, ROW_ORDR: chartAt, CMPNT_TYPE: "image", IMG_TYP: kind, ...guide.layout, ...diff.layout } } },
            { op: "add_row", args: { table: "chart", data: { PAGE_NMBR: at.PAGE_NMBR, FRM_NUM: at.FRM_NUM, ROW_ORDR: chartAt, ...guide.chart, ...diff.chart } } });
          const view = await commands.batch(ops);
          const made = view && view.rows.find((x) => x.table === "layout" && x.page === at.PAGE_NMBR && x.frame === at.FRM_NUM && Math.abs(x.order - chartAt) < 1e-6);
          if (made) await commands.select([made.id]);
        }
        close(true);
      } catch (e) { err.textContent = e.message; }
    }

    redraw();
    const required = guide.queries.filter((q) => q.required), optional = guide.queries.filter((q) => !q.required);
    return { title: existing ? `Edit chart · ${guide.name}` : `Add chart · ${guide.name}`, icon: "chart-rect", wide: true, focus: () => null,
      body: h("div", { class: "cb cd" }, h("div", { class: "cb-form" },
        h("p", { class: "hint" }, guide.summary),
        h("div", { class: "cd-step" }, h("h4", {}, "1. Data: what to draw"), ...required.map((q, i) => queryCard(q, i + 1)),
          optional.length ? h("details", { class: "cd-more", open: optional.some((q) => m.queries[q.id].trim()) }, h("summary", {}, `Optional queries (${optional.length})`), ...optional.map((q, i) => queryCard(q, required.length + i + 1))) : null),
        h("div", { class: "cd-step" }, h("h4", {}, "2. Colours"), h("div", { class: "cd-colors" }, ...guide.colors.map(swatch))),
        h("div", { class: "cd-step" }, h("h4", {}, "3. Words and shape"), ...guide.fields.map(fieldRow), h("div", { class: "form-row" }, h("label", { class: "field-label" }, "Size on the page"), sizeBox)),
        guide.looks ? h("div", { class: "cd-step" }, h("h4", {}, "4. Look in detail"), h("p", { class: "hint" }, "Every setting the chart renderer reads, changed by clicking."), ...guide.looks.map(lookGroup)) : null,
        err), h("div", { class: "cb-side" }, h("div", { class: "field-label" }, "Preview"), stage, h("div", { class: "field-help" }, "A drawing from sample numbers that follows your colours. Your real data appears in the page preview after saving."))),
      actions: [h("button", { class: "btn", onclick: () => close() }, "Cancel"), h("button", { class: "btn primary", onclick: save }, icon("check", 16), existing ? "Save chart" : "Add chart to page")] };
  }).done;
}
