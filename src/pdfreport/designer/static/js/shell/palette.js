// Ctrl+K command palette: jump to any view, template, page section or provider.
import { h } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { app } from "../core/data.js";
import { href } from "../core/router.js";
import { rank, highlight } from "./search.js";
import { plural, tin } from "../core/format.js";

const GROUPS = ["Go to", "Templates", "Page sections", "Providers", "Actions"];

function items(actions) {
  const d = app.data, out = [];
  const go = (label, to, ico, hint = "") => out.push({ group: "Go to", label, hint, ico, run: () => (location.hash = to) });
  go("Templates", "#/", "templates", "Template library"); go("Studio", href("studio"), "studio", "Page editor"); go("Generate", href("generate"), "generate", "Run a report for providers");
  go("Data", href("data"), "data", "Source data explorer"); go("Assets", href("assets"), "assets", "Images and fonts");
  if (d) {
    for (const t of d.templates.filter((x) => x.status !== "archived")) {
      out.push({ group: "Templates", label: t.title || t.name, hint: `${t.name}, ${plural(t.pages || 0, "page")}`, keywords: t.description + " " + t.category, ico: "templates", run: () => (location.hash = href("t", t.name)) });
      out.push({ group: "Templates", label: `Generate ${t.title || t.name}`, hint: "Run for providers", ico: "generate", keywords: t.name, run: () => (location.hash = href("generate", t.name)) });
    }
    for (const s of d.sections) out.push({ group: "Page sections", label: s.name, hint: `Open in Studio, ${plural(s.rows, "row")}`, ico: "studio", run: () => (location.hash = href("studio", s.name)) });
    for (const p of d.providers) out.push({ group: "Providers", label: p.name || p.tin, hint: `TIN ${tin(p.tin)}, ${plural(p.contracts, "contract")}`, keywords: p.tin, ico: "user", providers: true, run: () => (location.hash = "#/generate?tin=" + p.tin) });
  }
  out.push(...actions.map((a) => ({ group: "Actions", ico: "zap", ...a })));
  return out;
}

export function openPalette(actions = []) {
  if (document.querySelector(".cmdk-back")) return;
  const opener = document.activeElement, all = items(actions);
  let shown = [], active = 0;
  const input = h("input", { type: "text", role: "combobox", "aria-expanded": "true", "aria-controls": "cmdk-list", "aria-autocomplete": "list", placeholder: "Search templates, page sections, providers, views", autocomplete: "off", spellcheck: false, "aria-label": "Search" });
  const list = h("div", { class: "cmdk-list", id: "cmdk-list", role: "listbox", "aria-label": "Results" });
  const close = () => { back.remove(); document.removeEventListener("keydown", onKey, true); opener && opener.focus && opener.focus(); };
  const run = (it) => { close(); it.run(); };
  function draw() {
    const q = input.value.trim();
    let pool = q.length < 2 ? all.filter((i) => !i.providers) : all;      // 600+ providers only appear once you type
    shown = rank(pool, q, 40);
    list.replaceChildren();
    if (!shown.length) list.append(h("div", { class: "empty" }, `Nothing matches "${q}".`));
    let group = "";
    active = Math.min(active, Math.max(shown.length - 1, 0));
    shown.sort((a, b) => (q ? 0 : GROUPS.indexOf(a.group) - GROUPS.indexOf(b.group)));
    shown.forEach((it, i) => {
      if (!q && it.group !== group) list.append(h("div", { class: "cmdk-group", role: "presentation" }, it.group));
      group = it.group;
      const [a, m, b] = highlight(it.label, q);
      list.append(h("div", { class: "cmdk-item", role: "option", id: "cmdk-" + i, "aria-selected": String(i === active), onmousemove: () => { if (active !== i) { active = i; mark(); } }, onclick: () => run(it) },
        icon(it.ico, 18), h("div", { class: "t" }, h("b", {}, a, m ? h("mark", {}, m.mark) : null, b || ""), it.hint ? h("span", {}, q ? `${it.group}: ${it.hint}` : it.hint) : (q ? h("span", {}, it.group) : null))));
    });
    mark();
  }
  function mark() {
    list.querySelectorAll(".cmdk-item").forEach((el, i) => el.setAttribute("aria-selected", String(i === active)));
    input.setAttribute("aria-activedescendant", "cmdk-" + active);
    list.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  }
  const onKey = (e) => {
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); active = (active + 1) % Math.max(shown.length, 1); mark(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); active = (active - 1 + shown.length) % Math.max(shown.length, 1); mark(); }
    else if (e.key === "Enter" && shown[active]) { e.preventDefault(); run(shown[active]); }
    else if (e.key === "Tab") { e.preventDefault(); }
  };
  input.addEventListener("input", () => { active = 0; draw(); });
  const back = h("div", { class: "cmdk-back", onmousedown: (e) => e.target === back && close() },
    h("div", { class: "cmdk", role: "dialog", "aria-modal": "true", "aria-label": "Command palette" }, h("div", { class: "cmdk-input" }, icon("search", 20), input), list,
      h("div", { class: "cmdk-foot" }, h("span", {}, h("kbd", {}, "Up"), h("kbd", {}, "Down"), "to move"), h("span", {}, h("kbd", {}, "Enter"), "to open"), h("span", {}, h("kbd", {}, "Esc"), "to close"))));
  document.body.append(back); document.addEventListener("keydown", onKey, true);
  draw(); input.focus();
}
