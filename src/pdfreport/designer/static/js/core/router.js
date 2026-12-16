// Hash routing: "#/t/interim?x=1" -> {view: "template", params: {name: "interim"}, query}. The view table is data, so a new view is one line.
export const ROUTES = [
  { view: "templates", match: (p) => p.length === 0 },
  { view: "template", match: (p) => p[0] === "t" && p.length === 2, params: (p) => ({ name: p[1] }) },
  { view: "studio", match: (p) => p[0] === "studio" && p.length <= 2, params: (p) => ({ sub: p[1] || "" }) },
  { view: "generate", match: (p) => p[0] === "generate" && p.length <= 2, params: (p) => ({ template: p[1] || "" }) },
  { view: "data", match: (p) => p[0] === "data" && p.length <= 2, params: (p) => ({ table: p[1] || "" }) },
  { view: "validate", match: (p) => p[0] === "validate" && p.length <= 2, params: (p) => ({ template: p[1] || "" }) },
  { view: "assets", match: (p) => p[0] === "assets" && p.length === 1 },
];

export function parseHash(hash) {
  const raw = String(hash || "").replace(/^#\/?/, "");
  const [path, qs = ""] = raw.split("?");
  const segments = path.split("/").filter(Boolean).map((s) => { try { return decodeURIComponent(s); } catch { return s; } });
  return { segments, query: new URLSearchParams(qs) };
}

export function resolve(hash) {
  const { segments, query } = parseHash(hash);
  const r = ROUTES.find((x) => x.match(segments));
  return r ? { view: r.view, params: r.params ? r.params(segments) : {}, query, hash: String(hash || "") } : { view: "notfound", params: {}, query, hash: String(hash || "") };
}
export const href = (...parts) => "#/" + parts.filter((p) => p !== "" && p !== null && p !== undefined).map((p) => encodeURIComponent(p)).join("/");
export const withQuery = (h, q) => { const s = new URLSearchParams(q).toString(); return s ? `${h}?${s}` : h; };

/** The runtime: loads a view module, mounts it, and lets it veto leaving (unsaved edits). */
export function createRouter({ outlet, load, onRoute, context = {} }) {
  let current = null, token = 0, lastHash = location.hash || "#/", reverting = false;

  async function go() {
    if (reverting) { reverting = false; return; }
    const route = resolve(location.hash);
    if (current && current.api && current.api.canLeave) {
      let ok = true;
      try { ok = await current.api.canLeave(route); } catch { ok = true; }
      if (!ok) { reverting = true; location.hash = lastHash; return; }
    }
    lastHash = location.hash || "#/";
    if (current && current.api && current.api.update && current.route.view === route.view) {      // same view, new parameters: let it adapt without a rebuild
      current.route = route; onRoute && onRoute(route, true); current.api.update(route); return;
    }
    const mine = ++token;
    if (current && current.api && current.api.unmount) { try { current.api.unmount(); } catch (e) { console.error(e); } }
    outlet.replaceChildren(); outlet.className = "view";
    current = { route, api: null };
    onRoute && onRoute(route);
    try {
      const mod = await load(route.view);
      if (mine !== token) return;
      current.api = (await mod.mount(outlet, { ...context, route, params: route.params, query: route.query })) || {};
    } catch (e) { console.error(e); if (mine === token) outlet.replaceChildren(Object.assign(document.createElement("pre"), { textContent: String(e && e.stack || e), className: "screen" })); }
  }
  window.addEventListener("hashchange", go);
  return { start: go, reload: () => { lastHash = location.hash; return go(); }, get route() { return current && current.route; } };
}
