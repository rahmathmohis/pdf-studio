// The frame around every view: navigation, top bar, connection status, user menu.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { app } from "../core/data.js";
import { initials, count } from "../core/format.js";
import { openPalette } from "./palette.js";

const NAV = [["templates", "Templates", "#/", "templates"], ["studio", "Studio", "#/studio", "studio"], ["generate", "Generate", "#/generate", "generate"], ["validate", "Validate", "#/validate", "validate"], null, ["data", "Data", "#/data", "data"], ["assets", "Assets", "#/assets", "assets"]];
const ACTIVE = { templates: "templates", template: "templates", studio: "studio", generate: "generate", validate: "validate", data: "data", assets: "assets" };
const KEY = "pdfstudio.nav";

export function buildShell(root, { onSearch, onHelp, actions }) {
  const saved = localStorage.getItem(KEY);
  const auto = () => (innerWidth < 1200 ? "collapsed" : "expanded"), initial = saved || auto();      // narrow windows start collapsed; a saved choice wins
  const nav = h("nav", { class: "nav", "aria-label": "Main" },
    h("a", { class: "brand", href: "#/", "aria-label": "PDF Studio home" }, brandMark(), h("span", { class: "brand-name" }, "PDF Studio")),
    h("div", { class: "nav-list" }, ...NAV.map((n) => n ? h("a", { class: "nav-item", href: n[2], dataset: { view: n[0] }, "data-tip": n[1], "aria-label": n[1] }, icon(n[3], 18), h("span", { class: "label" }, n[1]),
      n[0] === "templates" ? h("span", { class: "count", id: "nav-count" }) : null) : h("div", { class: "nav-sep" }))),
    h("div", { class: "nav-foot" }, h("button", { class: "nav-item collapser", "data-tip": "Collapse", "aria-label": "Collapse navigation", onclick: toggle }, icon("chevrons-left", 18, "collapse-ico"), h("span", { class: "label" }, "Collapse"))));
  const crumbs = h("nav", { class: "crumbs", "aria-label": "Breadcrumb" });
  const conn = h("button", { class: "conn loading", onclick: connInfo, "aria-live": "polite", "aria-label": "Connection status", title: "Connection status" });
  const avatar = h("button", { class: "avatar", "aria-label": "Account", onclick: userInfo }, "?");
  const view = h("main", { class: "view", id: "view", tabindex: "-1" });
  const el = h("div", { class: "app", "data-nav": initial }, nav, h("div", { class: "scrim", onclick: () => (el.dataset.mobile = "") }),
    h("div", { class: "main" }, h("header", { class: "topbar" },
      h("button", { class: "btn ghost icon nav-toggle", "aria-label": "Open navigation", onclick: () => (el.dataset.mobile = "open") }, icon("menu", 20)), crumbs,
      h("button", { class: "search-btn", onclick: onSearch, "aria-label": "Search (Ctrl+K)" }, icon("search", 16), h("span", { class: "grow" }, "Search templates, pages, providers"), h("kbd", {}, "Ctrl K")),
      h("div", { class: "top-actions" }, conn, h("button", { class: "btn ghost icon", "aria-label": "Keyboard shortcuts", title: "Keyboard shortcuts", onclick: onHelp }, icon("keyboard", 18)), avatar)), view));
  root.append(el); syncTip();
  window.addEventListener("resize", () => { if (!localStorage.getItem(KEY)) { el.dataset.nav = auto(); syncTip(); } });
  function syncTip() { const c = nav.querySelector(".collapser"), col = el.dataset.nav === "collapsed"; c.dataset.tip = col ? "Expand" : "Collapse"; c.setAttribute("aria-label", col ? "Expand navigation" : "Collapse navigation"); }
  function toggle() {
    const next = el.dataset.nav === "collapsed" ? "expanded" : "collapsed";
    el.dataset.nav = next; localStorage.setItem(KEY, next);
    syncTip();
  }

  const popover = (anchor, content) => {
    document.querySelector(".pop")?.remove();
    const r = anchor.getBoundingClientRect(), pop = h("div", { class: "pop", role: "dialog" }, content);
    document.body.append(pop);
    pop.style.top = r.bottom + 8 + "px"; pop.style.left = Math.max(8, Math.min(r.right - pop.offsetWidth, innerWidth - pop.offsetWidth - 8)) + "px";
    const off = (e) => { if (!pop.contains(e.target) && !anchor.contains(e.target)) end(); }, key = (e) => e.key === "Escape" && (end(), anchor.focus());
    const end = () => { pop.remove(); document.removeEventListener("mousedown", off, true); document.removeEventListener("keydown", key, true); };
    document.addEventListener("mousedown", off, true); document.addEventListener("keydown", key, true);
  };
  function rows(d) { return h("dl", {}, ...d.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v || "-")])); }
  function connInfo() {
    const s = app.get();
    if (s.status === "error" || s.status === "stale") return popover(conn, h("div", {}, h("div", { class: "pop-title" }, "Not connected"), h("p", { style: { padding: "6px 10px 12px", color: "var(--ink-2)" } }, s.error ? s.error.message : "The server did not answer."),
      h("div", { style: { padding: "0 10px 10px" } }, h("button", { class: "btn primary small", onclick: () => app.load(true).catch(() => {}) }, "Retry"))));
    const d = s.data; if (d) popover(conn, h("div", {}, h("div", { class: "pop-title" }, "Snowflake connection"), rows([["Account", d.account], ["Database", d.database], ["Warehouse", d.warehouse], ["Role", d.role]])));
  }
  function userInfo() { const d = app.data; popover(avatar, h("div", {}, h("div", { class: "pop-title" }, d ? d.user : "Account"), rows([["Role", d && d.role], ["Account", d && d.account]]))); }

  function paint() {
    const s = app.get(), d = s.data;
    const bad = s.status === "error" || s.status === "stale";
    conn.className = "conn" + (bad ? " bad" : s.status === "loading" ? " loading" : "");
    fill(conn, ...[h("span", { class: "dot" }), ...(bad ? [h("span", { class: "txt" }, "Disconnected")] : d ? [h("span", { class: "txt" }, d.database), h("span", { class: "sub txt" }, d.warehouse)] : [h("span", { class: "txt" }, "Connecting")]),
      bad ? h("span", { class: "retry", role: "button", tabindex: 0, onclick: (e) => { e.stopPropagation(); app.load(true).catch(() => {}); }, onkeydown: (e) => e.key === "Enter" && e.target.click() }, "Retry") : null].filter(Boolean));
    if (d) { avatar.textContent = initials(d.user); avatar.title = d.user; nav.querySelector("#nav-count").textContent = count(d.templates.filter((t) => t.status !== "archived").length); }
  }
  app.subscribe(paint); paint();

  return {
    view, el,
    setRoute(route) {
      nav.querySelectorAll(".nav-item[data-view]").forEach((a) => (ACTIVE[route.view] === a.dataset.view ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
      el.dataset.mobile = ""; el.dataset.area = route.view;
    },
    setCrumbs(list) {
      fill(crumbs, ...list.flatMap((c, i) => [i ? h("span", { class: "sep", "aria-hidden": "true" }, icon("chevron-right", 14)) : null,
        c.href ? h("a", { href: c.href }, c.label) : h("span", { class: i === list.length - 1 ? "cur" : "", "aria-current": i === list.length - 1 ? "page" : null }, c.label)]).filter(Boolean));
      const last = list[list.length - 1]; document.title = (last ? last.label + " - " : "") + "PDF Studio";
    },
    setFlush(on) { view.classList.toggle("flush", on); },
  };
}

function brandMark() {
  const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg");
  s.setAttribute("viewBox", "0 0 32 32"); s.setAttribute("class", "brand-mark"); s.setAttribute("aria-hidden", "true");
  s.innerHTML = '<rect width="32" height="32" rx="8" fill="#2563eb"/><path d="M10 7h8.5L24 12.5V25a1 1 0 01-1 1H10a1 1 0 01-1-1V8a1 1 0 011-1z" fill="#fff"/><path d="M18.5 7v4.5a1 1 0 001 1H24" fill="#b9cdfa"/><path d="M12.5 17h8M12.5 20.5h8M12.5 24h4.5" stroke="#2563eb" stroke-width="1.6" stroke-linecap="round"/>';
  return s;
}
