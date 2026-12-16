// Data > Saved queries: write or build a query, check it against Snowflake, describe its columns, keep it, and apply it to a template.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { spinner, emptyState } from "../ui/kit.js";
import { post } from "../core/api.js";
import { queryBuilder } from "../panels/querybuilder.js";
import { applyDialog } from "./data-template.js";

const ROLES = [["dimension", "Dimension (a label)"], ["measure", "Measure (a number)"], ["time_dimension", "Date or time"], ["identifier", "Identifier"]];
export const slug = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").replace(/^([^a-z])/, "q_$1").slice(0, 60);
export const holders = (sql) => { const o = []; for (const m of String(sql || "").matchAll(/\{([a-z_][a-z0-9_]*)\}/gi)) { const n = m[1].toLowerCase(); if (n !== "db_name" && !o.includes(n)) o.push(n); } return o; };

export function savedQueries(shared) {
  let items = null, values = [], sel = null, q = null, result = null, busy = false, dirty = false;
  const listEl = shared.listEl, detailEl = shared.detailEl;

  async function load() {
    try { const r = await post("/api/queries"); items = r.queries; values = r.values; } catch (e) { items = []; shared.error = e.message; }
  }
  const blank = (sql = "", name = "") => ({ name, title: name.replace(/_/g, " "), note: "", sql, samples: {}, fields: [], isNew: true });

  function drawList(filter = "") {
    if (!items) { fill(listEl, h("div", { class: "grid-loading" }, spinner(), "Loading saved queries")); return load().then(() => drawList(filter)); }
    const shown = items.filter((x) => (x.name + " " + x.title + " " + x.tables.join(" ")).toLowerCase().includes(filter.toLowerCase()));
    fill(listEl, h("div", { class: "tbl-schema muted small" }, h("button", { class: "btn small primary", onclick: () => open(blank()) }, icon("plus", 14), "New query"), ` ${items.length} saved`),
      ...(shown.length ? shown.map((x) => h("button", { type: "button", class: "tbl-item", "aria-current": sel === x.name ? "true" : null, onclick: () => open({ ...x, samples: { ...x.samples }, fields: x.fields.map((f) => ({ ...f })) }) },
        h("span", { class: "tbl-name trunc" }, x.title), h("span", { class: "tbl-meta muted small trunc" }, x.tables.map((t) => t.split(".").pop()).join(", ") || x.name)))
        : [h("div", { class: "empty" }, items.length ? "No saved query matches." : "No saved queries yet. Start one with New query, or from a table.")]));
  }
  function open(x) { q = x; sel = x.isNew ? null : x.name; result = null; dirty = !!x.isNew; drawList(shared.filter()); drawDetail(); if (x.sql.trim()) check(true); }
  function clear() { sel = null; q = null; drawList(shared.filter()); drawDetail(); }

  async function check(quiet) {
    if (busy) return; busy = true; drawDetail();
    try { result = await post("/api/queries/check", { sql: q.sql, tin: shared.tin(), values: q.samples }); if (!q.fields.length || result.columns) syncFields(); }
    catch (e) { result = { error: e.message, checks: [] }; if (!quiet) toast(e.message, "error"); }
    busy = false; drawDetail();
  }
  function syncFields() {
    if (!result || !result.columns) return;
    q.fields = result.columns.map((c) => q.fields.find((f) => f.name === c) || { name: c, label: c.replace(/_/g, " ").toLowerCase().replace(/^./, (m) => m.toUpperCase()), description: "", role: "dimension" });
  }
  async function save() {
    try {
      const r = await post("/api/queries/save", { name: q.name || slug(q.title), title: q.title, note: q.note, sql: q.sql, samples: q.samples, fields: q.fields });
      toast("Saved " + r.query.title + "."); items = null; q = { ...r.query, isNew: false }; sel = q.name; dirty = false; await load(); drawList(shared.filter()); drawDetail();
    } catch (e) { toast(e.message, "error"); }
  }
  async function remove() {
    if (!window.confirm(`Delete the saved query "${q.title}"? Templates that already use its SQL keep it.`)) return;
    try { await post("/api/queries/delete", { name: q.name }); toast("Deleted."); items = null; await load(); clear(); } catch (e) { toast(e.message, "error"); }
  }
  async function build() {
    const sql = await queryBuilder({ tin: shared.tin(), values: q.samples, filters: shared.filters(), sql: q.sql });
    if (sql) { q.sql = sql; dirty = true; result = null; drawDetail(); check(true); }
  }

  function drawDetail() {
    if (!q) return fill(detailEl, h("div", { class: "card" }, emptyState({ ico: "data", title: "Saved queries", body: "Write or build a query, check it, describe its columns and apply it to any template row. Pick one on the left, or start a new one." })));
    const names = holders(q.sql);
    const sync = () => { const has = !!q.sql.trim(); checkBtn.disabled = busy || !has; useBtn.disabled = !has; saveBtn.disabled = !has || !(q.title || "").trim() || !dirty; };
    const checkBtn = h("button", { class: "btn", onclick: () => check(false) }, icon("play", 16), "Check"),
      saveBtn = h("button", { class: "btn primary", onclick: save }, icon("save", 16), "Save"),
      useBtn = h("button", { class: "btn primary", onclick: () => applyDialog({ sql: q.sql, name: q.title, template: shared.scope() }) }, icon("external", 16), "Use in a template…");
    const sql = h("textarea", { class: "code qd-sql", rows: 9, spellcheck: false, "aria-label": "SQL", oninput: (e) => { q.sql = e.target.value; dirty = true; hint.replaceChildren(...holderChips()); sync(); } }, q.sql);
    const hint = h("div", { class: "qd-holders" });
    const holderChips = () => { const ns = holders(q.sql); return ns.length ? [h("span", { class: "muted small" }, "Uses: "), ...ns.map((n) => h("code", { class: values.includes(n) ? "chip ok" : "chip bad", title: values.includes(n) ? "run value or filter" : "not a run value or filter yet" }, "{" + n + "}"))] : [h("span", { class: "muted small" }, "No {values} used: the same rows for every provider.")]; };
    hint.replaceChildren(...holderChips());
    const sampleInputs = names.filter((n) => values.includes(n)).map((n) => h("label", { class: "qd-sample" }, h("span", { class: "mono small" }, n),
      h("input", { type: "text", value: q.samples[n] ?? (n === "temp_prov_tin" ? shared.tin() : ""), placeholder: n === "temp_prov_tin" ? "uses the provider chosen on the left" : "sample value", oninput: (e) => { q.samples[n] = e.target.value; } })));
    const checks = result && result.checks ? h("ul", { class: "qd-checks" }, ...result.checks.map((c) => h("li", { class: c.ok ? "ok" : "bad" }, icon(c.ok ? "check" : "alert", 14), h("span", {}, c.check + (c.detail ? ": " + c.detail : ""))))) : null;
    const rows = result && result.columns ? h("div", { class: "table-wrap" }, h("table", { class: "ttable" }, h("thead", {}, h("tr", {}, ...result.columns.map((c) => h("th", {}, c)))),
      h("tbody", {}, ...result.rows.map((r) => h("tr", {}, ...r.map((v) => h("td", {}, v == null ? "" : String(v)))))))) : null;
    const fields = q.fields.length ? h("table", { class: "ttable qd-fields" }, h("thead", {}, h("tr", {}, ...["Column", "Label", "Meaning", "Description"].map((x) => h("th", {}, x)))),
      h("tbody", {}, ...q.fields.map((f) => h("tr", {}, h("td", { class: "mono" }, f.name), h("td", {}, h("input", { type: "text", value: f.label, "aria-label": "Label of " + f.name, oninput: (e) => { f.label = e.target.value; dirty = true; sync(); } })),
        h("td", {}, h("select", { "aria-label": "Meaning of " + f.name, onchange: (e) => { f.role = e.target.value; dirty = true; sync(); } }, ...ROLES.map(([v, t]) => h("option", { value: v, selected: f.role === v }, t)))),
        h("td", {}, h("input", { type: "text", value: f.description, "aria-label": "Description of " + f.name, oninput: (e) => { f.description = e.target.value; dirty = true; sync(); } })))))) : null;
    const sec = (ico, title, help, ...kids) => h("section", { class: "qd-sec" }, h("div", { class: "qd-sec-head" }, h("span", { class: "qd-ico" }, icon(ico, 16)), h("div", {}, h("h3", {}, title), help ? h("p", {}, help) : null)), ...kids);
    fill(detailEl, h("div", { class: "card qd" },
      h("div", { class: "qd-head" }, h("div", { class: "grow" }, h("input", { class: "qd-title", type: "text", value: q.title, placeholder: "Name this query", "aria-label": "Title", oninput: (e) => { q.title = e.target.value; dirty = true; if (q.isNew) q.name = slug(e.target.value); sync(); } }),
        h("div", { class: "muted small" }, q.isNew ? "Will be saved as " + (q.name || "…") : "Saved as " + q.name + (q.updated ? ", last saved " + q.updated.slice(0, 16).replace("T", " ") : ""))),
        h("div", { class: "qd-actions" }, h("button", { class: "btn", onclick: build }, icon("data", 16), "Query builder"), checkBtn, saveBtn)),
      sec("edit", "Query", "Read-only SQL. Write {values} where a run value or template filter belongs.", sql, hint),
      sampleInputs.length ? sec("filter", "Sample values", "Used only for the check and the preview below.", h("div", { class: "qd-samples" }, ...sampleInputs)) : null,
      checks || rows ? sec("check", "Check", busy ? "Checking…" : null, checks, result && result.error ? h("div", { class: "field-error", role: "alert" }, result.error) : null, rows ? h("div", { class: "qd-rows" }, rows) : null) : (busy ? h("div", { class: "muted" }, spinner(), " Checking…") : null),
      fields ? sec("list", "What the columns mean", "Labels and meanings travel with the query.", fields) : null,
      sec("file", "Notes", null, h("textarea", { rows: 2, "aria-label": "Notes", placeholder: "Anything the next person should know", oninput: (e) => { q.note = e.target.value; dirty = true; sync(); } }, q.note)),
      h("div", { class: "qd-bar" }, h("span", { class: "grow" }), q.isNew ? null : h("button", { class: "btn danger small", onclick: remove }, icon("trash", 14), "Delete"), useBtn)));
    sync();
  }
  return { drawList, drawDetail, open, blank, fresh: (sql, name) => { items = items || []; open(blank(sql, name)); }, reload: async () => { items = null; await load(); } };
}
