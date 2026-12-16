// Boot: build the shell, start the router, wire global keys. Views live in js/views and are loaded on demand.
import { h } from "./ui/dom.js";
import { installIcons } from "./ui/icons.js";
import { modal } from "./ui/dialog.js";
import { toast } from "./ui/toast.js";
import { app } from "./core/data.js";
import { createRouter } from "./core/router.js";
import { SHORTCUTS } from "./core/keys.js";
import { buildShell } from "./shell/shell.js";
import { openPalette } from "./shell/palette.js";

installIcons();

function help() {
  const rows = (list) => list.flatMap(([k, d]) => [h("kbd", {}, k), h("span", {}, d)]);
  modal((close) => ({ title: "Keyboard shortcuts", icon: "keyboard", wide: true,
    body: h("div", {}, h("div", { class: "field-label" }, "Everywhere"), h("div", { class: "keys" }, ...rows([["Ctrl+K", "Open the command palette"], ["Ctrl+/", "Show this list"], ["/", "Focus the search box on a list"], ["Esc", "Close a dialog, menu or drawer"]])),
      h("hr", { class: "divider" }), h("div", { class: "field-label" }, "In the Studio"), h("div", { class: "keys" }, ...rows(SHORTCUTS))),
    actions: [h("button", { class: "btn primary", onclick: () => close() }, "Close")] }));
}
const actions = () => [
  { label: "New template", hint: "Start from blank or duplicate one", ico: "plus", run: () => (location.hash = "#/?new=1") },
  { label: "Refresh data from Snowflake", hint: "Reload templates and providers", ico: "refresh", run: () => app.load(true).then(() => toast("Library refreshed.")).catch((e) => toast(e.message, "error")) },
  { label: "Keyboard shortcuts", hint: "Ctrl+/", ico: "keyboard", run: help },
];
const search = () => openPalette(actions());

const shell = buildShell(document.getElementById("app"), { onSearch: search, onHelp: help });
const LOADERS = { templates: () => import("./views/templates.js"), template: () => import("./views/template-detail.js"), studio: () => import("./views/studio.js"),
  generate: () => import("./views/generate.js"), validate: () => import("./views/validate.js"), data: () => import("./views/data.js"), assets: () => import("./views/assets.js"),
  notfound: () => Promise.resolve({ mount: (el) => { shell.setCrumbs([{ label: "Not found" }]); el.append(h("div", { class: "screen" }, h("div", { class: "state" }, h("h3", {}, "This page does not exist"), h("a", { class: "btn primary", href: "#/" }, "Back to templates")))); } }) };

const router = createRouter({
  outlet: shell.view, load: (name) => LOADERS[name](),
  onRoute: (route, same) => { shell.setRoute(route); if (!same) { shell.setFlush(route.view === "studio"); shell.setCrumbs([]); } },
  context: { setCrumbs: shell.setCrumbs, shell, toast },
});

document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); search(); }
  else if ((e.ctrlKey || e.metaKey) && e.key === "/") { e.preventDefault(); help(); }
});

app.load().catch(() => {});      // the connection pill shows the outcome; each view shows its own error with a retry
router.start();
