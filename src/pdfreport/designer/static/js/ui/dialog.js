import { h } from "./dom.js";
/** Modal question. Resolves true on the main button, false on Cancel, Escape or a click outside. */
export function confirmDialog({ title, body, ok = "OK", danger = false }) {
  return new Promise((resolve) => {
    const done = (v) => { back.remove(); document.removeEventListener("keydown", onKey, true); resolve(v); };
    const onKey = (e) => { if (e.key === "Escape") { e.stopPropagation(); done(false); } };
    const main = h("button", { class: "btn " + (danger ? "danger" : "primary"), onclick: () => done(true) }, ok);
    const back = h("div", { class: "dialog-back", onclick: (e) => e.target === back && done(false) },
      h("div", { class: "dialog", role: "dialog", "aria-modal": "true", "aria-label": title },
        h("h3", {}, title), h("div", {}, body),
        h("div", { class: "actions" }, h("button", { class: "btn", onclick: () => done(false) }, "Cancel"), main)));
    document.body.append(back); document.addEventListener("keydown", onKey, true); main.focus();
  });
}
