import { h } from "./dom.js";
import { icon } from "./icons.js";

const FOCUSABLE = 'button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])';

/**
 * A modal with a focus trap. Returns {close(value), done: Promise}. `build(close)` returns {title, body, actions, icon?, tone?, wide?}.
 * Escape and a click outside close it with `undefined`.
 */
export function modal(build) {
  const opener = document.activeElement;
  let resolve; const done = new Promise((r) => (resolve = r));
  const close = (v) => { document.removeEventListener("keydown", onKey, true); back.remove(); opener && opener.focus && opener.focus(); resolve(v); };
  const spec = build(close);
  const onKey = (e) => {
    if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(undefined); }
    if (e.key === "Tab") {
      const f = [...box.querySelectorAll(FOCUSABLE)].filter((x) => x.offsetParent !== null);
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  };
  const box = h("div", { class: "dialog" + (spec.wide ? " wide" : ""), role: "dialog", "aria-modal": "true", "aria-labelledby": "dlg-title" },
    h("div", { class: "dialog-head" }, spec.icon ? h("div", { class: "dialog-icon " + (spec.tone || "") }, icon(spec.icon, 20)) : null, h("h3", { id: "dlg-title" }, spec.title),
      h("button", { class: "btn ghost icon small", "aria-label": "Close", onclick: () => close(undefined) }, icon("x", 16))),
    h("div", { class: "dialog-body" }, spec.body), h("div", { class: "dialog-foot" }, spec.actions));
  const back = h("div", { class: "dialog-back", onmousedown: (e) => e.target === back && close(undefined) }, box);
  document.body.append(back); document.addEventListener("keydown", onKey, true);
  const first = box.querySelector("[autofocus], .dialog-body input, .dialog-body select, .dialog-body textarea") || box.querySelector(".dialog-foot .btn:last-child");
  (spec.focus ? spec.focus() : first)?.focus();
  return { close, done };
}

/** Modal question. Resolves true on the main button, false on Cancel, Escape or a click outside. */
export function confirmDialog({ title, body, ok = "OK", danger = false, cancel = "Cancel", tone, ico }) {
  return modal((close) => ({
    title, icon: ico || (danger ? "alert" : "info"), tone: tone || (danger ? "danger" : ""), body: typeof body === "string" ? h("p", {}, body) : body,
    actions: [h("button", { class: "btn", onclick: () => close(false) }, cancel), h("button", { class: "btn " + (danger ? "danger solid" : "primary"), onclick: () => close(true) }, ok)],
  })).done.then(Boolean);
}
