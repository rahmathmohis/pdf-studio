// Dashboard pieces for the library: animated hero, colourful KPI tiles, library-mix charts. Pure DOM/SVG, no libraries.
import { h } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { href } from "../core/router.js";
import { count } from "../core/format.js";

const NS = "http://www.w3.org/2000/svg";
const svg = (tag, attrs = {}, ...kids) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); e.append(...kids); return e; };
const reduced = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** One stable colour per category, so a category looks the same on cards, chips and charts. */
export const HUES = [["#2563eb", "#eaf0fe"], ["#0f766e", "#dcf5f1"], ["#c2410c", "#fdeadb"], ["#7c3aed", "#efe7fd"], ["#be185d", "#fce7f1"], ["#4d7c0f", "#eaf5d6"]];
export const hueOf = (name) => { let n = 0; for (const c of String(name || "General")) n = (n * 31 + c.charCodeAt(0)) >>> 0; return HUES[n % HUES.length]; };

export const greeting = (d = new Date()) => { const hr = d.getHours(); return hr < 5 ? "Working late" : hr < 12 ? "Good morning" : hr < 18 ? "Good afternoon" : "Good evening"; };

/** Count a number up from zero once, easing out. Respects reduced motion. */
export function countUp(el, to, ms = 900) {
  if (reduced() || !Number.isFinite(to) || to < 2) { el.textContent = count(to); return; }
  const t0 = performance.now();
  const step = (t) => { const k = Math.min(1, (t - t0) / ms); el.textContent = count(Math.round(to * (1 - Math.pow(1 - k, 3)))); if (k < 1 && el.isConnected) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}

/** Animated scene: report pages with drawing charts floating over a gradient. */
function scene() {
  const bars = [38, 62, 46, 80, 58, 92].map((v, i) => svg("rect", { x: 10 + i * 17, y: 100 - v, width: 11, height: v, rx: 2.5, class: "hb", style: `--d:${i * 90}ms` }));
  const page = (cls, ...kids) => svg("g", { class: "hp " + cls }, svg("rect", { width: 120, height: 150, rx: 8, fill: "#fff", opacity: ".96" }), ...kids);
  const lines = (y) => [0, 1, 2].map((i) => svg("rect", { x: 12, y: y + i * 9, width: i === 2 ? 50 : 96, height: 4, rx: 2, fill: "#d5dcea" }));
  return svg("svg", { viewBox: "0 0 420 220", class: "hero-art", "aria-hidden": "true", focusable: "false" },
    svg("defs", {}, svg("linearGradient", { id: "hg", x1: 0, x2: 1 }, svg("stop", { offset: 0, "stop-color": "#60a5fa" }), svg("stop", { offset: 1, "stop-color": "#34d399" }))),
    svg("circle", { cx: 330, cy: 60, r: 70, fill: "#fff", opacity: ".08", class: "hc" }), svg("circle", { cx: 80, cy: 190, r: 50, fill: "#fff", opacity: ".07", class: "hc b" }),
    page("p1", svg("rect", { x: 12, y: 14, width: 60, height: 7, rx: 3.5, fill: "url(#hg)" }), ...lines(32), svg("g", { transform: "translate(6,12)" }, ...bars.slice(0, 6).map((b) => b.cloneNode()))),
    page("p2", svg("rect", { x: 12, y: 14, width: 44, height: 7, rx: 3.5, fill: "#f59e0b" }), ...lines(32), svg("polyline", { points: "12,128 36,110 58,118 84,92 108,100", fill: "none", stroke: "url(#hg)", "stroke-width": 3, "stroke-linecap": "round", "stroke-linejoin": "round", class: "hl" })),
    page("p3", svg("rect", { x: 12, y: 14, width: 52, height: 7, rx: 3.5, fill: "#a78bfa" }), ...[0, 1, 2, 3].map((i) => svg("rect", { x: 12, y: 36 + i * 18, width: 96, height: 12, rx: 3, fill: i % 2 ? "#eef2f9" : "#dde6f7" }))));
}

export function hero(d, { onNew }) {
  const n = d.templates.filter((t) => t.status !== "archived").length;
  return h("section", { class: "hero", "aria-label": "Welcome" },
    h("div", { class: "hero-copy" }, h("span", { class: "hero-eyebrow" }, icon("sparkle", 14), greeting()),
      h("h1", {}, "Build report pages that look right the first time"),
      h("p", {}, `${n} ${n === 1 ? "template" : "templates"} ready. Pick one to edit its pages, or start a new report from a ready-made layout.`),
      h("div", { class: "hero-actions" }, h("button", { class: "btn hero-btn primary", onclick: onNew }, icon("plus", 16), "New template"),
        h("a", { class: "btn hero-btn", href: href("generate") }, icon("generate", 16), "Generate a PDF"), h("a", { class: "btn hero-btn ghost", href: href("studio") }, icon("studio", 16), "Open Studio"))),
    scene());
}

const TILES = [
  { key: "templates", label: "Templates", ico: "templates", c: "#2563eb", bg: "#eaf0fe", sub: (t) => (t.archived ? `${t.archived} archived` : "In the library"), val: (t) => t.templates, frac: (t) => (t.templates + t.archived ? t.templates / (t.templates + t.archived) : 0) },
  { key: "published", label: "Published", ico: "check", c: "#0b7a43", bg: "#e1f5ea", sub: (t) => (t.broken ? `${t.broken} broken` : "Live today"), val: (t) => t.published, frac: (t) => (t.templates ? t.published / t.templates : 0) },
  { key: "drafts", label: "With drafts", ico: "edit", c: "#b45309", bg: "#fdf0d5", sub: (t) => (t.drafts ? "Unpublished page edits" : "Nothing pending"), val: (t) => t.drafts, frac: (t) => (t.templates ? t.drafts / t.templates : 0) },
  { key: "providers", label: "Providers with data", ico: "database", c: "#7c3aed", bg: "#efe7fd", sub: (t) => `${count(t.interimProviders)} interim, ${count(t.informationalProviders)} informational`, val: (t) => t.providers, frac: (t) => (t.providers ? t.interimProviders / t.providers : 0) },
];

export function kpiTiles(t, host) {
  const first = !host.dataset.counted;
  host.dataset.counted = "1";
  return TILES.map((x) => {
    const num = h("div", { class: "kpi-n num" }, count(x.val(t)));
    if (first) countUp(num, x.val(t));
    return h("div", { class: "kpi", style: { "--c": x.c, "--cb": x.bg } }, h("span", { class: "kpi-ico" }, icon(x.ico, 18)),
      h("div", { class: "kpi-l" }, x.label), num, h("div", { class: "kpi-s" }, x.sub(t)),
      h("div", { class: "kpi-bar", role: "presentation" }, h("span", { style: { width: Math.max(4, Math.round(x.frac(t) * 100)) + "%" } })));
  });
}

/** Donut of template status plus category bars. Segments are real counts. */
export function mixCard(templates) {
  const live = templates.filter((t) => t.status !== "archived");
  const parts = [["published", "Published", "#16a34a"], ["draft", "Has drafts", "#f59e0b"], ["broken", "Broken", "#dc2626"]].map(([k, l, c]) => [l, c, live.filter((t) => t.status === k).length]);
  const total = parts.reduce((a, p) => a + p[2], 0), R = 38, C = 2 * Math.PI * R;
  let off = 0;
  const donut = svg("svg", { viewBox: "0 0 100 100", class: "donut", role: "img", "aria-label": parts.map((p) => `${p[2]} ${p[0]}`).join(", ") }, svg("circle", { cx: 50, cy: 50, r: R, fill: "none", stroke: "#eceff4", "stroke-width": 14 }),
    ...parts.filter((p) => p[2]).map(([, c, n], i) => { const len = (n / total) * C, e = svg("circle", { cx: 50, cy: 50, r: R, fill: "none", stroke: c, "stroke-width": 14, "stroke-dasharray": `${len} ${C - len}`, "stroke-dashoffset": -off, transform: "rotate(-90 50 50)", class: "seg", style: `--d:${i * 120}ms` }); off += len; return e; }),
    svg("text", { x: 50, y: 53, "text-anchor": "middle", class: "donut-n" }, String(total)), svg("text", { x: 50, y: 66, "text-anchor": "middle", class: "donut-l" }, "templates"));
  const cats = new Map();
  for (const t of live) cats.set(t.category || "General", (cats.get(t.category || "General") || 0) + 1);
  const max = Math.max(1, ...cats.values());
  return h("section", { class: "card side-card" }, h("div", { class: "card-head" }, icon("layers", 18), h("h2", {}, "Library mix")),
    h("div", { class: "mix" }, total ? donut : h("div", { class: "empty" }, "No templates yet."),
      h("ul", { class: "legend" }, ...parts.map(([l, c, n]) => h("li", {}, h("i", { style: { background: c } }), l, h("b", { class: "num" }, String(n)))))),
    cats.size ? h("div", { class: "cat-bars" }, ...[...cats].sort((a, b) => b[1] - a[1]).map(([name, n]) => { const [c, bg] = hueOf(name);
      return h("div", { class: "cat-bar", style: { "--c": c, "--cb": bg } }, h("span", { class: "cat-n" }, name), h("span", { class: "cat-track" }, h("span", { style: { width: (n / max) * 100 + "%" } })), h("b", { class: "num" }, String(n))); })) : null);
}
