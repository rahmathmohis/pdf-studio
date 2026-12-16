// A template as a grid card or a list row.
import { h } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { menuButton } from "../ui/menu.js";
import { statusBadge, kindBadge } from "../ui/kit.js";
import { href } from "../core/router.js";
import { timeAgo, dateTime, plural } from "../core/format.js";
import { thumb } from "./thumb.js";
import { hueOf } from "./dashboard.js";
import { templateMenu, studioLink, restoreTemplate } from "./template-actions.js";

const partChips = (t, max = 2) => {
  const parts = t.parts || [], shown = parts.slice(0, max);
  return h("div", { class: "part-chips", "aria-label": "Page sections" },
    ...shown.map((p) => h("span", { class: "pchip" + (p.missing ? " bad" : p.draft ? " warn" : ""), title: `${p.sub_area}${p.per === "contract" ? " (once per contract)" : ""}${p.missing ? " - missing" : p.draft ? " - has a draft" : ""}` },
      p.per === "contract" ? icon("layers", 12) : null, h("span", { class: "trunc" }, p.sub_area.replace(/^(EOC_)?PDF_/, "").replace(/_/g, " ").toLowerCase()))),
    parts.length > max ? h("span", { class: "pchip more" }, `+${parts.length - max}`) : null);
};
const updated = (t) => (t.updated ? h("span", { class: "meta-item", title: dateTime(t.updated) }, icon("clock", 14), "Updated " + timeAgo(t.updated)) : null);

export function card(t, ctx) {
  const archived = t.status === "archived", menu = () => templateMenu(t, { onChange: ctx.refresh });
  const [hc, hb] = hueOf(t.category);
  return h("article", { class: "tcard" + (archived ? " archived" : ""), "aria-label": t.title, style: { "--hc": hc, "--hb": hb } },
    h("a", { class: "tcard-thumb", href: href("t", t.name), tabindex: -1, "aria-hidden": "true" }, thumb(t, ctx.scope)),
    h("div", { class: "tcard-body" },
      h("div", { class: "tcard-top" }, statusBadge(t.status), t.status !== "broken" && !archived ? kindBadge(t.informational) : null, h("span", { class: "grow" }), menuButton(`Actions for ${t.title}`, menu)),
      h("h3", { class: "tcard-title" }, h("a", { href: href("t", t.name) }, t.title)),
      h("p", { class: "tcard-desc" }, t.status === "broken" ? t.error : t.description || "No description yet."),
      h("div", { class: "tcard-meta" }, t.category ? h("span", { class: "meta-item cat-chip" }, icon("layers", 14), t.category) : null, archived ? null : h("span", { class: "meta-item" }, icon("file", 14), plural(t.pages || 0, "page")), updated(t)),
      archived ? null : partChips(t),
      h("div", { class: "tcard-actions" }, archived ? h("button", { class: "btn small", onclick: async () => (await restoreTemplate(t)) && ctx.refresh() }, icon("restore", 14), "Restore")
        : [h("a", { class: "btn small", href: studioLink(t) }, icon("studio", 14), "Open in Studio"), h("a", { class: "btn small primary", href: href("generate", t.name) }, icon("generate", 14), "Generate")])));
}

export function row(t, ctx) {
  const archived = t.status === "archived";
  return h("tr", { class: "trow" },
    h("td", { class: "c-thumb" }, h("a", { href: href("t", t.name), tabindex: -1, "aria-hidden": "true" }, thumb(t, ctx.scope))),
    h("td", { class: "c-main" }, h("a", { class: "trow-title", href: href("t", t.name) }, t.title), h("div", { class: "trow-desc" }, t.status === "broken" ? t.error : t.description), archived ? null : partChips(t, 4)),
    h("td", {}, t.category || ""), h("td", {}, statusBadge(t.status), " ", t.status !== "broken" && !archived ? kindBadge(t.informational) : null),
    h("td", { class: "num" }, archived ? "" : String(t.pages || 0)), h("td", { class: "muted", title: dateTime(t.updated) }, timeAgo(t.updated)),
    h("td", { class: "c-act" }, h("div", { class: "row-actions" }, archived ? h("button", { class: "btn small", onclick: async () => (await restoreTemplate(t)) && ctx.refresh() }, "Restore")
      : [h("a", { class: "btn small", href: studioLink(t) }, "Studio"), h("a", { class: "btn small primary", href: href("generate", t.name) }, "Generate")], menuButton(`Actions for ${t.title}`, () => templateMenu(t, { onChange: ctx.refresh })))));
}
