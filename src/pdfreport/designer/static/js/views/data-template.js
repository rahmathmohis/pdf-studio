// Data > a template's queries, and the dialog that applies a query to one of its rows (the template binder).
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { modal } from "../ui/dialog.js";
import { spinner, emptyState } from "../ui/kit.js";
import { post } from "../core/api.js";
import { app, liveTemplates } from "../core/data.js";
import { href, withQuery } from "../core/router.js";
import { queryBuilder } from "../panels/querybuilder.js";

const short = (t) => String(t).split(".").pop();
const studioLink = (q, tpl) => withQuery(href("studio", q.sub_area), { report: tpl });
const label = (q) => `Page ${q.page} · row ${q.row} · ${q.type}`;
const holders = (sql) => { const o = []; for (const m of String(sql || "").matchAll(/\{([a-z_][a-z0-9_]*)\}/gi)) { const n = m[1].toLowerCase(); if (n !== "db_name" && !o.includes(n)) o.push(n); } return o; };

export function templateQueries(shared) {
  let data = null, sel = null, tpl = "", err = null;
  const listEl = shared.listEl, detailEl = shared.detailEl;

  async function load() {
    tpl = shared.scope(); data = null; err = null;
    if (!tpl) return;
    try { data = await post("/api/template/queries", { name: tpl, values: { temp_prov_tin: shared.tin(), ...shared.values() } }); shared.filterDefs = data.filters; } catch (e) { err = e; }
  }
  async function drawList(filter = "") {
    if (!shared.scope()) return fill(listEl, h("div", { class: "empty" }, "Choose a template above to see every query it runs."));
    if (!data || tpl !== shared.scope()) { fill(listEl, h("div", { class: "grid-loading" }, spinner(), "Reading the template")); await load(); }
    if (err) return fill(listEl, h("div", { class: "empty" }, err.message));
    const f = filter.toLowerCase(), qs = data.queries.filter((x) => (x.sql + " " + label(x)).toLowerCase().includes(f));
    const tables = [...new Set(data.queries.flatMap((x) => x.tables))].sort();
    fill(listEl, h("div", { class: "tbl-schema muted small" }, `${data.queries.length} queries, ${tables.length} tables`),
      ...qs.map((x, i) => h("button", { type: "button", class: "tbl-item", "aria-current": sel === x.id ? "true" : null, onclick: () => { sel = x.id; drawList(shared.filter()); drawDetail(); } },
        h("span", { class: "tbl-name trunc" }, label(x)), h("span", { class: "tbl-meta muted small trunc" }, x.tables.map(short).join(", ") || "no table"))),
      tables.length ? h("div", { class: "tbl-schema muted small", style: { marginTop: "8px" } }, "Tables this template reads") : null,
      ...tables.map((t) => h("button", { type: "button", class: "tbl-item", onclick: () => shared.openTable(short(t)) }, h("span", { class: "tbl-name mono trunc" }, short(t)),
        h("span", { class: "tbl-meta muted small" }, data.queries.filter((x) => x.tables.includes(t)).length + " quer" + (data.queries.filter((x) => x.tables.includes(t)).length === 1 ? "y" : "ies")))));
  }
  function drawDetail() {
    if (!data) return fill(detailEl, h("div", { class: "card" }, emptyState({ ico: "data", title: "Queries in a template", body: "Pick a template in the left column. Every query its pages run is listed here, with the run values filled in." })));
    const x = data.queries.find((y) => y.id === sel);
    if (!x) return fill(detailEl, h("div", { class: "card" }, emptyState({ ico: "list", title: data.title, body: `${data.queries.length} queries. Pick one to read it, build it again with the query builder, or save it for reuse.` })));
    let filled = true;
    const pre = h("pre", { class: "sql qt-sql" }, x.filled);
    const toggle = h("div", { class: "seg", role: "group", "aria-label": "Show" }, ...[["With values", true], ["As stored", false]].map(([t, v]) => h("button", { type: "button", class: v ? "on" : "", onclick: (e) => { filled = v; pre.textContent = v ? x.filled : x.sql; toggle.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === e.currentTarget)); } }, t)));
    const filters = new Set((data.filters || []).map((p) => p.name));
    fill(detailEl, h("div", { class: "card qd" }, h("div", { class: "qd-head" }, h("div", { class: "grow" }, h("h2", {}, label(x)), h("div", { class: "muted small" }, `${data.title} · page part ${x.sub_area} · ${x.per ? "per " + x.per : ""}`)),
      h("div", { class: "qd-actions" }, h("a", { class: "btn", href: studioLink(x, tpl) }, icon("studio", 16), "Open in Studio"),
        h("button", { class: "btn", onclick: async () => { await navigator.clipboard.writeText(filled ? x.filled : x.sql); toast("SQL copied."); } }, icon("copy", 16), "Copy"))),
      h("div", { class: "qd-holders" }, ...(x.tables.length ? x.tables.map((t) => h("button", { class: "chip", type: "button", onclick: () => shared.openTable(short(t)) }, icon("table", 12), short(t))) : [h("span", { class: "muted small" }, "Reads no table")]),
        ...x.placeholders.map((n) => h("code", { class: "chip " + (filters.has(n) ? "info" : "ok"), title: filters.has(n) ? "filter of this template" : "run value" }, "{" + n + "}"))),
      toggle, pre,
      h("div", { class: "qd-bar" }, h("span", { class: "grow" }),
        h("button", { class: "btn", onclick: () => shared.saveAs(x.sql, "from_" + x.sub_area.toLowerCase()) }, icon("save", 16), "Save as a query"),
        h("button", { class: "btn primary", onclick: async () => { const sql = await queryBuilder({ tin: shared.tin(), values: shared.values(), filters: data.filters || [], sql: x.sql }); if (sql && sql !== x.sql) await applyTo(x, sql); } }, icon("data", 16), "Edit in query builder"))));
  }
  async function applyTo(x, sql) {
    try { await post("/api/queries/apply", { sub_area: x.sub_area, row: { page: x.page, frame: x.frame, row: x.row }, sql }); toast("Saved as a draft of " + x.sub_area + ". Open it in Studio to review and publish."); data = null; await drawList(shared.filter()); drawDetail(); }
    catch (e) { toast(e.message, "error"); }
  }
  return { drawList, drawDetail, reload: async () => { data = null; await load(); } };
}

/** The binder: choose a template and one of its query rows, map any {value} the template does not have, apply. */
export function applyDialog({ sql, name, template = "" }) {
  const templates = liveTemplates(app.data);
  return modal((close) => {
    let tpl = template && templates.some((t) => t.name === template) ? template : "", info = null, pick = null, map = {};
    const rowsEl = h("div", { class: "bind-rows", role: "radiogroup", "aria-label": "Rows of the template" }), mapEl = h("div", { class: "bind-map" }), prev = h("pre", { class: "sql bind-sql" }), err = h("div", { class: "field-error", role: "alert" });
    const okBtn = h("button", { class: "btn primary", disabled: true, onclick: apply }, icon("check", 16), "Apply and open in Studio");
    const known = () => new Set(["db_name", "temp_prov_tin", "temp_prov_nm", "temp_cntrct_id", "temp_cntrct_nm", "msrmnt_prd_strt_dt", "cntrct_seq_nbr", "epsd_infrmtnl_ind", ...((info && info.filters) || []).map((p) => p.name)]);
    const mapped = () => String(sql).replace(/\{([a-z_][a-z0-9_]*)\}/gi, (m, n) => (map[n.toLowerCase()] ? "{" + map[n.toLowerCase()] + "}" : m));
    function drawMap() {
      const need = holders(sql).filter((n) => !known().has(n));
      mapEl.replaceChildren(...(need.length ? [h("div", { class: "field-label" }, "This template does not have these values. Map each one to a value it has:"),
        ...need.map((n) => h("label", { class: "qd-sample" }, h("code", {}, "{" + n + "}"), h("select", { "aria-label": "Map " + n, onchange: (e) => { map[n] = e.target.value; drawMap(); } },
          h("option", { value: "" }, "Leave as it is (will be flagged)"), ...[...known()].filter((k) => k !== "db_name").map((k) => h("option", { value: k, selected: map[n] === k }, k)))))] : []));
      prev.textContent = mapped(); okBtn.disabled = !pick;
    }
    async function loadTpl() {
      info = null; pick = null; map = {}; err.textContent = "";
      if (!tpl) { rowsEl.replaceChildren(h("p", { class: "muted" }, "Choose a template.")); return drawMap(); }
      rowsEl.replaceChildren(h("p", { class: "muted" }, spinner(), " Reading the template…"));
      try { info = await post("/api/template/queries", { name: tpl }); } catch (e) { rowsEl.replaceChildren(h("p", { class: "field-error" }, e.message)); return; }
      rowsEl.replaceChildren(...info.queries.map((x) => h("label", { class: "bind-row" }, h("input", { type: "radio", name: "bindrow", onchange: () => { pick = x; drawMap(); } }),
        h("span", {}, h("b", {}, label(x)), h("span", { class: "muted small" }, " · " + x.sub_area.replace(/^PDF_/, "").toLowerCase() + " · "), h("span", { class: "muted small trunc" }, x.sql.replace(/\s+/g, " ").slice(0, 90))))));
      drawMap();
    }
    async function apply() {
      okBtn.disabled = true; err.textContent = "";
      try { await post("/api/queries/apply", { sub_area: pick.sub_area, row: { page: pick.page, frame: pick.frame, row: pick.row }, sql: mapped() }); close(true); location.hash = studioLink(pick, tpl); }
      catch (e) { err.textContent = e.message; okBtn.disabled = false; }
    }
    queueMicrotask(loadTpl);
    return { title: "Use in a template", icon: "external", wide: true,
      body: h("div", { class: "bind" }, h("p", { class: "muted" }, `Put "${name || "this query"}" into one of a template's rows. It replaces that row's query as a draft; nothing is published until you do it in Studio.`),
        h("label", { class: "field-label" }, "Template"), h("select", { "aria-label": "Template", onchange: (e) => { tpl = e.target.value; loadTpl(); } }, h("option", { value: "" }, "Choose a template…"), ...templates.map((t) => h("option", { value: t.name, selected: t.name === tpl }, t.title || t.name))),
        h("label", { class: "field-label" }, "Which row's query to replace"), rowsEl, mapEl, h("div", { class: "field-label" }, "The query that will be written"), prev, err),
      actions: [h("button", { class: "btn", onclick: () => close() }, "Cancel"), okBtn] };
  }).done;
}
