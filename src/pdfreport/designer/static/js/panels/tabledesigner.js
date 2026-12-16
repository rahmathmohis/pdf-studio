// Table designer: headers, widths, alignment, bold, header colour, stripes and lines, with a live preview of real rows.
import { h } from "../ui/dom.js";
import { modal } from "../ui/dialog.js";
import { icon } from "../ui/icons.js";
import { post } from "../core/api.js";
import { defaults, rulesOut, rulesIn, widthsOut, widthsIn, labelsOut } from "./tablemodel.js";

export async function tableDesigner(state, commands, row) {
  const f = row.fields, sql = String(f.QRY_TXT || "").trim();
  if (!sql) throw new Error("Give the table a query first (Build query), then design its columns.");
  const sample = await post("/api/query/run", { sql, tin: state.tin, values: state.params || {}, limit: 6 });
  const names = sample.columns, labels = Array.isArray(f.HDR_LST) ? f.HDR_LST : [];
  const font = String(f.FNT_NM || "Helvetica");
  const s = rulesIn(Array.isArray(f.TBL_STYL) ? f.TBL_STYL : [], names, labels);
  widthsIn(f.CLM_WDTH, names.length).forEach((w, i) => (s.columns[i].width = w));
  return modal((close) => {
    const view = h("div", { class: "td-preview", role: "img", "aria-label": "Preview of the table" }), cards = h("div", { class: "td-cols" }), err = h("div", { class: "field-error", role: "alert" });
    const ALIGN = { LEFT: "left", CENTER: "center", RIGHT: "right" };
    function paint() {
      const total = s.columns.reduce((a, c) => a + (Number(c.width) || 0), 0), free = s.columns.filter((c) => !Number(c.width)).length;
      const cell = (c, i, v, head) => h(head ? "th" : "td", { style: { textAlign: ALIGN[c.align], fontWeight: (head && s.header.on && s.header.bold) || (!head && c.bold) ? "700" : "400",
        background: head && s.header.on ? s.header.fill : "", color: head && s.header.on ? s.header.text : "", width: Number(c.width) ? Number(c.width) + "px" : free ? `${Math.max(60, (520 - total) / free)}px` : "auto",
        borderBottom: s.lines === "rows" || s.lines === "grid" ? "1px solid " + s.lineColor : "", borderRight: s.lines === "grid" ? "1px solid " + s.lineColor : "" } }, v == null ? "" : String(v));
      view.replaceChildren(h("table", {}, h("thead", {}, h("tr", {}, ...s.columns.map((c, i) => cell(c, i, c.label || names[i], true)))),
        h("tbody", {}, ...sample.rows.map((r, k) => h("tr", { style: { background: s.zebra && k % 2 === 1 ? s.zebra : "" } }, ...s.columns.map((c, i) => cell(c, i, r[i], false)))))));
    }
    const colorBox = (label, get, set) => h("label", { class: "td-color" }, h("span", {}, label), h("input", { type: "color", value: get() || "#ffffff", onchange: (e) => { set(e.target.value); paint(); } }));
    function drawCols() {
      cards.replaceChildren(...s.columns.map((c, i) => h("div", { class: "td-col" },
        h("div", { class: "td-colhead" }, h("span", { class: "mono muted small" }, names[i]), h("span", { class: "muted small" }, sample.rows[0] ? " e.g. " + String(sample.rows[0][i] ?? "") : "")),
        h("div", { class: "td-fields" },
          h("label", {}, h("span", {}, "Heading"), h("input", { type: "text", value: c.label, "aria-label": "Heading for " + names[i], oninput: (e) => { c.label = e.target.value; paint(); } })),
          h("label", {}, h("span", {}, "Width"), h("input", { type: "text", inputMode: "numeric", class: "tnum", placeholder: "auto", value: c.width, "aria-label": "Width of " + names[i], oninput: (e) => { c.width = e.target.value.replace(/[^\d.]/g, ""); paint(); } })),
          h("div", { class: "seg compact", role: "group", "aria-label": "Alignment of " + names[i] }, ...[["LEFT", "Left"], ["CENTER", "Centre"], ["RIGHT", "Right"]].map(([a, t]) => h("button", { type: "button", class: c.align === a ? "on" : "", "aria-pressed": String(c.align === a), onclick: () => { c.align = a; drawCols(); paint(); } }, t))),
          h("label", { class: "check" }, h("input", { type: "checkbox", checked: c.bold, onchange: (e) => { c.bold = e.target.checked; paint(); } }), "Bold")))));
    }
    const lines = h("select", { "aria-label": "Lines", onchange: (e) => { s.lines = e.target.value; paint(); } }, ...[["none", "No lines"], ["rows", "A line under each row"], ["grid", "A full grid"]].map(([v, t]) => h("option", { value: v, selected: s.lines === v }, t)));
    const header = h("label", { class: "check" }, h("input", { type: "checkbox", checked: s.header.on, onchange: (e) => { s.header.on = e.target.checked; paint(); } }), "Style the heading row");
    const zebra = h("label", { class: "check" }, h("input", { type: "checkbox", checked: !!s.zebra, onchange: (e) => { s.zebra = e.target.checked ? "#f3f6fb" : ""; zc.style.display = s.zebra ? "" : "none"; zc.querySelector("input").value = s.zebra || "#f3f6fb"; paint(); } }), "Alternate row shading");
    const zc = colorBox("Shade", () => s.zebra, (v) => (s.zebra = v)); zc.style.display = s.zebra ? "" : "none";
    async function save() {
      err.textContent = "";
      try {
        await commands.batch([{ op: "set_field", args: { id: row.id, column: "HDR_LST", value: labelsOut(s.columns, names) } },
          { op: "set_field", args: { id: row.id, column: "CLM_WDTH", value: widthsOut(s.columns) } },
          { op: "set_field", args: { id: row.id, column: "TBL_STYL", value: rulesOut(s, font) } }], [row.id]);
        close(true);
      } catch (e) { err.textContent = e.message; }
    }
    paint(); drawCols();
    return { title: "Design the table", icon: "table", wide: true,
      body: h("div", { class: "td" }, h("div", { class: "field-label" }, "Preview with real rows"), view,
        h("div", { class: "td-look" }, header, colorBox("Heading fill", () => s.header.fill, (v) => (s.header.fill = v)), colorBox("Heading text", () => s.header.text, (v) => (s.header.text = v)), zebra, zc, h("label", {}, lines)),
        h("div", { class: "field-label" }, "Columns"), cards, err,
        s.other.length ? h("div", { class: "field-help" }, `${s.other.length} other style rule${s.other.length === 1 ? "" : "s"} on this table ${s.other.length === 1 ? "is" : "are"} kept as they are.`) : null),
      actions: [h("button", { class: "btn", onclick: () => close() }, "Cancel"), h("button", { class: "btn primary", onclick: save }, icon("check", 16), "Apply to table")] };
  }).done;
}
