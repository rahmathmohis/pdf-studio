// Form controls built from the schema: each takes the current value and calls save(newValue) when the user commits it.
import { h } from "../../ui/dom.js";

export function field(label, input, errors = []) {
  return h("div", { class: "field" }, h("label", {}, label), input, ...errors.map((m) => h("div", { class: "err", role: "alert" }, m)));
}

const lines = (text, keepBlank) => text.split("\n").filter((l, i, a) => (keepBlank ? true : l.trim()) && !(keepBlank && i === a.length - 1 && l === ""));

/** A control for one schema field `f` ({kind, choices, ...}). */
export function control(f, value, save) {
  const k = f.kind;
  if (k === "choice") {
    return h("select", { onchange: (e) => save(e.target.value) }, h("option", { value: "" }, ""),
      ...f.choices.map((c) => h("option", { value: c, selected: String(value ?? "").toLowerCase() === c.toLowerCase() }, c)));
  }
  if (k === "bool") return h("input", { type: "checkbox", checked: !!value, onchange: (e) => save(e.target.checked) });
  if (k === "sql") return h("textarea", { value: value ?? "", spellcheck: false, rows: 6, onchange: (e) => save(e.target.value) });
  if (k === "list" || k === "rules") {
    const text = Array.isArray(value) ? value.join("\n") : value ?? "";
    return h("textarea", { value: text, spellcheck: false, rows: Math.min(10, Math.max(3, text.split("\n").length)),
      placeholder: k === "rules" ? "One rule per line, e.g. FONTSIZE,0,0,-1,0,11" : "One item per line",
      onchange: (e) => save(lines(e.target.value, k === "list")) });
  }
  if (k === "color") {
    const text = h("input", { value: value ?? "", placeholder: "#RRGGBB or a name", onchange: (e) => save(e.target.value) });
    const hex = /^#[0-9a-f]{6}$/i.test(value || "") ? value : "#000000";
    const pick = h("input", { type: "color", value: hex, title: "Pick a colour", style: { width: "34px", padding: "1px" },
      onchange: (e) => { text.value = e.target.value; save(e.target.value); } });
    return h("div", { style: { display: "flex", gap: "6px" } }, text, pick);
  }
  const input = h("input", { value: value ?? "", inputMode: k === "number" || k === "int" ? "decimal" : undefined,
    class: k === "number" || k === "int" ? "tnum" : "", onchange: (e) => save(e.target.value) });
  return input;
}

/** A group of sub-fields stored together (frame, header text, logo ...). Only the changed sub-field is sent. */
export function objectForm(fields, value, save, errors = []) {
  const current = { ...(value || {}) };
  return h("div", {}, ...fields.map((f) => field(f.label, control(f, current[f.name], (v) => { current[f.name] = v; save(current); }), errors)));
}
