// Data-driven table rules (TBL_STYL_DYNMC): style cells by value, style rows by text, or format numbers.
import { h } from "../../ui/dom.js";
import { field, jsonEditor } from "./controls.js";

const MODES = [["none", "No data-driven rules"], ["flag", "Off (flag Y)"], ["cell", "Style cells by value"], ["row", "Style rows by text"], ["format", "Format numbers"]];

export function rulesForm(value, save, redraw) {
  const cur = JSON.parse(JSON.stringify(value || { mode: "none", rules: [] }));
  const push = () => save(cur.mode === "none" ? null : cur);
  const again = (v) => redraw && redraw(v);
  const parts = [h("select", { onchange: (e) => { cur.mode = e.target.value; cur.rules = cur.rules || []; push(); } },
    ...MODES.map(([v, t]) => h("option", { value: v, selected: (cur.mode || "none") === v }, t)))];
  const remove = (i) => h("button", { class: "btn small danger", onclick: () => { cur.rules.splice(i, 1); push(); } }, "Remove");
  const add = (blank) => h("button", { class: "btn small", onclick: () => { cur.rules.push(blank); again(cur); } }, "+ Rule");
  if (cur.mode === "cell") parts.push(field("Columns", h("input", { value: (cur.columns || []).join(","), placeholder: "0-based, e.g. 3,5",
    onchange: (e) => { cur.columns = e.target.value.split(",").map((s) => s.trim()).filter(Boolean); cur.single = false; push(); } })));
  if (cur.mode === "format") parts.push(field("Column", h("input", { value: cur.column ?? "", onchange: (e) => { cur.column = e.target.value; push(); } })));
  if (cur.mode === "cell" || cur.mode === "format") {
    (cur.rules || []).forEach((r, i) => parts.push(h("div", { class: "cell-card" },
      field(cur.mode === "cell" ? "When value" : "When", h("input", { value: r.when, placeholder: "> 0, == 5, contains ($", onchange: (e) => { r.when = e.target.value; push(); } })),
      field(cur.mode === "cell" ? "Style" : "Show as", h("input", { value: r.text, placeholder: cur.mode === "cell" ? "BACKGROUND,#33CC33~TEXTCOLOR,white" : "({abs})", onchange: (e) => { r.text = e.target.value; push(); } })),
      remove(i))));
    parts.push(add({ when: "", text: "" }));
  }
  if (cur.mode === "row") {
    (cur.rules || []).forEach((r, i) => parts.push(h("div", { class: "cell-card" },
      field("Column", h("input", { value: r.condition_column ?? 0, class: "tnum", onchange: (e) => { r.condition_column = e.target.value; push(); } })),
      field("Text test", h("input", { value: r.condition_value ?? "", placeholder: "contains:Net due, equals:X", onchange: (e) => { r.condition_value = e.target.value; push(); } })),
      field("Rows", h("input", { value: r.row_range ?? "", placeholder: "-1 last, data, or 0,3", onchange: (e) => { r.row_range = e.target.value; push(); } })),
      field("Style", h("input", { value: r.style ?? "", onchange: (e) => { r.style = e.target.value; push(); } })),
      remove(i))));
    parts.push(add({ condition_column: 0, condition_value: "", row_range: "", style: "" }));
  }
  return h("div", {}, ...parts, jsonEditor(value, (v) => save(v)));
}
