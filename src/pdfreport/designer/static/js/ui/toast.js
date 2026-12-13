import { h } from "./dom.js";
let host;
export function toast(text, kind = "", ms = 4200) {
  host = host || document.body.appendChild(h("div", { class: "toasts", role: "status", "aria-live": "polite" }));
  const t = host.appendChild(h("div", { class: "toast " + kind }, text));
  setTimeout(() => t.remove(), kind === "error" ? Math.max(ms, 7000) : ms);
}
