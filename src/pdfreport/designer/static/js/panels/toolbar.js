// The Studio toolbar: page section, history, zoom, panels, preview, save and publish.
import { h, clear, put } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { showMenu } from "../ui/menu.js";

const PUBLISHED = ["PST_ACTV", "NA"];
const group = (...kids) => h("div", { class: "tb-group" }, ...kids);

function areaSelect(state, ui) {
  const sel = h("select", { class: "tb-area", "aria-label": "Page section", onchange: (e) => e.target.value && ui.open(e.target.value) });
  if (!state.view) sel.append(h("option", { value: "" }, "Choose a page section"));
  const groups = new Map();
  for (const a of state.overview.sub_areas) {
    const key = a.reports[0] || "Not used by a template";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(a);
  }
  for (const [rep, list] of groups) sel.append(h("optgroup", { label: rep },
    ...list.map((a) => h("option", { value: a.name, selected: state.view && state.view.sub_area === a.name },
      a.name + (Object.keys(a.codes).some((c) => !PUBLISHED.includes(c) && c !== "PST_PREV") ? "  (draft)" : "")))));
  return sel;
}

export function renderToolbar(el, state, commands, ui) {
  clear(el);
  const v = state.view;
  const btn = (label, ico, on, extra = {}) => h("button", { class: "btn small" + (extra.cls ? " " + extra.cls : ""), title: extra.title || label, "aria-label": extra.iconOnly ? label : null, disabled: extra.disabled, onclick: on },
    ico ? icon(ico, 15) : null, extra.iconOnly ? null : label);
  const draftTag = !v ? null : v.unsaved ? h("span", { class: "pill warn" }, "Unsaved edits") : v.from_draft ? h("span", { class: "pill info" }, "Saved draft") : h("span", { class: "pill" }, "Same as published");
  const reports = v ? (state.overview.sub_areas.find((a) => a.name === v.sub_area)?.reports || []) : [];
  const more = h("button", { class: "btn small icon", title: "More", "aria-label": "More actions", "aria-haspopup": "menu", onclick: (e) => showMenu(e.currentTarget, [
    { label: "Roll back to previous version", icon: "restore", disabled: !v, onclick: ui.rollBack }, { label: "Discard draft", icon: "trash", danger: true, disabled: !v, onclick: ui.discard },
    { sep: true }, { label: "Keyboard shortcuts", icon: "keyboard", hint: "?", onclick: ui.help }]) }, icon("more", 16));
  put(el,
    group(areaSelect(state, ui), draftTag),
    group(btn("Undo", "undo", commands.undo, { iconOnly: true, cls: "icon ghost", disabled: !(v && v.can_undo), title: "Undo (Ctrl+Z)" }), btn("Redo", "redo", commands.redo, { iconOnly: true, cls: "icon ghost", disabled: !(v && v.can_redo), title: "Redo (Ctrl+Y)" })),
    group(btn("Zoom out", "minus", () => ui.zoom(1 / 1.1), { iconOnly: true, cls: "icon ghost", title: "Zoom out (-)" }), h("span", { class: "num tb-zoom" }, Math.round(state.zoom * 100) + "%"), btn("Zoom in", "plus", () => ui.zoom(1.1), { iconOnly: true, cls: "icon ghost", title: "Zoom in (+)" })),
    h("span", { class: "grow" }),
    group(btn("Outline", "left", () => ui.toggle("left"), { iconOnly: true, cls: "icon ghost" + (state.panels.left ? " on" : ""), title: "Outline ([)" }), btn("Inspector", "right", () => ui.toggle("right"), { iconOnly: true, cls: "icon ghost" + (state.panels.right ? " on" : ""), title: "Inspector (])" })),
    group(btn("Assistant", "sparkle", ui.assistant, { cls: state.panels.drawer === "assistant" ? "on" : "", disabled: !v }), btn("Validate", "validate", () => { location.hash = "#/validate?draft=1"; }, { disabled: !v, title: "Check this page section, with your edits, against Snowflake" })),
    group(btn("Save draft", "save", commands.save, { disabled: !(v && v.unsaved), title: "Save draft (Ctrl+S)" }), btn("Publish", "check", ui.publish, { cls: "primary", disabled: !v }), more));
}

/** The strip above the page: which template and provider the preview is drawn for, and when it refreshes. */
export function renderPreviewBar(el, state, ui) {
  clear(el);
  const v = state.view;
  if (!v) return;
  const reports = state.overview.sub_areas.find((a) => a.name === v.sub_area)?.reports || [];
  put(el, h("span", { class: "pv-label" }, "Preview as"),
    reports.length > 1 ? h("select", { class: "tb-sel", "aria-label": "Template to preview with", onchange: (e) => ui.setReport(e.target.value) }, ...reports.map((r) => h("option", { value: r, selected: r === state.report }, r))) : (reports[0] ? h("span", { class: "pv-fixed" }, reports[0]) : null),
    h("span", { class: "pv-label" }, "for"), ui.providerSelect(), ui.filtersEl ? ui.filtersEl() : null, h("span", { class: "grow" }),
    h("label", { class: "tb-check", title: "Draw the page again shortly after each change" }, h("input", { type: "checkbox", checked: state.autoPreview, onchange: (e) => ui.setAuto(e.target.checked) }), "Auto-refresh"),
    state.preview.loading ? h("span", { class: "pv-state" }, h("span", { class: "spinner" }), "Drawing the page") : null,
    h("button", { class: "btn small", disabled: state.preview.loading, onclick: ui.preview }, icon("refresh", 14), "Refresh preview"));
}
