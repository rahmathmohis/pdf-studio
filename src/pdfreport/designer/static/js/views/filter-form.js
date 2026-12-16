// The run filters of a template as cascading dropdowns: each one loads its choices when the ones before it are set.
import { h } from "../ui/dom.js";
import { post } from "../core/api.js";
import { combobox } from "../ui/combobox.js";

/** Pure: which filters can load now. A filter waits for the required ones before it that it names in its query, and (level 'provider') for a provider.
 *  An optional filter left blank does not hold the later ones back: they load with it empty (the query decides what blank means). */
export function waitingOn(params, index, values, tin) {
  const p = params[index], missing = [];
  if (p.level === "provider" && !tin) missing.push("a provider");
  for (const q of params.slice(0, index)) if (q.required && p.sql.includes("{" + q.name + "}") && !values[q.name]) missing.push(q.label);
  return missing;
}
/** Pure: clear every filter after `index` (their choices may no longer apply). */
export function resetAfter(params, index, values) {
  const out = { ...values };
  for (const q of params.slice(index + 1)) delete out[q.name];
  return out;
}
export const complete = (params, values) => params.every((p) => !p.required || values[p.name] || p.default);

/**
 * filterForm({ template, params, tin, test, onChange }) -> { el, values(), reload() }
 * `test` (optional) is the filter list being edited: choices then come from /api/params/test instead of the saved template.
 */
export function filterForm({ template, params, tin, test, onChange }) {
  let values = Object.fromEntries(params.filter((p) => p.default).map((p) => [p.name, p.default]));
  const el = h("div", { class: "filters", role: "group", "aria-label": "Report filters" });
  const state = params.map(() => ({ options: null, loading: false, error: "" }));
  const note = (m) => h("div", { class: "field-help" }, m);

  async function load(i) {
    const p = params[i];
    if (waitingOn(params, i, values, tin).length) { state[i] = { options: null, loading: false, error: "" }; return draw(); }
    state[i] = { options: null, loading: true, error: "" }; draw();
    try {
      const r = test ? await post("/api/params/test", { params: test, name: p.name, values, tin }) : await post("/api/params/options", { template, name: p.name, values, tin });
      state[i] = { options: r.options, loading: false, error: "", truncated: r.truncated };
      if (!r.options.some((o) => o.value === values[p.name])) delete values[p.name];
      if (!values[p.name] && p.required && r.options.length === 1) values[p.name] = r.options[0].value;
    } catch (e) { state[i] = { options: null, loading: false, error: e.message }; }
    draw();
  }
  async function pick(i, value) {
    if (value) values[params[i].name] = value; else delete values[params[i].name];
    values = resetAfter(params, i, values);
    for (let j = i + 1; j < params.length; j++) state[j] = { options: null, loading: false, error: "" };
    draw(); onChange && onChange({ ...values });
    for (let j = i + 1; j < params.length; j++) if (params[j].sql.includes("{" + params[i].name + "}")) await load(j);
  }
  function draw() {
    el.replaceChildren(...params.map((p, i) => {
      const s = state[i], wait = waitingOn(params, i, values, tin);
      const sel = combobox({ id: "flt-" + p.name, label: p.label, options: s.options || [], value: values[p.name] || "", anyLabel: p.required ? "" : "Any", disabled: !!wait.length || s.loading,
        placeholder: s.loading ? "Loading choices…" : wait.length ? `Choose ${wait[0]} first` : p.required ? "Type to search…" : "Any — type to search", onPick: (v) => pick(i, v) });
      return h("div", { class: "form-row filter-row" }, h("label", { class: "field-label", for: "flt-" + p.name }, p.label, p.required ? h("span", { class: "req", title: "Required" }, " *") : null), sel,
        s.error ? h("div", { class: "field-error", role: "alert" }, s.error, " ", h("button", { class: "btn small", type: "button", onclick: () => load(i) }, "Retry")) : null,
        s.truncated ? note("Showing the first 500 choices.") : null);
    }));
  }
  async function reload() { values = Object.fromEntries(params.filter((p) => p.default).map((p) => [p.name, p.default])); params.forEach((_, i) => (state[i] = { options: null, loading: false, error: "" })); draw(); for (let i = 0; i < params.length; i++) if (!waitingOn(params, i, values, tin).length) await load(i); queueMicrotask(() => onChange && onChange({ ...values })); }
  draw();
  reload();
  return { el, values: () => ({ ...values }), reload, setTin(t) { tin = t; reload(); } };
}
