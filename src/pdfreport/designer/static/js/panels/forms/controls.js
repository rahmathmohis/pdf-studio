// Form controls built from the schema: each takes the current value and calls save(newValue) when the user commits it.
import { h } from "../../ui/dom.js";
import { stepper, swatches, toggle, chips } from "../../ui/pick.js";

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
  if (k === "bool") return toggle({ value, label: f.label, onchange: save });
  if (k === "pages") {            // page numbers of the part, picked by clicking: a header item left off the chosen pages
    const have = new Set((Array.isArray(value) ? value : []).map(Number)), all = (f.pages && f.pages.length ? f.pages : [...have].sort((a, b) => a - b));
    if (!all.length) return h("span", { class: "hint" }, "No other pages yet.");
    const box = h("div", { class: "chips", role: "group", "aria-label": f.label });
    const draw = () => box.replaceChildren(...all.map((n) => h("button", { type: "button", class: "chip pick-chip" + (have.has(n) ? " on" : ""), "aria-pressed": String(have.has(n)),
      onclick: () => { have.has(n) ? have.delete(n) : have.add(n); draw(); save([...have].sort((a, b) => a - b)); } }, `Page ${n}`)));
    draw();
    return box;
  }
  if (k === "number" || k === "int") {
    const cur = value === "" || value == null ? null : Number(value);
    const fine = f.step ?? (f.name === "ROW_ORDR" ? 0.5 : (cur != null && !Number.isInteger(cur) && Math.abs(cur) < 5 ? 0.05 : k === "int" ? 1 : 0.5));
    return stepper({ value: cur ?? 0, min: f.min ?? 0, max: f.max, step: fine, label: f.label || f.name || "", onchange: save });
  }
  if (k === "sql") return h("textarea", { value: value ?? "", spellcheck: false, rows: 6, onchange: (e) => save(e.target.value) });
  if (k === "list" || k === "rules") {
    const text = Array.isArray(value) ? value.join("\n") : value ?? "";
    return h("textarea", { value: text, spellcheck: false, rows: Math.min(10, Math.max(3, text.split("\n").length)),
      placeholder: k === "rules" ? "One rule per line, e.g. FONTSIZE,0,0,-1,0,11" : "One item per line",
      onchange: (e) => save(lines(e.target.value, k === "list")) });
  }
  if (k === "color") return swatches({ value, label: f.label || "colour", onchange: save });
  const input = h("input", { value: value ?? "", inputMode: k === "number" || k === "int" ? "decimal" : undefined,
    class: k === "number" || k === "int" ? "tnum" : "", onchange: (e) => save(e.target.value) });
  return input;
}

/** A group of sub-fields stored together (frame, header text, logo ...). Only the changed sub-field is sent. */
export function objectForm(fields, value, save, errors = []) {
  const current = { ...(value || {}) };
  return h("div", {}, ...fields.map((f) => field(f.label, control(f, current[f.name], (v) => { current[f.name] = v; save(current); }), errors)));
}

/** The value of a structured field as editable JSON: paste a whole setup at once instead of clicking through its cards. */
export function jsonEditor(value, save, label = "Edit as JSON") {
  const box = h("textarea", { class: "mono", spellcheck: false, rows: 8, "aria-label": label, value: value == null ? "" : JSON.stringify(value, null, 1),
    onchange: (e) => {
      const text = e.target.value.trim();
      let parsed = null;
      if (text) { try { parsed = JSON.parse(text); } catch (err) { box.classList.add("bad"); box.title = "Not valid JSON: " + err.message; return; } }
      box.classList.remove("bad"); box.title = "";
      save(parsed);
    } });
  return h("details", { class: "json-edit" }, h("summary", {}, label), box);
}
