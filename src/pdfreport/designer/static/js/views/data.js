// Data: read-only explorer for the source tables.
import { h, fill } from "../ui/dom.js";
import { combobox } from "../ui/combobox.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { skel, errorState, emptyState, spinner } from "../ui/kit.js";
import { post } from "../core/api.js";
import { app } from "../core/data.js";
import { href } from "../core/router.js";
import { count, bytes, plural } from "../core/format.js";
import { gridView, typeClass } from "./data-grid.js";
import { liveTemplates } from "../core/data.js";
import { savedQueries } from "./data-queries.js";
import { templateQueries } from "./data-template.js";

export function mount(el, ctx) {
  ctx.setCrumbs([{ label: "Data" }]);
  let tables = null, source = "report", acct = null, acctDb = "", acctOpen = new Set(), schemaName = "", sel = ctx.params.table || "", filter = "", limit = 50, tab = "sample", sample = null, token = 0, gone = false, sampleErr = null;
  const list = h("nav", { class: "tbl-list", "aria-label": "Source tables" }), detail = h("section", { class: "tbl-detail" });
  const refreshBtn = h("button", { class: "btn", onclick: refresh }, icon("refresh", 16), "Refresh data cache");
  let scope = ctx.params.template || "", tin = "", mode = ctx.params.table ? "tables" : scope ? "template" : "tables";
  const shared = { listEl: list, detailEl: detail, filter: () => filter, scope: () => scope, tin: () => tin, values: () => ({}), filters: () => shared.filterDefs || [], filterDefs: [],
    openTable: (n) => { source = "report"; setMode("tables"); openTable(n); }, saveAs: (sql, name) => { setMode("saved"); saved.fresh(sql, name); } };
  const saved = savedQueries(shared), inTpl = templateQueries(shared);
  const providers = () => ((app.data && app.data.providers) || []);
  const scopeSel = h("select", { "aria-label": "Template", onchange: (e) => { scope = e.target.value; ctx.go ? 0 : 0; if (scope && mode !== "saved") setMode("template"); else if (!scope && mode === "template") setMode("tables"); else setMode(mode); } },
    h("option", { value: "" }, "All data (no template)"), ...liveTemplates(app.data).map((t) => h("option", { value: t.name, selected: t.name === scope }, t.title || t.name)));
  const provSel = h("div", { class: "ds-prov" });
  const pickTin = (v) => { if (!v || v === tin) return; tin = v; fillSelects(); if (mode === "template") inTpl.reload().then(() => setMode(mode)); };
  function fillSelects() {
    scopeSel.replaceChildren(h("option", { value: "" }, "All data (no template)"), ...liveTemplates(app.data).map((t) => h("option", { value: t.name, selected: t.name === scope }, t.title || t.name)));
    if (!tin && providers()[0]) tin = providers()[0].tin;
    provSel.replaceChildren(combobox({ id: "ds-prov", label: "Sample provider", options: providers().map((p) => ({ value: p.tin, label: p.name || p.tin })), value: tin, placeholder: "Type a provider name or TIN", onPick: pickTin }));
  }
  fillSelects(); app.load().then(() => { if (!gone) fillSelects(); }).catch(() => {});
  const tabs = h("div", { class: "seg tabs3", role: "tablist", "aria-label": "Data views" });
  function setMode(m) {
    mode = m; token++;
    tabs.replaceChildren(...[["tables", "Tables", "table"], ["saved", "Queries", "edit"], ["template", "Template", "layers"]].map(([k, t, ico]) => h("button", { role: "tab", type: "button", title: { tables: "Source tables", saved: "Saved queries", template: "Queries in the chosen template" }[k], "aria-selected": String(mode === k), class: mode === k ? "on" : "", onclick: () => setMode(k) }, icon(ico, 14), h("span", {}, t))));
    if (mode === "tables") { drawList(); drawDetail(); }
    else if (mode === "saved") { saved.drawList(filter); saved.drawDetail(); }
    else { inTpl.reload().then(() => { inTpl.drawList(filter); inTpl.drawDetail(); }); }
  }
  const redrawList = () => (mode === "tables" ? drawList() : mode === "saved" ? saved.drawList(filter) : inTpl.drawList(filter));
  el.append(h("div", { class: "screen wide view-enter" }, h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Data sources"), h("p", {}, "Browse the source tables, build and check queries, and bind them to a template's pages. Snowflake is only ever read.")),
    h("div", { class: "actions" }, refreshBtn)), h("div", { class: "data-layout" }, h("aside", { class: "card tbl-side" },
      h("div", { class: "tbl-search ds-scope" }, h("label", { class: "field-label" }, "Template"), scopeSel, h("label", { class: "field-label" }, "Sample provider"), provSel, tabs,
        h("div", { class: "input-icon" }, icon("search", 16), h("input", { type: "search", placeholder: "Search", "aria-label": "Search", autocomplete: "off", oninput: (e) => { filter = e.target.value; redrawList(); } }))), list), detail)));

  async function loadTables() {
    fill(list, ...[0, 1, 2, 3, 4, 5].map(() => h("div", { style: { padding: "10px 16px" } }, skel("70%", 13), skel("40%", 10, { marginTop: 6 }))));
    try { const r = await post("/api/tables"); tables = r.tables; schemaName = r.schema; }
    catch (e) { fill(list, errorState(e, loadTables, "Could not list tables")); return detail.replaceChildren(); }
    if (gone) return;
    if (mode !== "tables") return;
    drawList();
    if (sel && tables.some((t) => t.name === sel)) openTable(sel, true); else drawDetail();
  }
  const sourceBar = () => h("div", { class: "seg src-toggle", role: "group", "aria-label": "Which tables" }, ...[["report", "This report's data"], ["account", "Whole account"]].map(([k, t]) => h("button", { type: "button", class: source === k ? "on" : "", "aria-pressed": String(source === k), onclick: () => setSource(k) }, t)));
  async function setSource(k) {
    source = k; sel = ""; sample = null; token++;
    if (k === "account" && !acct) { fill(list, sourceBar(), h("div", { class: "grid-loading" }, spinner(), "Listing every table in the account")); try { const r = await post("/api/account/tables"); acct = r.tables; acctDb = r.database; } catch (e) { source = "report"; fill(list, sourceBar(), errorState(e, () => setSource("account"), "Could not list the account's tables")); return; } }
    drawList(); drawDetail();
  }
  function drawAccount() {
    const f = filter.toLowerCase(), hit = (t) => !f || (t.fqn + " " + t.comment).toLowerCase().includes(f);
    const byDb = new Map();
    for (const t of acct) { if (!hit(t)) continue; if (!byDb.has(t.db)) byDb.set(t.db, new Map()); const m = byDb.get(t.db); if (!m.has(t.schema)) m.set(t.schema, []); m.get(t.schema).push(t); }
    const total = [...byDb.values()].reduce((n, m) => n + [...m.values()].reduce((a, l) => a + l.length, 0), 0);
    const flip = (key) => { acctOpen.has(key) ? acctOpen.delete(key) : acctOpen.add(key); drawList(); };
    const rows = [];
    for (const [db, schemas] of byDb) {
      const dbKey = "d:" + db, dbOpen = f ? true : acctOpen.has(dbKey), count = [...schemas.values()].reduce((a, l) => a + l.length, 0);
      rows.push(h("button", { type: "button", class: "tree-db", "aria-expanded": String(dbOpen), onclick: () => flip(dbKey) }, icon(dbOpen ? "minus" : "plus", 12), icon("database", 14), h("span", { class: "trunc" }, db), db === acctDb ? h("span", { class: "badge ok" }, "this app") : null, h("span", { class: "muted small num" }, String(count))));
      if (!dbOpen) continue;
      for (const [schema, list2] of schemas) {
        const key = "s:" + db + "." + schema, open = f ? true : acctOpen.has(key);
        rows.push(h("button", { type: "button", class: "tree-schema", "aria-expanded": String(open), onclick: () => flip(key) }, icon(open ? "minus" : "plus", 12), h("span", { class: "trunc" }, schema), h("span", { class: "muted small num" }, String(list2.length))));
        if (open) for (const t of list2) rows.push(h("button", { type: "button", class: "tbl-item tree-table", "aria-current": t.fqn === sel ? "true" : null, onclick: () => openTable(t.fqn) },
          h("span", { class: "tbl-name trunc" }, h("span", { class: "badge " + (t.type === "VIEW" ? "info" : "outline") }, t.type === "VIEW" ? "view" : "table"), " " + t.name),
          h("span", { class: "tbl-meta muted small num" }, t.rows == null ? "" : plural(t.rows, "row"))));
      }
    }
    fill(list, sourceBar(), h("div", { class: "tbl-schema muted small" }, icon("database", 14), `${plural(byDb.size, "database")}, ${plural(total, "table")} and views`), ...(rows.length ? rows : [h("div", { class: "empty" }, "No table matches.")]));
  }
  function drawList() {
    if (source === "account") return acct ? drawAccount() : undefined;
    if (!tables) return;
    const items = tables.filter((t) => t.name.toLowerCase().includes(filter.toLowerCase()));
    fill(list, sourceBar(), h("div", { class: "tbl-schema muted small" }, icon("database", 14), `${schemaName}, ${plural(tables.length, "table")}`),
      ...(items.length ? items.map((t) => h("a", { class: "tbl-item", href: href("data", t.name), "aria-current": t.name === sel ? "true" : null }, h("span", { class: "tbl-name trunc" }, t.name),
        h("span", { class: "tbl-meta muted num" }, `${plural(t.rows, "row")}, ${bytes(t.bytes)}`))) : [h("div", { class: "empty" }, "No table matches.")]));
  }
  async function openTable(name, silent) {
    sel = name; const mine = ++token; sample = null; sampleErr = null; drawList(); drawDetail();
    try { const r = source === "account" ? await post("/api/account/table", { fqn: name, limit }) : await post("/api/table", { name, limit }); if (mine !== token || gone) return; sample = r; }
    catch (e) { if (mine !== token || gone) return; sampleErr = e; }
    drawDetail();
  }
  function drawDetail() {
    const t = source === "account" ? (acct && acct.find((x) => x.fqn === sel)) : (tables && tables.find((x) => x.name === sel));
    if (!sel || !t) return fill(detail, h("div", { class: "card" }, emptyState({ ico: "table", title: "Choose a table", body: "Pick a table on the left to see its columns and a sample of its rows." })));
    const body = sampleErr ? errorState(sampleErr, () => openTable(sel), "Could not read this table") : !sample ? h("div", { class: "grid-loading" }, spinner(), "Reading sample rows") : tab === "columns" ? columns(sample) : gridView(sample, ctx);
    fill(detail, h("div", { class: "card tbl-card" }, h("div", { class: "tbl-head" }, h("div", { class: "grow", style: { minWidth: 0 } }, h("h2", { class: "mono trunc" }, t.name),
      h("div", { class: "muted small" }, (source === "account" ? `${t.fqn} · ${t.type.toLowerCase()} · ` : "") + `${t.rows == null ? "rows unknown" : plural(t.rows, "row")}${t.bytes == null ? "" : ", " + bytes(t.bytes)}${t.comment ? ", " + t.comment : ""}`)),
      h("div", { class: "seg", role: "tablist", "aria-label": "View" }, ...[["sample", "Sample rows"], ["columns", "Columns"]].map(([k, l]) => h("button", { role: "tab", "aria-selected": String(tab === k), class: tab === k ? "on" : "", onclick: () => { tab = k; drawDetail(); } }, l))),
      h("button", { class: "btn small", onclick: () => shared.saveAs(`SELECT *\nFROM ${source === "account" ? (t.db === acctDb ? "{db_name}" : t.db) + "." + t.schema : "{db_name}." + schemaName}.${t.name}`, t.name.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 50)) }, icon("data", 14), "Build a query"),
      h("label", { class: "sel" }, h("span", { class: "sr-only" }, "Rows to read"), h("select", { "aria-label": "Rows to read", onchange: (e) => { limit = +e.target.value; openTable(sel); } }, ...[25, 50, 100, 200].map((n) => h("option", { value: n, selected: n === limit }, `${n} rows`))))), body));
  }
  const columns = (s) => h("div", { class: "col-list" }, h("table", { class: "ttable" }, h("thead", {}, h("tr", {}, h("th", {}, "#"), h("th", {}, "Column"), h("th", {}, "Type"))),
    h("tbody", {}, ...s.columns.map((c, i) => h("tr", {}, h("td", { class: "num muted" }, String(i + 1)), h("td", { class: "mono" }, c.name), h("td", {}, h("span", { class: "badge " + typeClass(c.type) }, c.type)))))));
  async function refresh() {
    refreshBtn.disabled = true;
    try { await post("/api/refresh"); acct = null; toast("Data cache refreshed."); await app.load(true).catch(() => {}); await loadTables(); if (source === "account") await setSource("account"); } catch (e) { toast(e.message, "error"); } finally { refreshBtn.disabled = false; }
  }
  setMode(mode);
  loadTables();
  return { unmount() { gone = true; }, update(route) { const n = route.params.table; if (n && tables && n !== sel) openTable(n); else if (!n) { sel = ""; drawList(); drawDetail(); } } };
}
