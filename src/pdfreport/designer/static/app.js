"use strict";
// Designer page: forms built from the schema the server sends. All text goes in through textContent/value, never HTML.
const $ = (id) => document.getElementById(id);
const state = { overview: null, view: null, selected: null, row: null, ask: "", proposal: null };

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") el.className = v; else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v !== undefined && v !== null && v !== false) el[k] = v;
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined) el.append(kid);
  return el;
}

async function api(path, args = {}) {
  const res = await fetch(path, { method: "POST", headers: { "X-Designer": "1", "Content-Type": "application/json" }, body: JSON.stringify(args) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}
function say(text, kind = "") { const s = $("status"); s.textContent = text; s.className = kind; }
async function run(fn, doneText) {
  try { say("Working..."); const r = await fn(); if (doneText) say(doneText, "ok"); else say(""); return r; }
  catch (e) { say(e.message, "error"); }
}

// ---- sub-areas ------------------------------------------------------------------------------------------
async function loadOverview() {
  state.overview = await api("/api/overview");
  $("db").textContent = state.overview.database;
  const nav = $("areas"); nav.replaceChildren();
  for (const a of state.overview.sub_areas) {
    const drafts = Object.keys(a.codes).filter((c) => !["PST_ACTV", "NA", "PST_PREV"].includes(c));
    nav.append(h("div", { class: "area" + (state.view && state.view.sub_area === a.name ? " on" : ""), onclick: () => openArea(a.name) },
      a.name, drafts.length ? h("span", { class: "tag draft" }, "draft") : null));
  }
  if (state.overview.open && !state.view) { state.view = state.overview.open; renderAll(); }
}
async function openArea(name) {
  if (state.view && state.view.unsaved && !confirm("Unsaved edits in this draft will stay only in this session. Switch anyway?")) return;
  const v = await run(() => api("/api/open", { sub_area: name }), "");
  if (!v) return;
  state.view = v; state.selected = null; state.row = null; state.proposal = null;
  say(v.from_draft ? "Opened your saved draft." : "Opened the published version as a new draft.", "ok");
  const area = state.overview.sub_areas.find((a) => a.name === name);
  const sel = $("report"); sel.replaceChildren(...area.reports.map((r) => h("option", { value: r }, r)));
  renderAll(); loadOverview();
}

// ---- outline ----------------------------------------------------------------------------------------------
const num = (v) => (v === null || v === undefined ? "" : v);
function renderOutline() {
  const el = $("outline"); el.replaceChildren();
  const v = state.view; if (!v) return;
  el.append(assistantBox());
  el.append(h("div", { class: "actions" },
    h("button", { class: "small", onclick: () => addRow("layout") }, "+ Row"),
    h("button", { class: "small", disabled: !state.selected, onclick: () => op("duplicate_row", { id: state.selected }, true) }, "Duplicate"),
    h("button", { class: "small danger", disabled: !state.selected, onclick: () => op("delete_row", { id: state.selected }) }, "Delete")));
  if (v.problems.length) el.append(h("p", { class: "msg", style: "margin-left:0" }, `${v.problems.length} problem(s) to fix before publishing`));
  let group = null;
  for (const r of v.rows.filter((x) => x.table === "layout")) {
    const g = `Page ${r.page} / frame ${r.frame}`;
    if (g !== group) { el.append(h("div", { class: "group" }, g)); group = g; }
    el.append(h("div", { class: "row" + (r.id === state.selected ? " on" : "") + (r.problems.length ? " bad" : ""), onclick: () => select(r.id) },
      h("span", { class: "pos" }, num(r.order)), h("span", { class: "txt", title: r.label }, r.label)));
  }
  const charts = v.rows.filter((x) => x.table === "chart");
  if (charts.length) el.append(h("div", { class: "group" }, "Chart settings"));
  for (const r of charts) el.append(h("div", { class: "row" + (r.id === state.selected ? " on" : "") + (r.problems.length ? " bad" : ""), onclick: () => select(r.id) },
    h("span", { class: "pos" }, `p${r.page} f${r.frame} r${num(r.order)}`), h("span", { class: "txt", title: r.label }, r.label)));
}
const show = (v) => (v === null || v === undefined ? "(empty)" : typeof v === "string" ? v : JSON.stringify(v)).slice(0, 160);
function assistantBox() {
  const p = state.proposal;
  const box = h("details", { class: "assist", open: true }, h("summary", {}, "Assistant"));
  const input = h("textarea", { value: state.ask, placeholder: "Describe the change, e.g. \"make the Wave 2 table font size 9\"", onchange: (e) => { state.ask = e.target.value; } });
  box.append(input, h("div", { class: "actions" }, h("button", { class: "small primary", onclick: async () => {
    state.ask = input.value; const r = await run(() => api("/api/assist", { request: state.ask })); if (r) { state.proposal = r.proposal; renderOutline(); }
  } }, "Propose changes")));
  if (!p) return box;
  const card = h("div", { class: "proposal" });
  if (p.problems.length) card.append(h("div", { class: "msg", style: "margin-left:0" }, "Refused, nothing changed:"), ...p.problems.map((t) => h("div", { class: "msg", style: "margin-left:0" }, t)));
  for (const t of p.unsupported) card.append(h("div", {}, "Cannot do: " + t));
  for (const t of p.needs_input) card.append(h("div", {}, "Question: " + t));
  for (const c of p.changes) {
    card.append(h("div", { class: "group" }, `${c.change}: ${c.row}`));
    if (c.change === "added") for (const [k, v] of Object.entries(c.fields)) card.append(h("div", { class: "chg" }, `${k}: `, h("b", {}, show(v))));
    else if (c.change === "deleted") card.append(h("div", { class: "chg" }, c.summary));
    else for (const [k, v] of Object.entries(c.fields)) card.append(h("div", { class: "chg" }, `${k}: `, h("s", {}, show(v.from)), " → ", h("b", {}, show(v.to))));
  }
  card.append(h("div", { class: "hint" }, `${p.model}, prompt ${p.prompt}, ${p.tokens.input + p.tokens.output} tokens, ${p.seconds}s`));
  card.append(h("div", { class: "actions" },
    h("button", { class: "small primary", disabled: !p.ok, onclick: async () => {
      const r = await run(() => api("/api/assist/apply"), "Applied. Undo reverts the whole proposal."); if (r) { state.proposal = null; state.view = r; renderAll(); }
    } }, "Approve and apply"),
    h("button", { class: "small", onclick: async () => { await run(() => api("/api/assist/reject")); state.proposal = null; renderOutline(); } }, p.ok ? "Reject" : "Dismiss")));
  box.append(card);
  return box;
}
async function addRow(table) {
  const base = state.view.rows.find((r) => r.id === state.selected) || state.view.rows.find((r) => r.table === "layout");
  const order = Math.max(...state.view.rows.filter((r) => r.table === "layout" && r.page === base.page && r.frame === base.frame).map((r) => r.order)) + 1;
  const v = await op("add_row", { table, data: { PAGE_NMBR: base.page, FRM_NUM: base.frame, ROW_ORDR: order, CMPNT_TYPE: "empty_space", SPC_HGHT: 10, PAGE_SUB_AREA_NM: state.view.rows[0] && currentPageSub() } }, true);
  return v;
}
function currentPageSub() { return state.row && state.row.fields.PAGE_SUB_AREA_NM || ""; }
async function select(id) {
  state.selected = id;
  state.row = await run(() => api("/api/row", { id }));
  renderOutline(); renderForm();
}
async function op(name, args, selectNew = false) {
  const v = await run(() => api("/api/op", { op: name, args }));
  if (!v) return;
  state.view = v;
  if (name === "delete_row") { state.selected = null; state.row = null; }
  else if (selectNew && v.new_id) { state.selected = v.new_id; }
  if (state.selected) state.row = await run(() => api("/api/row", { id: state.selected }));
  renderAll(); return v;
}

// ---- form -------------------------------------------------------------------------------------------------
const S = () => state.overview.schema;
function problemsFor(column) { const r = state.view.rows.find((x) => x.id === state.selected); return r ? r.problems.filter((p) => p.column === column) : []; }
function field(label, input, column) {
  return h("div", {}, h("label", { class: "f" }, h("span", {}, label), input), ...problemsFor(column).map((p) => h("div", { class: "msg" }, p.message)));
}
// A control that reports its value through save(value); `get` reads the current value from the control.
function control(f, value, save) {
  const k = f.kind;
  if (k === "choice") return h("select", { onchange: (e) => save(e.target.value) }, h("option", { value: "" }, ""), ...f.choices.map((c) => h("option", { value: c, selected: String(value ?? "").toLowerCase() === c.toLowerCase() }, c)));
  if (k === "bool") return h("input", { type: "checkbox", checked: !!value, onchange: (e) => save(e.target.checked) });
  if (k === "sql") return h("textarea", { class: "sql", value: value ?? "", spellcheck: false, onchange: (e) => save(e.target.value) });
  if (k === "list" || k === "rules") {
    const text = Array.isArray(value) ? value.join("\n") : value ?? "";
    return h("textarea", { value: text, spellcheck: false, placeholder: k === "rules" ? "one rule per line, e.g. FONTSIZE,0,0,-1,0,11" : "one item per line", onchange: (e) => save(e.target.value.split("\n").filter((l, i, a) => k === "rules" ? l.trim() : !(i === a.length - 1 && l === ""))) });
  }
  if (k === "color") return h("input", { value: value ?? "", placeholder: "#RRGGBB or name", onchange: (e) => save(e.target.value) });
  return h("input", { value: value ?? "", onchange: (e) => save(e.target.value) });
}
function objectForm(column, value, save) {
  const cur = { ...(value || {}) };
  return h("div", {}, ...S().objects[column].map((f) => field(f.label, control(f, cur[f.name], (v) => { cur[f.name] = v; save(cur); }), column)));
}
function condForm(value, save) {
  const cur = JSON.parse(JSON.stringify(value || { mode: "none", rules: [] }));
  const push = () => save(cur.mode === "none" ? null : cur);
  const mode = h("select", { onchange: (e) => { cur.mode = e.target.value; cur.rules = cur.rules || []; push(); } },
    ...[["none", "No data-driven rules"], ["flag", "Off (flag Y)"], ["cell", "Style cells by value"], ["row", "Style rows by text"], ["format", "Format numbers"]].map(([v, t]) => h("option", { value: v, selected: (cur.mode || "none") === v }, t)));
  const parts = [mode];
  if (cur.mode === "cell") parts.push(h("label", { class: "f" }, h("span", {}, "Columns"), h("input", { value: (cur.columns || []).join(","), placeholder: "0-based, e.g. 3,5", onchange: (e) => { cur.columns = e.target.value.split(",").map((s) => s.trim()).filter(Boolean); cur.single = false; push(); } })));
  if (cur.mode === "format") parts.push(h("label", { class: "f" }, h("span", {}, "Column"), h("input", { value: cur.column ?? "", onchange: (e) => { cur.column = e.target.value; push(); } })));
  if (cur.mode === "cell" || cur.mode === "format") {
    for (const [i, r] of (cur.rules || []).entries())
      parts.push(h("div", { class: "cell" },
        field(cur.mode === "cell" ? "When value" : "When", h("input", { value: r.when, placeholder: "> 0, == 5, contains ($", onchange: (e) => { r.when = e.target.value; push(); } })),
        field(cur.mode === "cell" ? "Style" : "Show as", h("input", { value: r.text, placeholder: cur.mode === "cell" ? "BACKGROUND,#33CC33~TEXTCOLOR,white" : "({abs})", onchange: (e) => { r.text = e.target.value; push(); } })),
        h("button", { class: "small danger", onclick: () => { cur.rules.splice(i, 1); push(); } }, "Remove")));
    parts.push(h("button", { class: "small", onclick: () => { cur.rules.push({ when: "", text: "" }); renderForm(cur, "TBL_STYL_DYNMC"); } }, "+ Rule"));
  }
  if (cur.mode === "row") {
    for (const [i, r] of (cur.rules || []).entries())
      parts.push(h("div", { class: "cell" },
        field("Column", h("input", { value: r.condition_column ?? 0, onchange: (e) => { r.condition_column = e.target.value; push(); } })),
        field("Text test", h("input", { value: r.condition_value ?? "", placeholder: "contains:Net due, equals:X, > 5", onchange: (e) => { r.condition_value = e.target.value; push(); } })),
        field("Rows", h("input", { value: r.row_range ?? "", placeholder: "-1 last row, data, or 0,3", onchange: (e) => { r.row_range = e.target.value; push(); } })),
        field("Style", h("input", { value: r.style ?? "", onchange: (e) => { r.style = e.target.value; push(); } })),
        h("button", { class: "small danger", onclick: () => { cur.rules.splice(i, 1); push(); } }, "Remove")));
    parts.push(h("button", { class: "small", onclick: () => { cur.rules.push({ condition_column: 0, condition_value: "", row_range: "", style: "" }); renderForm(cur, "TBL_STYL_DYNMC"); } }, "+ Rule"));
  }
  return h("div", {}, ...parts);
}
function cellsForm(value, save) {
  const cur = JSON.parse(JSON.stringify(value || []));
  const parts = cur.map((c, i) => h("div", { class: "cell" },
    field("Column", h("input", { value: c.column ?? "", onchange: (e) => { c.column = e.target.value; save(cur); } })),
    ...S().cell_fields.map((f) => field(f.label, control(f, c[f.name], (v) => { c[f.name] = v; save(cur); }))),
    h("button", { class: "small danger", onclick: () => { cur.splice(i, 1); save(cur); } }, "Remove")));
  parts.push(h("button", { class: "small", onclick: () => { cur.push({ column: "" }); renderForm(cur, "IMG_CLMNS_PARAMS"); } }, "+ Chart cell"));
  return h("div", {}, ...parts);
}
function secondaryForm(value, save) {
  const cur = JSON.parse(JSON.stringify(value || { mode: "none" }));
  const push = () => save(cur.mode === "none" ? null : cur);
  const mode = h("select", { onchange: (e) => { cur.mode = e.target.value; if (cur.mode === "named") cur.queries = cur.queries || []; push(); renderForm(cur, "QRY_TXT_SCNDRY"); } },
    ...[["none", "None"], ["sql", "One query"], ["named", "Named queries"]].map(([v, t]) => h("option", { value: v, selected: (cur.mode || "none") === v }, t)));
  const parts = [mode];
  if (cur.mode === "sql") parts.push(h("textarea", { class: "sql", value: cur.sql ?? "", spellcheck: false, onchange: (e) => { cur.sql = e.target.value; push(); } }));
  if (cur.mode === "named") {
    cur.queries.forEach((q, i) => parts.push(h("div", { class: "cell" },
      field("Name", h("input", { value: q.name, placeholder: "cost_zones, color_thresholds, x_axis_query", onchange: (e) => { q.name = e.target.value; push(); } })),
      field("Query", h("textarea", { class: "sql", value: q.sql ?? "", spellcheck: false, onchange: (e) => { q.sql = e.target.value; push(); } })),
      h("button", { class: "small danger", onclick: () => { cur.queries.splice(i, 1); push(); } }, "Remove"))));
    parts.push(h("button", { class: "small", onclick: () => { cur.queries.push({ name: "", sql: "" }); renderForm(cur, "QRY_TXT_SCNDRY"); } }, "+ Query"));
  }
  return h("div", {}, ...parts);
}

const saveField = (column) => (value) => op("set_field", { id: state.selected, column, value });
function widget(f, value, column) {
  const save = saveField(column);
  if (f.kind === "object") return objectForm(column, value, save);
  if (f.kind === "cond") return condForm(value, save);
  if (f.kind === "cells") return cellsForm(value, save);
  if (f.kind === "secondary") return secondaryForm(value, save);
  return control(f, value, save);
}
// `local` lets the +Rule buttons redraw with a not-yet-saved blank rule.
function renderForm(local, column) {
  const el = $("form"); el.replaceChildren();
  const r = state.row; if (!r) { el.append(h("p", { class: "hint" }, "Pick a row to edit it.")); return; }
  const fields = r.fields;
  el.append(h("h3", {}, r.table === "chart" ? "Chart settings" : "Row"));
  if (r.table === "chart") {
    for (const [name, value] of Object.entries(fields)) {
      const isNum = r.numeric.includes(name); const long = typeof value === "string" && value.length > 60;
      el.append(field(name, control({ kind: long ? "sql" : "text" }, value, saveField(name)), name));
    }
    return;
  }
  const kind = String(fields.CMPNT_TYPE || "").toLowerCase(); const optional = kind.endsWith("_optnl"); const base = optional ? kind.slice(0, -6) : kind;
  el.append(
    field("Component", h("select", { onchange: (e) => saveField("CMPNT_TYPE")(e.target.value + (optional ? "_optnl" : "")) },
      ...Object.keys(S().components).map((c) => h("option", { value: c, selected: c === base }, c))), "CMPNT_TYPE"),
    field("Optional (gate)", h("input", { type: "checkbox", checked: optional, onchange: (e) => saveField("CMPNT_TYPE")(base + (e.target.checked ? "_optnl" : "")) }), "CMPNT_TYPE"),
    field("Page / frame / order", h("div", { style: "display:flex;gap:4px" },
      ...["PAGE_NMBR", "FRM_NUM", "ROW_ORDR"].map((c) => h("input", { value: fields[c], onchange: async (e) => { await op("set_field", { id: state.selected, column: c, value: e.target.value }); } }))), "ROW_ORDR"),
    field("Page section", h("input", { value: fields.PAGE_SUB_AREA_NM ?? "", onchange: (e) => saveField("PAGE_SUB_AREA_NM")(e.target.value) }), "PAGE_SUB_AREA_NM"));
  for (const f of S().components[base] || []) {
    const value = column === f.name && local !== undefined ? local : fields[f.name];
    el.append(field(f.label, widget(f, value, f.name), f.name));
  }
  const cfg = h("fieldset", {}, h("legend", {}, "Page, frame and header settings (only on the first row that sets them)"));
  for (const c of S().settings) {
    const value = fields[c];
    const f = S().lists[c] ? { kind: "list" } : { kind: "object" };
    const box = h("details", { open: !!value }, h("summary", {}, c.replace(/_CNFG$/, "").replace(/_/g, " ").toLowerCase()), widget(f, value, c));
    cfg.append(box);
  }
  el.append(cfg);
}

function renderTop() {
  const v = state.view;
  for (const [id, on] of [["undo", v && v.can_undo], ["redo", v && v.can_redo], ["save", v && v.unsaved], ["preview", !!v], ["publish", !!v], ["rollback", !!v], ["discard", !!v]]) $(id).disabled = !on;
  $("title").textContent = v ? `PDF Report Designer: ${v.sub_area}` : "PDF Report Designer";
}
function renderAll() { renderTop(); renderOutline(); renderForm(); }

$("undo").onclick = () => op("undo", {});
$("redo").onclick = () => op("redo", {});
$("save").onclick = async () => { const v = await run(() => api("/api/save"), "Draft saved."); if (v) { state.view = v; renderAll(); loadOverview(); } };
$("publish").onclick = async () => {
  if (!confirm("Publish this draft? It becomes the live version; the current one is kept so you can roll back.")) return;
  const v = await run(() => api("/api/publish"), "Published."); if (v) { state.view = v; state.selected = null; state.row = null; renderAll(); loadOverview(); }
};
$("rollback").onclick = async () => {
  if (!confirm("Go back to the version before the last publish?")) return;
  const v = await run(() => api("/api/rollback"), "Rolled back."); if (v) { state.view = v; state.selected = null; state.row = null; renderAll(); loadOverview(); }
};
$("discard").onclick = async () => {
  if (!confirm("Delete the saved draft and start again from the published version?")) return;
  const v = await run(() => api("/api/discard"), "Draft discarded."); if (v) { state.view = v; state.selected = null; state.row = null; renderAll(); loadOverview(); }
};
$("closepv").onclick = () => $("pages").classList.remove("show");
$("preview").onclick = async () => {
  $("pages").classList.add("show");
  const r = await run(() => api("/api/preview", { report: $("report").value, tin: $("tin").value }), "Preview ready.");
  if (r) $("images").replaceChildren(...r.pages.map((p) => h("img", { src: `/preview/${p}?t=${Date.now()}` })));
};
loadOverview().catch((e) => say(e.message, "error"));
