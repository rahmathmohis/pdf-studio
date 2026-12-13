// Publish review: what this draft changes compared with the live (or previous) version, query checks, then publish.
import { h, clear } from "../ui/dom.js";
import { post } from "../core/api.js";
import { baseType } from "../canvas/interact.js";

const show = (v) => (v === null || v === undefined ? "(empty)" : typeof v === "string" ? v : JSON.stringify(v)).slice(0, 160);
let loading = false;

async function load(store, commands) {
  const s = store.get();
  if (loading || !s.view || s.review.changes) return;
  loading = true;
  try {
    const r = await commands.enqueue(() => post("/api/compare", { against: s.review.against }));
    store.set((x) => ({ review: { ...x.review, changes: r.changes, error: "" } }));
  } catch (e) { store.set((x) => ({ review: { ...x.review, changes: [], error: e.message } })); }
  finally { loading = false; }
}

function changeCard(c) {
  const card = h("div", { class: "diff-row" }, h("b", {}, c.change), " ", c.row);
  if (c.change === "added") for (const [k, v] of Object.entries(c.fields)) card.append(h("div", { class: "chg add" }, `${k}: `, h("b", {}, show(v))));
  else if (c.change === "deleted") card.append(h("div", { class: "chg del" }, c.summary));
  else for (const [k, v] of Object.entries(c.fields)) {
    if (Array.isArray(v.from) && Array.isArray(v.to)) {            // a list: show only the items that differ
      for (const t of v.from.filter((x) => !v.to.includes(x))) card.append(h("div", { class: "chg del" }, `${k} − ${t}`));
      for (const t of v.to.filter((x) => !v.from.includes(x))) card.append(h("div", { class: "chg add" }, `${k} + `, h("b", {}, t)));
    } else card.append(h("div", { class: "chg" }, `${k}: `, h("s", {}, show(v.from)), " → ", h("b", {}, show(v.to))));
  }
  return card;
}

export function renderPublish(el, state, commands, store, ui) {
  clear(el);
  const v = state.view, rv = state.review;
  el.append(h("div", { class: "panel-head" }, "Publish", h("span", { style: { flex: 1 } }),
    h("button", { class: "btn small", onclick: () => store.set((s) => ({ panels: { ...s.panels, drawer: null } })) }, "Close")));
  const body = h("div", { class: "panel-body" });
  el.append(body);
  if (!v) return body.append(h("div", { class: "empty" }, "Open a sub-area first."));
  load(store, commands);

  const n = v.problems.length;
  body.append(h("div", { class: "group-title" }, "Checks"),
    h("div", { class: "check" }, h("span", { class: "pill " + (n ? "bad" : "ok") }, n ? `${n} problem${n > 1 ? "s" : ""}` : "OK"),
      n ? h("span", {}, "Fix these before publishing. ", h("a", { href: "#", onclick: (e) => { e.preventDefault(); store.set((s) => ({ panels: { ...s.panels, problems: true } })); } }, "Show list")) : h("span", {}, "Every row passes the validator.")),
    h("div", { class: "check" }, h("span", { class: "pill " + (v.unsaved ? "warn" : "ok") }, v.unsaved ? "Unsaved" : "Saved"),
      h("span", {}, v.unsaved ? "Publishing saves the draft first." : "The draft is saved.")));
  const q = rv.queries;
  body.append(h("div", { class: "check" }, h("span", { class: "pill " + (q ? (q.some((x) => !x.ok) ? "bad" : "ok") : "") }, q ? `${q.filter((x) => x.ok).length}/${q.length}` : "—"),
    h("span", {}, q ? (q.some((x) => !x.ok) ? "Some queries do not compile:" : "Every query compiles (dry run, no rows read).") : "Queries not checked yet. ",
      q ? null : h("button", { class: "btn small", disabled: state.busy > 0, onclick: async () => {
        try { const r = await commands.enqueue(() => post("/api/check")); store.set((x) => ({ review: { ...x.review, queries: r.queries } })); } catch (e) { /* reported */ }
      } }, "Check queries"))));
  for (const bad of (q || []).filter((x) => !x.ok)) {
    const row = v.rows.find((r) => r.id === bad.row);
    body.append(h("div", { class: "diff-row", style: { cursor: "pointer" }, onclick: () => commands.select([bad.row]) }, h("b", {}, row ? baseType(row.type) : "row"), " ", bad.error));
  }

  body.append(h("div", { class: "group-title" }, "Changes"),
    h("div", { class: "seg", role: "group", "aria-label": "Compare with" }, ...[["live", "Live"], ["previous", "Previous"]].map(([k, t]) =>
      h("button", { class: rv.against === k ? "on" : "", onclick: () => store.set((x) => ({ review: { ...x.review, against: k, changes: null, error: "" } })) }, t))));
  if (rv.error) body.append(h("p", { class: "hint" }, rv.error));
  else if (!rv.changes) body.append(h("p", { class: "hint" }, "Loading…"));
  else if (!rv.changes.length) body.append(h("p", { class: "hint" }, `No differences from the ${rv.against} version.`));
  else body.append(h("p", { class: "hint" }, `${rv.changes.length} row${rv.changes.length > 1 ? "s" : ""} differ from the ${rv.against} version.`), ...rv.changes.map(changeCard));

  body.append(h("div", { style: { display: "flex", gap: "8px", marginTop: "16px" } },
    h("button", { class: "btn primary", disabled: n > 0 || state.busy > 0, onclick: ui.publishNow }, "Publish"),
    h("button", { class: "btn", disabled: state.busy > 0, onclick: ui.rollBack }, "Roll back")),
    h("p", { class: "hint" }, "Publishing makes this draft live and keeps the replaced version as Previous."));
}
