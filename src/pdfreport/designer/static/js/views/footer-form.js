// Footer settings: text with page-number tokens (typed once), then position, font, size, colour and the pages to skip, all by clicking.
import { h } from "../ui/dom.js";
import { formRow } from "../ui/kit.js";
import { stepper, chips, swatches } from "../ui/pick.js";
import { footerSample, insertAt } from "./template-model.js";

const FONTS = ["calibri", "Helvetica", "Helvetica-Bold", "Times-Roman", "Courier"];
const SKIPPABLE = [0, 1, 2, 3, 4];            // the first pages are the ones a cover or a letter usually leaves without a footer

export function footerForm(footer, onChange, errors = {}) {
  const root = h("div", { class: "footer-form" });
  let f = footer ? { ...footer, skip_pages: [...footer.skip_pages] } : null;
  const emit = () => onChange(f ? { ...f, x: +f.x, y: +f.y, font_size: +f.font_size } : null);
  const text = h("input", { id: "ft-text", type: "text", class: "mono", value: f ? f.text : "Page {actual_page_number} of {total_pages}", autocomplete: "off" });
  const preview = h("div", { class: "ft-sample", "aria-live": "polite" });
  text.addEventListener("input", () => { f.text = text.value; preview.textContent = footerSample(f.text); emit(); });
  const tokens = ["{actual_page_number}", "{total_pages}"].map((t) => h("button", { class: "chip token", type: "button", title: `Insert ${t}`, onclick: () => insertAt(text, t) }, t));
  const num = (key, label, min, max, step) => formRow(label, stepper({ value: f[key], min, max, step, label, onchange: (v) => { f[key] = v; emit(); } }), { error: errors["footer_" + key] });
  const skipChips = () => {
    const box = h("div", { class: "chips", role: "group", "aria-label": "Pages without a footer" });
    const draw = () => box.replaceChildren(...SKIPPABLE.map((n) => { const on = f.skip_pages.includes(n);
      return h("button", { type: "button", class: "chip pick-chip" + (on ? " on" : ""), "aria-pressed": String(on), onclick: () => { f.skip_pages = on ? f.skip_pages.filter((x) => x !== n) : [...f.skip_pages, n].sort((a, b) => a - b); draw(); emit(); } }, `Page ${n + 1}`); }));
    draw();
    return box;
  };
  const body = h("div", { class: "ft-body" });
  const toggle = h("label", { class: "switch" }, h("input", { type: "checkbox", role: "switch", checked: !!f, onchange: (e) => {
    f = e.target.checked ? { text: text.value, x: 258, y: 10, font_name: "calibri", font_size: 8, color: "#000000", skip_pages: [0] } : null;
    paint(); emit(); } }), h("span", { class: "switch-track" }), h("span", {}, "Show a footer on every page"));
  function paint() {
    body.classList.toggle("off", !f);
    if (!f) return body.replaceChildren();
    text.value = f.text;
    preview.textContent = footerSample(f.text);
    body.replaceChildren(
      formRow("Footer text", h("div", {}, text, h("div", { class: "chips", style: { marginTop: "8px" } }, ...tokens)), { id: "ft-text", help: h("span", {}, "Example on page 2 of 5: ", preview) }),
      h("div", { class: "ft-grid" }, num("x", "From the left", 0, 612, 1), num("y", "From the bottom", 0, 200, 1), num("font_size", "Size", 5, 24, 0.5),
        formRow("Font", chips({ value: f.font_name, options: FONTS, label: "Font", onchange: (v) => { f.font_name = v; emit(); } })),
        formRow("Colour", swatches({ value: f.color, label: "Footer colour", onchange: (v) => { f.color = v; emit(); } })),
        formRow("Leave pages without a footer", skipChips(), { help: "Pick the pages that stay clear, counted from the first page." })));
  }
  root.append(toggle, body); paint();
  return root;
}
