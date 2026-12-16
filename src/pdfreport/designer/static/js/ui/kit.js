// Small shared building blocks: badges, empty and error states, skeletons.
import { h } from "./dom.js";
import { icon } from "./icons.js";

const STATUS = { published: ["ok", "Published"], draft: ["warn", "Draft"], broken: ["bad", "Broken"], archived: ["", "Archived"] };
export const statusBadge = (status) => { const [tone, label] = STATUS[status] || ["", status]; return h("span", { class: "badge " + tone }, h("span", { class: "dot" }), label); };
export const kindBadge = (informational) => h("span", { class: "badge " + (informational ? "info" : "outline") }, informational ? "Informational" : "Interim");

export const spinner = () => h("span", { class: "spinner", role: "progressbar", "aria-label": "Loading" });
export const skel = (w = "100%", hgt = 14, extra = {}) => h("div", { class: "skel", style: { width: typeof w === "number" ? w + "px" : w, height: hgt + "px", ...extra } });

/** An empty or informational block that points at the next action. */
export function emptyState({ ico = "info", title, body, actions = [], tone = "" }) {
  return h("div", { class: "state " + tone, role: tone === "bad" ? "alert" : null }, h("div", { class: "art" }, icon(ico, 26)), h("h3", {}, title),
    body ? h("p", {}, body) : null, actions.length ? h("div", { class: "actions" }, ...actions) : null);
}
export const errorState = (err, retry, title = "Could not load this") => emptyState({ ico: "alert", tone: "bad", title,
  body: (err && err.message) || String(err), actions: retry ? [h("button", { class: "btn primary", onclick: retry }, icon("refresh", 16), "Try again")] : [] });

/** A labelled form row: label above the control, optional help and error text. */
export function formRow(label, control, { help, error, id } = {}) {
  const el = h("div", { class: "form-row" }, h("label", { class: "field-label", for: id }, label), control, help ? h("div", { class: "field-help" }, help) : null,
    error ? h("div", { class: "field-error", role: "alert" }, error) : null);
  return el;
}
export const btn = (label, { ico, cls = "", onclick, title, disabled, href } = {}) => {
  const tag = href ? "a" : "button";
  return h(tag, { class: "btn " + cls, onclick, title, disabled, href, type: href ? null : "button" }, ico ? icon(ico, 16) : null, label);
};
