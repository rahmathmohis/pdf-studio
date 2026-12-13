import { h, clear, put } from "../ui/dom.js";
import { icon } from "../ui/icons.js";

const PUBLISHED = ["PST_ACTV", "NA"];

function areaSelect(state, commands) {
  const sel = h("select", { "aria-label": "Sub-area", onchange: (e) => e.target.value && actions.open(e.target.value) });
  sel.append(h("option", { value: "" }, state.view ? "Switch sub-area…" : "Choose a sub-area…"));
  const groups = new Map();
  for (const a of state.overview.sub_areas) {
    const key = a.reports[0] || "Other";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(a);
  }
  for (const [rep, list] of groups) sel.append(h("optgroup", { label: rep },
    ...list.map((a) => h("option", { value: a.name, selected: state.view && state.view.sub_area === a.name },
      a.name + (Object.keys(a.codes).some((c) => !PUBLISHED.includes(c) && c !== "PST_PREV") ? "  (draft)" : "")))));
  return sel;
}
const actions = { open: () => {} };

export function renderToolbar(el, state, commands, ui) {
  clear(el);
  actions.open = ui.open;
  const v = state.view, btn = (label, ico, on, extra = {}) => h("button", { class: "btn" + (extra.cls ? " " + extra.cls : ""), title: extra.title || label, disabled: extra.disabled, onclick: on }, ico ? icon(ico, 15) : null, extra.iconOnly ? null : label);
  const draftTag = !v ? null : v.unsaved ? h("span", { class: "pill warn" }, "Unsaved draft") : v.from_draft ? h("span", { class: "pill info" }, "Saved draft") : h("span", { class: "pill" }, "Draft from published");
  const reports = v ? (state.overview.sub_areas.find((a) => a.name === v.sub_area)?.reports || []) : [];
  const menu = h("details", { class: "menu" }, h("summary", { class: "btn icon", title: "More" }, icon("more", 15)),
    h("div", { class: "menu-body" },
      h("button", { class: "btn", disabled: !v, onclick: ui.rollBack }, "Roll back to previous version"),
      h("button", { class: "btn danger", disabled: !v, onclick: ui.discard }, "Discard draft"),
      h("button", { class: "btn", onclick: ui.help }, "Keyboard shortcuts")));
  put(el,
    h("span", { class: "brand" }, "Report Studio"), areaSelect(state, commands), draftTag,
    h("span", { class: "sep" }),
    btn("Undo", "undo", commands.undo, { iconOnly: true, disabled: !(v && v.can_undo), title: "Undo (Ctrl+Z)" }),
    btn("Redo", "redo", commands.redo, { iconOnly: true, disabled: !(v && v.can_redo), title: "Redo (Ctrl+Y)" }),
    h("button", { class: "btn icon", title: "Zoom out (-)", onclick: () => ui.zoom(1 / 1.1) }, icon("minus", 15)),
    h("span", { class: "num", style: { minWidth: "42px", textAlign: "center" } }, Math.round(state.zoom / 1.35 * 100) + "%"),
    h("button", { class: "btn icon", title: "Zoom in (+)", onclick: () => ui.zoom(1.1) }, icon("plus", 15)),
    h("span", { class: "grow" }),
    h("button", { class: "btn icon" + (state.panels.left ? " on" : ""), title: "Outline ([)", "aria-pressed": String(state.panels.left), onclick: () => ui.toggle("left") }, icon("left", 15)),
    h("button", { class: "btn icon" + (state.panels.right ? " on" : ""), title: "Inspector (])", "aria-pressed": String(state.panels.right), onclick: () => ui.toggle("right") }, icon("right", 15)),
    reports.length > 1 ? h("select", { "aria-label": "Report to preview with", onchange: (e) => ui.setReport(e.target.value) }, ...reports.map((r) => h("option", { value: r, selected: r === state.report }, r))) : null,
    h("label", { class: "hint", title: "Draw the page again shortly after each change" }, h("input", { type: "checkbox", checked: state.autoPreview, onchange: (e) => ui.setAuto(e.target.checked) }), " Auto-preview"),
    btn("Preview", "eye", ui.preview, { disabled: !v || state.preview.loading }),
    btn("Assistant", "sparkle", ui.assistant, { cls: state.panels.drawer === "assistant" ? "on" : "", disabled: !v }),
    btn("Save", "save", commands.save, { disabled: !(v && v.unsaved) }),
    btn("Publish", "check", ui.publish, { cls: state.panels.drawer === "publish" ? "primary on" : "primary", disabled: !v }),
    menu);
}
