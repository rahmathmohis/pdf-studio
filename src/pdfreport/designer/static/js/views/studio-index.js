// "#/studio" without a page section: pick one, grouped by the template that uses it.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { skel, errorState, emptyState } from "../ui/kit.js";
import { app, liveTemplates } from "../core/data.js";
import { href } from "../core/router.js";
import { plural, timeAgo } from "../core/format.js";
import { hasDraft } from "./template-model.js";

export function studioIndex(el, ctx) {
  let q = "", gone = false;
  const body = h("div", { class: "studio-groups" });
  const search = h("input", { type: "search", placeholder: "Filter page sections", "aria-label": "Filter page sections", autocomplete: "off", oninput: (e) => { q = e.target.value.toLowerCase(); draw(); } });
  el.append(h("div", { class: "screen view-enter" }, h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Studio"), h("p", {}, "Choose a page section to edit. Click rows on the page, drag to reorder, resize pictures, and publish when it looks right.")),
    h("div", { class: "actions" }, h("div", { class: "input-icon", style: { width: "280px" } }, icon("search", 16), search))), body));
  function draw() {
    if (gone) return;
    const s = app.get(), d = s.data;
    if (!d) return fill(body, s.status === "error" ? errorState(s.error, () => app.load(true).catch(() => {}), "Could not load the page sections") : h("div", {}, skel("100%", 120, { borderRadius: 12 })));
    const used = new Set(), groups = [];
    for (const t of liveTemplates(d)) { const parts = t.parts.filter((p) => !p.missing && (!q || p.sub_area.toLowerCase().includes(q) || t.title.toLowerCase().includes(q))); t.parts.forEach((p) => used.add(p.sub_area)); if (parts.length) groups.push({ t, parts }); }
    const orphans = d.sections.filter((x) => !used.has(x.name) && (!q || x.name.toLowerCase().includes(q)));
    const sec = (name, report) => { const x = app.section(name) || {}; return h("a", { class: "sec-row", href: href("studio", name) + (report ? "?report=" + encodeURIComponent(report) : "") },
      h("span", { class: "sec-ico" }, icon("studio", 18)), h("div", { class: "grow", style: { minWidth: 0 } }, h("div", { class: "mono trunc sec-name" }, name), h("div", { class: "muted small" }, `${plural(x.rows || 0, "row")}${x.updated ? ", updated " + timeAgo(x.updated) : ""}`)),
      hasDraft(x) ? h("span", { class: "badge warn" }, "Has a draft") : null, icon("chevron-right", 16, "qa-go")); };
    fill(body, ...groups.map(({ t, parts }) => h("section", { class: "card" }, h("div", { class: "card-head" }, icon("templates", 18), h("h2", {}, h("a", { href: href("t", t.name) }, t.title)), h("span", { class: "muted small" }, plural(t.parts.length, "page section"))), h("div", { class: "sec-list" }, ...parts.map((p) => sec(p.sub_area, t.name))))),
      orphans.length ? h("section", { class: "card" }, h("div", { class: "card-head" }, icon("file", 18), h("h2", {}, "Not used by a template"), h("span", { class: "muted small" }, plural(orphans.length, "page section"))), h("div", { class: "sec-list" }, ...orphans.map((x) => sec(x.name)))) : null,
      !groups.length && !orphans.length ? emptyState({ ico: "search", title: "No page sections match", body: "Try a different filter." }) : null);
  }
  draw(); const off = app.subscribe(draw); app.load().catch(() => {});
  return { unmount() { gone = true; off(); } };
}
