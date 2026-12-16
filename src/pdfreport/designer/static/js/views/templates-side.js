// Right column of the library: recent activity and quick actions.
import { h } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { href } from "../core/router.js";
import { timeAgo, dateTime, tin } from "../core/format.js";
import { activity } from "./templates-filter.js";
import { newTemplateDialog } from "./new-template.js";
import { mixCard } from "./dashboard.js";

const JOB = { done: ["ok", "Generated"], error: ["bad", "Failed"], running: ["info", "Generating"], queued: ["", "Queued"] };

export function sidePanels(d) {
  const feed = activity(d.templates, d.jobs);
  const title = (name) => (d.templates.find((t) => t.name === name) || {}).title || name;
  const recent = h("section", { class: "card side-card" }, h("div", { class: "card-head" }, icon("history", 18), h("h2", {}, "Recent activity")),
    feed.length ? h("ol", { class: "feed" }, ...feed.map((i) => i.kind === "template"
      ? h("li", {}, h("span", { class: "feed-ico" }, icon("edit", 14)), h("div", { class: "feed-t" }, h("a", { href: href("t", i.template.name) }, i.template.title), h("span", { class: "muted" }, "template updated")), h("time", { title: dateTime(i.at) }, timeAgo(i.at)))
      : h("li", {}, h("span", { class: "feed-ico " + (JOB[i.job.state] || [""])[0] }, icon(i.job.state === "error" ? "alert" : "generate", 14)),
        h("div", { class: "feed-t" }, h("a", { href: href("generate", i.job.template) + "?job=" + i.job.id }, `${(JOB[i.job.state] || ["", i.job.state])[1]} ${title(i.job.template)}`), h("span", { class: "muted" }, `Provider ${tin(i.job.tin)}`)), h("time", { title: dateTime(i.at) }, timeAgo(i.at)))))
      : h("div", { class: "empty" }, "Nothing yet. Generate a report to see it here."));
  const q = (ico, label, sub, on) => h(on.href ? "a" : "button", { class: "qa", href: on.href, onclick: on.click }, h("span", { class: "qa-ico" }, icon(ico, 18)), h("span", { class: "qa-t" }, h("b", {}, label), h("span", { class: "muted" }, sub)), icon("chevron-right", 16, "qa-go"));
  const quick = h("section", { class: "card side-card" }, h("div", { class: "card-head" }, icon("zap", 18), h("h2", {}, "Quick actions")),
    h("div", { class: "qas" }, q("plus", "New template", "Blank or duplicated", { click: () => newTemplateDialog() }), q("generate", "Generate a report", "Pick providers and run", { href: href("generate") }),
      q("studio", "Edit a page", "Open the Studio", { href: href("studio") }), q("data", "Browse source data", "Tables and sample rows", { href: href("data") }), q("assets", "Manage assets", "Images and fonts", { href: href("assets") })));
  return [mixCard(d.templates), recent, quick];
}
