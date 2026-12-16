// Template Library (home).
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { skel, emptyState, errorState } from "../ui/kit.js";
import { app } from "../core/data.js";
import { href } from "../core/router.js";
import { count, plural } from "../core/format.js";
import { filterTemplates, totals, categories, SORTS, STATUS_FILTERS } from "./templates-filter.js";
import { card, row } from "./template-card.js";
import { sidePanels } from "./templates-side.js";
import { newTemplateDialog } from "./new-template.js";
import { hero, kpiTiles } from "./dashboard.js";

const VIEW_KEY = "pdfstudio.library.view";
const filters = { q: "", category: "all", status: "all", kind: "all", sort: "updated" };       // kept while you move between pages

export function mount(el, ctx) {
  ctx.setCrumbs([{ label: "Templates" }]);
  let scope = [], mode = localStorage.getItem(VIEW_KEY) === "list" ? "list" : "grid", gone = false;
  const results = h("div", { class: "results", "aria-live": "polite" });
  const kpis = h("section", { class: "kpis", "aria-label": "Library summary" }), heroHost = h("div", { class: "hero-host" });
  const side = h("aside", { class: "side", "aria-label": "Activity" });
  const count_ = h("span", { class: "result-count muted", role: "status" });
  const search = h("input", { type: "search", id: "lib-q", placeholder: "Search by name, description or category", value: filters.q, "aria-label": "Search templates", autocomplete: "off",
    oninput: (e) => { filters.q = e.target.value; draw(); } });
  const sel = (key, label, opts) => h("label", { class: "sel" }, h("span", { class: "sr-only" }, label),
    h("select", { "aria-label": label, onchange: (e) => { filters[key] = e.target.value; draw(); } }, ...opts.map(([v, t]) => h("option", { value: v, selected: filters[key] === v }, t))));
  const catSel = h("span", {}), tools = h("div", { class: "tools" });
  const segBtn = (k, ico, label) => h("button", { class: mode === k ? "on" : "", "aria-pressed": String(mode === k), "aria-label": label, title: label, onclick: () => { mode = k; localStorage.setItem(VIEW_KEY, k); paintTools(); draw(); } }, icon(ico, 16));
  function paintTools() {
    const d = app.data;
    fill(catSel, sel("category", "Category", [["all", "All categories"], ...categories(d ? d.templates : []).map((c) => [c, c])]));
    fill(tools, h("div", { class: "input-icon search" }, icon("search", 16), search), catSel,
      sel("status", "Status", STATUS_FILTERS), sel("kind", "Report kind", [["all", "Any kind"], ["interim", "Interim"], ["informational", "Informational"]]),
      sel("sort", "Sort", Object.entries(SORTS).map(([k, v]) => [k, "Sort: " + v])), h("span", { class: "grow" }), count_,
      h("div", { class: "seg", role: "group", "aria-label": "Layout" }, segBtn("grid", "grid", "Grid view"), segBtn("list", "list", "List view")));
  }
  const refresh = () => { draw(); app.load(true).then(draw).catch(() => {}); };

  function draw() {
    if (gone) return;
    scope.forEach((f) => f()); scope = [];
    const s = app.get(), d = s.data;
    if (!d) {
      fill(kpis, ...[0, 1, 2, 3].map(() => h("div", { class: "kpi ghost" }, skel(70, 12), skel(48, 28, { marginTop: 10 }))));
      if (s.status === "error") return fill(results, errorState(s.error, () => app.load(true).catch(() => {}), "Could not load the template library"));
      return fill(results, h("div", { class: "grid" }, ...[0, 1, 2, 3].map(() => h("div", { class: "tcard ghost" }, skel("100%", 190, { borderRadius: 0 }), h("div", { class: "tcard-body" }, skel("40%", 16), skel("80%", 14), skel("60%", 12))))));
    }
    const t = totals(d.templates, d.providers);
    fill(kpis, ...kpiTiles(t, kpis));
    if (!heroHost.firstChild) fill(heroHost, hero(d, { onNew: () => newTemplateDialog() }));
    paintCats(d);
    const list = filterTemplates(d.templates, filters), ctx2 = { scope, refresh };
    count_.textContent = plural(list.length, "template");
    if (s.status === "stale") fill(results, errorState(s.error, () => app.load(true).catch(() => {}), "Showing saved data: the connection dropped"));
    else results.replaceChildren();
    if (!list.length) {
      const any = d.templates.some((x) => x.status !== "archived"), active = filters.q || filters.category !== "all" || filters.kind !== "all" || filters.status !== "all";
      results.append(emptyState({ ico: filters.status === "archived" ? "archive" : "search", title: filters.status === "archived" ? "Nothing is archived" : any ? "No templates match" : "No templates yet",
        body: any ? "Try a different search or clear the filters." : "Create the first template, or duplicate one to start from a working report.",
        actions: [active ? h("button", { class: "btn", onclick: () => { Object.assign(filters, { q: "", category: "all", status: "all", kind: "all" }); search.value = ""; paintTools(); draw(); } }, "Clear filters") : null,
          any ? null : h("button", { class: "btn primary", onclick: () => newTemplateDialog() }, icon("plus", 16), "New template")].filter(Boolean) }));
    } else if (mode === "grid") {
      results.append(h("div", { class: "grid" }, ...list.map((x) => card(x, ctx2)), filters.status === "archived" ? null : blankCard()));
    } else {
      results.append(h("div", { class: "card table-wrap" }, h("table", { class: "ttable" }, h("thead", {}, h("tr", {}, ...["", "Template", "Category", "Status", "Pages", "Updated", ""].map((x) => h("th", { scope: "col" }, x)))),
        h("tbody", {}, ...list.map((x) => row(x, ctx2))))));
    }
    fill(side, ...sidePanels(d));
  }
  const blankCard = () => h("button", { class: "tcard blank", onclick: () => newTemplateDialog() }, h("span", { class: "blank-plus" }, icon("plus", 22)), h("b", {}, "Blank report"), h("span", { class: "muted" }, "Start a new template or duplicate one"));
  let lastCats = "";
  function paintCats(d) { const key = categories(d.templates).join("|"); if (key !== lastCats) { lastCats = key; paintTools(); } }

  el.append(h("div", { class: "screen view-enter" },
    heroHost, kpis, h("div", { class: "page-head lib-head" }, h("div", {}, h("h2", { class: "lib-title" }, "Template Library"), h("p", {}, "Every report is a template made of page sections. Open one to edit its pages, change its settings, or generate a PDF."))), tools, h("div", { class: "library" }, h("div", { class: "lib-main" }, results), side)));
  paintTools(); draw();
  const off = app.subscribe(() => draw());
  app.load().catch(() => {});
  const onKey = (e) => { if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) { e.preventDefault(); search.focus(); } };
  document.addEventListener("keydown", onKey);
  if (ctx.query.get("new")) { history.replaceState(null, "", "#/"); setTimeout(() => newTemplateDialog(), 0); }
  return { unmount() { gone = true; off(); scope.forEach((f) => f()); document.removeEventListener("keydown", onKey); } };
}
