// Template page: define the filters a person picks before a report runs (report month, contract, provider group...).
import { h } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { move, insertAt } from "./template-model.js";
import { filterForm } from "./filter-form.js";

export const blank = (n) => ({ name: "filter_" + n, label: "New filter", sql: "SELECT DISTINCT ", level: "run", required: true, default: "" });
export const NAME = /^[a-z][a-z0-9_]{1,40}$/;

/** Pure: a problem per filter index, or nothing. */
export function filterProblems(list) {
  const out = {}, seen = new Set();
  list.forEach((p, i) => {
    if (!NAME.test(p.name)) out[i] = "The name is lower case letters, digits and _, starting with a letter.";
    else if (p.name === "db_name" || seen.has(p.name)) out[i] = "This name is already used.";
    else if (!/^\s*(select|with)\b/i.test(p.sql)) out[i] = "The choices query must be a SELECT.";
    else if (!p.label.trim()) out[i] = "A label is required.";
    seen.add(p.name);
  });
  return out;
}

export function filtersEditor({ params, templateName, tin, onChange }) {
  const root = h("div", { class: "filters-ed" });
  let open = params.length ? 0 : -1;
  const emit = () => onChange(params.map((p) => ({ ...p })));
  const slug = (t) => t.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").replace(/^(\d)/, "f_$1").slice(0, 40);

  function card(p, i) {
    const err = filterProblems(params)[i], on = open === i;
    const label = h("input", { type: "text", value: p.label, "aria-label": "Label shown to the person running the report", oninput: (e) => { const before = slug(p.label); p.label = e.target.value; if (p.name === before || p.name.startsWith("filter_")) { p.name = slug(p.label) || p.name; name.value = p.name; hint.textContent = "{" + p.name + "}"; head.querySelector(".fe-n").textContent = "{" + p.name + "}"; } emit(); head.querySelector(".fe-t").textContent = p.label || "Untitled filter"; } });
    const name = h("input", { type: "text", class: "mono", value: p.name, spellcheck: false, "aria-label": "Name used in queries", oninput: (e) => { p.name = e.target.value.trim(); emit(); hint.textContent = "{" + p.name + "}"; head.querySelector(".fe-n").textContent = "{" + p.name + "}"; } });
    const hint = h("code", {}, "{" + p.name + "}");
    const sql = h("textarea", { class: "code", rows: 5, spellcheck: false, "aria-label": "Query that returns the choices", value: p.sql, oninput: (e) => { p.sql = e.target.value; emit(); } }, p.sql);
    const level = h("select", { "aria-label": "Level", onchange: (e) => { p.level = e.target.value; emit(); } },
      h("option", { value: "run", selected: p.level === "run" }, "Whole run: the same for every provider"), h("option", { value: "provider", selected: p.level === "provider" }, "Per provider: choices depend on the provider"));
    const req = h("input", { type: "checkbox", checked: p.required, onchange: (e) => { p.required = e.target.checked; emit(); } });
    const dflt = h("input", { type: "text", value: p.default, placeholder: "none", "aria-label": "Default value", oninput: (e) => { p.default = e.target.value; emit(); } });
    const earlier = params.slice(0, i).map((q) => "{" + q.name + "}");
    const tokens = h("div", { class: "chips", style: { marginTop: "6px" } }, ...["{db_name}", ...(p.level === "provider" ? ["{temp_prov_tin}"] : []), ...earlier]
      .map((tk) => h("button", { class: "chip token", type: "button", title: "Insert " + tk, onclick: () => insertAt(sql, tk) }, tk)));
    const trial = h("div", { class: "fe-trial" });
    const run = h("button", { class: "btn small", type: "button", onclick: () => {
      const form = filterForm({ template: templateName, params: params.slice(0, i + 1).map((q) => ({ ...q })), tin, test: params.map((q) => ({ ...q })), onChange: () => {} });
      trial.replaceChildren(h("div", { class: "muted small" }, "Pick the filters above it to see this one's choices:"), form.el);
    } }, icon("play", 14), "Try the choices");
    const head = h("div", { class: "fe-head" },
      h("button", { class: "fe-toggle", type: "button", "aria-expanded": String(on), onclick: () => { open = on ? -1 : i; draw(); } }, icon(on ? "chevron-down" : "chevron-right", 16), h("span", { class: "fe-t" }, p.label || "Untitled filter"), h("code", { class: "fe-n" }, "{" + p.name + "}"), h("span", { class: "badge outline" }, p.level === "run" ? "Whole run" : "Per provider"), p.required ? null : h("span", { class: "badge" }, "Optional")),
      h("div", { class: "row-actions" },
        h("button", { class: "btn small ghost icon", type: "button", "aria-label": "Move up", disabled: i === 0, onclick: () => { params.splice(0, params.length, ...move(params, i, i - 1)); open = i - 1; emit(); draw(); } }, icon("chevron-up", 14)),
        h("button", { class: "btn small ghost icon", type: "button", "aria-label": "Move down", disabled: i === params.length - 1, onclick: () => { params.splice(0, params.length, ...move(params, i, i + 1)); open = i + 1; emit(); draw(); } }, icon("chevron-down", 14)),
        h("button", { class: "btn small ghost icon", type: "button", "aria-label": "Remove filter", onclick: () => { params.splice(i, 1); open = -1; emit(); draw(); } }, icon("trash", 14))));
    return h("div", { class: "fe-card" + (on ? " open" : "") + (err ? " bad" : "") }, head,
      on ? h("div", { class: "fe-body" },
        h("div", { class: "fe-grid" }, h("div", { class: "form-row" }, h("label", { class: "field-label" }, "Label"), label), h("div", { class: "form-row" }, h("label", { class: "field-label" }, "Name in queries ", hint), name)),
        h("div", { class: "form-row" }, h("label", { class: "field-label" }, "Level"), level),
        h("div", { class: "form-row" }, h("label", { class: "field-label" }, "Query for the choices"), sql, tokens, h("div", { class: "field-help" }, "First column is the value, an optional second column is the label shown. Use ", hint, " in any query of this template.")),
        h("div", { class: "fe-grid" }, h("label", { class: "check" }, req, " Required before a report can run"), h("div", { class: "form-row" }, h("label", { class: "field-label" }, "Default value"), dflt)),
        err ? h("div", { class: "field-error", role: "alert" }, err) : null, run, trial) : null);
  }
  function draw() {
    root.replaceChildren(...params.map(card), ...(params.length ? [] : [h("p", { class: "muted" }, "No filters yet. Reports run for a provider only. Add a filter such as Report month or Contract to let people choose more.")]),
      h("button", { class: "btn", type: "button", onclick: () => { params.push(blank(params.length + 1)); open = params.length - 1; emit(); draw(); } }, icon("plus", 16), "Add a filter"));
  }
  draw();
  return { el: root, problems: () => filterProblems(params) };
}
