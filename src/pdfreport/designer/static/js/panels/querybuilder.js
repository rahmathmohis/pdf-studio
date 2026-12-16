// Query builder: choose a source table, its columns, which rows to keep, and see the real rows before using the query.
import { h } from "../ui/dom.js";
import { modal } from "../ui/dialog.js";
import { icon } from "../ui/icons.js";
import { post } from "../core/api.js";
import { buildSql, quickConditions, OPS, AGGS, RUN_VALUES } from "./querysql.js";

let tablesCache = null;

/**
 * queryBuilder({ tin, values, filters, sql }) -> Promise<string | undefined>
 * `filters` are the template's run filters ({name, label}) so a condition can use {report_month} and the like.
 */
export function queryBuilder({ tin = "", values = {}, filters = [], sql = "" } = {}) {
  const m = { schema: "", table: "", cols: [], where: [], order: { col: "", dir: "ASC" }, limit: "", hand: !!sql.trim() };
  let columns = [], samples = [], q = "", timer = null, runSeq = 0;
  const runValues = [...RUN_VALUES, ...filters.map((f) => [f.name, `the filter "${f.label}"`])];
  return modal((close) => {
    const tableList = h("div", { class: "qb-tables", role: "listbox", "aria-label": "Source tables" }), colList = h("div", { class: "qb-cols" }), whereBox = h("div", { class: "qb-where" }),
      out = h("textarea", { class: "code qb-sql", rows: 7, spellcheck: false, "aria-label": "The query", oninput: (e) => { m.hand = true; edited(); schedule(); } }, sql),
      note = h("div", { class: "field-help" }), preview = h("div", { class: "qb-preview", role: "region", "aria-label": "Rows this query returns" }), err = h("div", { class: "field-error", role: "alert" });
    const edited = () => { note.replaceChildren(m.hand ? h("span", {}, "You edited the query by hand. ", h("button", { type: "button", class: "btn small", onclick: () => { m.hand = false; regen(); } }, "Rebuild it from my choices")) : h("span", {}, "Built from your choices. You can edit it by hand.")); };
    function regen() { if (m.hand) return; try { out.value = buildSql(m); err.textContent = ""; } catch (e) { err.textContent = e.message; } edited(); refreshOrder(); schedule(); }
    function schedule() { clearTimeout(timer); timer = setTimeout(run, 500); }
    async function run() {
      const text = out.value.trim(), seq = ++runSeq;
      if (!text) return preview.replaceChildren(h("p", { class: "muted" }, "Choose a table and columns to see rows here."));
      preview.replaceChildren(h("p", { class: "muted" }, h("span", { class: "spinner" }), " Running…"));
      try {
        const r = await post("/api/query/run", { sql: text, tin, values, limit: 8 });
        if (seq !== runSeq) return;
        preview.replaceChildren(r.rows.length ? h("div", { class: "table-wrap" }, h("table", { class: "ttable" }, h("thead", {}, h("tr", {}, ...r.columns.map((c) => h("th", {}, c)))), h("tbody", {}, ...r.rows.map((row) => h("tr", {}, ...row.map((v) => h("td", {}, v == null ? "" : String(v)))))))) : h("p", { class: "muted" }, "The query ran and returned no rows. Check the conditions, or the provider chosen for the preview."));
      } catch (e) { if (seq === runSeq) preview.replaceChildren(h("div", { class: "field-error", role: "alert" }, e.message)); }
    }

    function drawTables(list) {
      const shown = list.filter((t) => !q || t.name.toLowerCase().includes(q.toLowerCase()));
      tableList.replaceChildren(...(shown.length ? shown.map((t) => h("button", { type: "button", role: "option", class: "qb-t" + (t.name === m.table ? " on" : ""), "aria-selected": String(t.name === m.table), onclick: () => pick(t.name, list) },
        h("span", { class: "trunc" }, t.name), h("span", { class: "muted small" }, Number(t.rows).toLocaleString() + " rows"))) : [h("p", { class: "muted" }, "No table matches.")]));
    }
    async function pick(name, list) {
      m.table = name; m.cols = []; m.where = []; m.order = { col: "", dir: "ASC" }; colList.replaceChildren(h("p", { class: "muted" }, "Loading columns…")); drawTables(list);
      try { const t = await post("/api/table", { name, limit: 3 }); columns = t.columns; samples = t.rows; m.schema = tablesCache.schema; m.hand = false; drawCols(); drawWhere(); regen(); }
      catch (e) { colList.replaceChildren(h("div", { class: "field-error" }, e.message)); }
    }
    const find = (n) => m.cols.find((c) => c.name === n);
    function drawCols() {
      colList.replaceChildren(h("div", { class: "qb-colbar" }, h("button", { type: "button", class: "btn small", onclick: () => { m.cols = columns.map((c) => ({ name: c.name, agg: "", alias: "" })); drawCols(); regen(); } }, "All"), h("button", { type: "button", class: "btn small", onclick: () => { m.cols = []; drawCols(); regen(); } }, "None")),
        ...columns.map((c, i) => { const on = find(c.name), sample = samples.map((r) => r[i]).find((v) => v != null);
          return h("div", { class: "qb-col" + (on ? " on" : "") },
            h("label", { class: "qb-colname" }, h("input", { type: "checkbox", checked: !!on, onchange: (e) => { if (e.target.checked) m.cols.push({ name: c.name, agg: "", alias: "" }); else m.cols = m.cols.filter((x) => x.name !== c.name); drawCols(); drawWhere(); regen(); } }),
              h("span", { class: "mono" }, c.name), h("span", { class: "muted small" }, String(c.type).toLowerCase()), h("span", { class: "qb-sample trunc", title: sample == null ? "" : String(sample) }, sample == null ? "" : String(sample))),
            on ? h("div", { class: "qb-colopts" }, h("select", { "aria-label": "How to use " + c.name, onchange: (e) => { on.agg = e.target.value; regen(); } }, ...AGGS.map(([v, t]) => h("option", { value: v, selected: v === on.agg }, t))),
              h("input", { type: "text", placeholder: "Name in the report (optional)", value: on.alias, "aria-label": "Name for " + c.name, oninput: (e) => { on.alias = e.target.value.trim(); regen(); } })) : null); }));
    }
    function drawWhere() {
      const colSel = (c, set) => h("select", { "aria-label": "Column", onchange: (e) => set(e.target.value) }, h("option", { value: "" }, "Column…"), ...columns.map((x) => h("option", { value: x.name, selected: x.name === c }, x.name)));
      const rows = m.where.map((w, i) => h("div", { class: "qb-cond" }, colSel(w.col, (v) => { w.col = v; regen(); }),
        h("select", { "aria-label": "Condition", onchange: (e) => { w.op = e.target.value; drawWhere(); regen(); } }, ...OPS.map(([v, t]) => h("option", { value: v, selected: v === w.op }, t))),
        w.op.startsWith("IS ") ? null : h("select", { "aria-label": "Compare with", onchange: (e) => { w.mode = e.target.value; w.value = w.mode === "run" ? runValues[0][0] : ""; drawWhere(); regen(); } }, ...[["text", "a text"], ["number", "a number"], ["run", "a run value"]].map(([v, t]) => h("option", { value: v, selected: v === w.mode }, t))),
        w.op.startsWith("IS ") ? null : w.mode === "run" ? h("select", { "aria-label": "Run value", onchange: (e) => { w.value = e.target.value; regen(); } }, ...runValues.map(([v, t]) => h("option", { value: v, selected: v === w.value }, t)))
          : h("input", { type: "text", value: w.value, "aria-label": "Value", placeholder: w.mode === "number" ? "0" : "text", oninput: (e) => { w.value = e.target.value; regen(); } }),
        h("button", { type: "button", class: "btn small ghost icon", "aria-label": "Remove condition", onclick: () => { m.where.splice(i, 1); drawWhere(); regen(); } }, icon("x", 14))));
      const quick = quickConditions(columns).filter((x) => !m.where.some((w) => w.col === x.c.col && w.value === x.c.value));
      whereBox.replaceChildren(...rows, h("div", { class: "qb-quick" }, ...quick.map((x) => h("button", { type: "button", class: "chip token", onclick: () => { m.where.push({ ...x.c }); drawWhere(); regen(); } }, icon("plus", 12), x.label)),
        h("button", { type: "button", class: "btn small", onclick: () => { m.where.push({ col: "", op: "=", mode: "text", value: "" }); drawWhere(); } }, icon("plus", 14), "Add a condition")));
    }
    const order = h("div", { class: "qb-order" }, h("select", { "aria-label": "Sort by", onchange: (e) => { m.order.col = e.target.value; regen(); } }, h("option", { value: "" }, "No sorting")), h("select", { "aria-label": "Direction", onchange: (e) => { m.order.dir = e.target.value; regen(); } }, h("option", { value: "ASC" }, "Lowest first"), h("option", { value: "DESC" }, "Highest first")),
      h("input", { type: "text", inputMode: "numeric", class: "tnum", placeholder: "Max rows", "aria-label": "Maximum rows", oninput: (e) => { m.limit = e.target.value.replace(/\D/g, ""); regen(); } }));
    const refreshOrder = () => { const sel = order.firstChild; sel.replaceChildren(h("option", { value: "" }, "No sorting"), ...m.cols.map((c) => h("option", { value: c.name, selected: c.name === m.order.col }, c.name))); };
    (async () => {
      try { tablesCache = tablesCache || await post("/api/tables"); drawTables(tablesCache.tables); search.oninput = (e) => { q = e.target.value; drawTables(tablesCache.tables); }; }
      catch (e) { tableList.replaceChildren(h("div", { class: "field-error" }, e.message)); }
    })();
    const search = h("input", { type: "search", placeholder: "Search tables", "aria-label": "Search source tables" });
    const body = h("div", { class: "qb" },
      h("div", { class: "qb-left" }, h("div", { class: "field-label" }, "1. Which table?"), search, tableList),
      h("div", { class: "qb-right" },
        h("div", { class: "field-label" }, "2. Which columns?"), colList,
        h("div", { class: "field-label" }, "3. Which rows?"), whereBox,
        h("div", { class: "field-label" }, "4. Sort and size"), order,
        h("div", { class: "field-label" }, "The query"), out, note, err,
        h("div", { class: "field-label" }, "Rows it returns", h("span", { class: "muted small" }, tin ? ` for TIN ${tin}` : "")), preview));
    edited(); if (sql.trim()) run(); else preview.replaceChildren(h("p", { class: "muted" }, "Choose a table and columns to see rows here."));
    return { title: "Build a query", icon: "data", wide: true, focus: () => search, body,
      actions: [h("button", { class: "btn", onclick: () => close() }, "Cancel"), h("button", { class: "btn primary", onclick: () => { if (!out.value.trim()) { err.textContent = "Choose a table and columns first."; return; } close(out.value.trim()); } }, icon("check", 16), "Use this query")] };
  }).done;
}
