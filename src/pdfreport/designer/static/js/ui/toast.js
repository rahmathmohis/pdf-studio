import { h } from "./dom.js";
import { icon } from "./icons.js";
let host;
/** A short message in the corner. kind "error" stays longer and is announced as an alert. */
export function toast(text, kind = "", ms = 4200) {
  host = host || document.body.appendChild(h("div", { class: "toasts", role: "region", "aria-label": "Notifications" }));
  const t = host.appendChild(h("div", { class: "toast " + kind, role: kind === "error" ? "alert" : "status" },
    icon(kind === "error" ? "alert" : "check", 18), h("div", { class: "msg" }, text),
    h("button", { "aria-label": "Dismiss", onclick: () => t.remove() }, icon("x", 14))));
  setTimeout(() => t.remove(), kind === "error" ? Math.max(ms, 8000) : ms);
}
