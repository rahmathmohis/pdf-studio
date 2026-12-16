// TBL_STYL as a list of style rules: command, the cell range it covers, and its value. Nobody types "CMD,0,0,-1,0,..." by hand.
import { h } from "../../ui/dom.js";

const COMMANDS = [
  ["BACKGROUND", "Cell background"], ["TEXTCOLOR", "Text colour"], ["FONTNAME", "Font"], ["FONTSIZE", "Font size"], ["LEADING", "Line spacing"],
  ["ALIGN", "Horizontal align"], ["VALIGN", "Vertical align"], ["GRID", "Grid lines"], ["BOX", "Outline"], ["LINEBELOW", "Line below"],
  ["LINEABOVE", "Line above"], ["LINEBEFORE", "Line before"], ["LINEAFTER", "Line after"], ["ROWBACKGROUNDS", "Alternate row colours"],
  ["SPAN", "Merge cells"], ["LEFTPADDING", "Left padding"], ["RIGHTPADDING", "Right padding"], ["TOPPADDING", "Top padding"], ["BOTTOMPADDING", "Bottom padding"],
];
const NO_VALUE = new Set(["SPAN"]);

/** "CMD,c0,r0,c1,r1,rest..." -> {cmd, range:[c0,r0,c1,r1], value} */
export function parseRule(text) {
  const p = text.split(",");
  const range = p.slice(1, 5).map((x) => x.trim());
  return { cmd: p[0].trim(), range: range.length === 4 ? range : ["0", "0", "-1", "-1"], value: p.slice(5).join(",").trim() };
}
export const formatRule = ({ cmd, range, value }) => [cmd, ...range, ...(value !== "" && !NO_VALUE.has(cmd) ? [value] : [])].join(",");

export function tableStyleForm(value, save, redraw) {
  const rules = (value || []).map(parseRule);
  const push = () => save(rules.map(formatRule));
  const parts = rules.map((r, i) => {
    const known = COMMANDS.some(([c]) => c === r.cmd);
    const cmd = h("select", { "aria-label": "Style", onchange: (e) => { r.cmd = e.target.value; push(); } },
      ...(known ? [] : [h("option", { value: r.cmd, selected: true }, r.cmd)]),
      ...COMMANDS.map(([c, t]) => h("option", { value: c, selected: c === r.cmd }, t)));
    const nums = r.range.map((v, k) => h("input", { value: v, class: "tnum", "aria-label": ["from column", "from row", "to column", "to row"][k], style: { width: "100%" },
      onchange: (e) => { r.range[k] = e.target.value.trim(); push(); } }));
    const hex = /^#[0-9a-f]{6}$/i.test(r.value) ? r.value : null;
    const val = NO_VALUE.has(r.cmd) ? null : h("div", { style: { display: "flex", gap: "6px" } },
      h("input", { value: r.value, placeholder: "e.g. #4472C4, 11, Helvetica-Bold, 0.5,white", onchange: (e) => { r.value = e.target.value; push(); } }),
      hex ? h("input", { type: "color", value: hex, style: { width: "34px", padding: "1px" }, "aria-label": "Pick colour", onchange: (e) => { r.value = e.target.value; push(); } }) : null);
    return h("div", { class: "cell-card" }, cmd,
      h("div", { class: "range-grid" }, ...nums),
      h("div", { class: "hint" }, "columns and rows, 0 is the first, -1 the last"), val,
      h("button", { class: "btn small danger", onclick: () => { rules.splice(i, 1); push(); } }, "Remove"));
  });
  parts.push(h("button", { class: "btn small", onclick: () => { rules.push({ cmd: "BACKGROUND", range: ["0", "0", "-1", "0"], value: "" }); redraw && redraw(rules.map(formatRule)); } }, "+ Style rule"));
  // The same rules as plain text, one per line: paste a whole style in one go, or read them at a glance.
  const text = h("textarea", { class: "mono", spellcheck: false, rows: Math.min(14, Math.max(3, rules.length + 1)), "aria-label": "Style rules as text", placeholder: "One rule per line, e.g. BACKGROUND,0,0,-1,0,#4472C4",
    value: rules.map(formatRule).join("\n"), onchange: (e) => save(e.target.value.split("\n").map((l) => l.trim()).filter(Boolean)) });
  parts.push(h("details", { class: "rules-text" }, h("summary", {}, "Edit all rules as text"), text));
  return h("div", {}, ...parts);
}
