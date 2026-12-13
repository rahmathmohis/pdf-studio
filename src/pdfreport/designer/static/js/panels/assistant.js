// AI dock: ask, review the whole proposal as a diff, then approve or reject it as one unit.
import { h, clear } from "../ui/dom.js";
import { post } from "../core/api.js";

const show = (v) => (v === null || v === undefined ? "(empty)" : typeof v === "string" ? v : JSON.stringify(v)).slice(0, 200);

export function renderAssistant(el, state, commands, store) {
  clear(el);
  const p = state.proposal;
  el.append(h("div", { class: "panel-head" }, "Assistant", h("span", { style: { flex: 1 } }),
    h("button", { class: "btn small", onclick: () => store.set((s) => ({ panels: { ...s.panels, drawer: null } })) }, "Close")));
  const body = h("div", { class: "panel-body" });
  el.append(body);
  if (!state.view) return body.append(h("div", { class: "empty" }, "Open a sub-area first."));
  const input = h("textarea", { value: state.ask, rows: 4, placeholder: 'Describe the change, e.g. "make the Wave 2 table font size 9"',
    oninput: (e) => { state.ask = e.target.value; } });
  const ask = async () => {
    if (!input.value.trim()) return;
    store.set({ ask: input.value });
    try {
      commands.setStatus("Asking the assistant…");
      const r = await commands.enqueue(() => post("/api/assist", { request: input.value }));
      store.set({ proposal: r.proposal }); commands.setStatus("");
    } catch (e) { /* enqueue already reported it */ }
  };
  body.append(input, h("div", { style: { margin: "8px 0" } }, h("button", { class: "btn primary", disabled: state.busy > 0, onclick: ask }, "Propose changes")),
    h("p", { class: "hint" }, "Nothing changes until you approve. Only the question and the page layout go to the model, never query results."));
  if (!p) return;
  const card = h("div", { class: "proposal" });
  if (p.problems.length) card.append(h("div", { class: "pill bad" }, "Refused, nothing changed"), ...p.problems.map((t) => h("div", { class: "err" }, t)));
  for (const t of p.unsupported) card.append(h("div", {}, "Cannot do: " + t));
  for (const t of p.needs_input) card.append(h("div", {}, "Question: " + t));
  for (const c of p.changes) {
    card.append(h("div", { class: "group-title" }, `${c.change}: ${c.row}`));
    if (c.change === "added") for (const [k, v] of Object.entries(c.fields)) card.append(h("div", { class: "chg add" }, `${k}: `, h("b", {}, show(v))));
    else if (c.change === "deleted") card.append(h("div", { class: "chg del" }, c.summary));
    else for (const [k, v] of Object.entries(c.fields)) card.append(h("div", { class: "chg" }, `${k}: `, h("s", {}, show(v.from)), " → ", h("b", {}, show(v.to))));
  }
  card.append(h("div", { class: "hint" }, `${p.model}, prompt ${p.prompt}, ${p.tokens.input + p.tokens.output} tokens, ${p.seconds}s`),
    h("div", { style: { display: "flex", gap: "8px", marginTop: "8px" } },
      h("button", { class: "btn primary", disabled: !p.ok, onclick: async () => {
        try {
          const v = await commands.enqueue(() => post("/api/assist/apply"));
          store.set({ proposal: null }); await commands.applyView(v); commands.setStatus("Applied. Undo reverts the whole proposal.", "ok");
        } catch (e) { /* reported */ }
      } }, "Approve and apply"),
      h("button", { class: "btn", onclick: async () => { try { await commands.enqueue(() => post("/api/assist/reject")); } catch (e) { /* reported */ } store.set({ proposal: null }); } }, p.ok ? "Reject" : "Dismiss")));
  body.append(card);
}
