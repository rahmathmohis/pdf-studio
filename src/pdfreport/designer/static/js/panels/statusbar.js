import { h, clear, put } from "../ui/dom.js";

export function renderStatus(el, state, store) {
  clear(el);
  const v = state.view, n = v ? v.problems.length : 0;
  const toggle = (k) => () => store.set((s) => ({ panels: { ...s.panels, [k]: !s.panels[k] } }));
  put(el,
    h("span", { class: "msg " + state.status.kind, role: "status" }, state.busy > 0 && !state.status.text ? "Working…" : state.status.text),
    h("span", { style: { flex: 1 } }),
    v ? h("button", { class: "pill " + (n ? "bad" : "ok"), style: { border: 0, cursor: "pointer" }, onclick: toggle("problems"), title: "Show or hide problems (\\)" }, n ? `${n} problem${n > 1 ? "s" : ""}` : "No problems") : null,
    state.preview.stale && state.preview.pages.length ? h("span", { class: "pill warn" }, "Preview out of date") : null,
    v ? h("span", { class: "num" }, `${state.selection.length} selected`) : null,
    h("span", { class: "hint" }, state.overview ? state.overview.database : ""));
}

export function renderProblems(el, state, commands) {
  clear(el);
  const v = state.view;
  if (!v || !v.problems.length) return el.append(h("div", { class: "empty" }, "No problems."));
  for (const p of v.problems) el.append(h("div", { class: "orow bad", onclick: () => p.row && commands.select([p.row]) },
    h("span", { class: "type" }, p.row ? "row" : "page"), h("span", { class: "txt", style: { whiteSpace: "normal" } }, typeof p === "string" ? p : p.message || String(p))));
}
