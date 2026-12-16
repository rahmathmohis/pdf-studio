// The picture on a template card: skeleton while rendering, the page when ready, an illustration when there is none.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { loadThumb } from "../core/thumbs.js";

const blankPage = () => {
  const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg");
  s.setAttribute("viewBox", "0 0 120 150"); s.setAttribute("class", "blank-art"); s.setAttribute("aria-hidden", "true");
  s.innerHTML = '<rect x="12" y="8" width="96" height="134" rx="5" fill="#fff" stroke="#c8cfda"/><rect x="24" y="22" width="40" height="7" rx="2" fill="#dde2ea"/><rect x="24" y="38" width="72" height="4" rx="2" fill="#e8ebf0"/><rect x="24" y="48" width="72" height="4" rx="2" fill="#e8ebf0"/><rect x="24" y="58" width="52" height="4" rx="2" fill="#e8ebf0"/><rect x="24" y="76" width="72" height="34" rx="3" fill="#f1f3f7" stroke="#e1e5ec"/><rect x="24" y="118" width="30" height="4" rx="2" fill="#e8ebf0"/>';
  return s;
};

/** Returns {el, stop}. `scope` collects stop functions so a view can clean up on unmount. */
export function thumb(t, scope, { lazy = true } = {}) {
  const stack = Math.min(Math.max((t.pages || 1) - 1, 0), 2);
  const sheet = h("div", { class: "sheet stack-" + stack });
  const desk = h("div", { class: "desk" }, sheet);
  let stop = () => {}, started = false;
  const show = (st) => {
    if (st.state === "ready") { fill(sheet, Object.assign(h("img", { alt: `First page of ${t.title}`, draggable: false }), { src: st.url })); sheet.classList.remove("loading"); }
    else if (st.state === "none") { fill(sheet, blankPage(), h("div", { class: "thumb-note" }, t.status === "broken" ? "Template has errors" : st.timedOut ? "Preview timed out" : "No preview yet")); sheet.classList.remove("loading"); }
    else if (!sheet.classList.contains("loading") || !sheet.firstChild) {
      sheet.classList.add("loading");
      fill(sheet, h("div", { class: "thumb-skel" }, h("div", { class: "skel", style: { height: "9px", width: "46%" } }), h("div", { class: "skel", style: { height: "6px" } }), h("div", { class: "skel", style: { height: "6px" } }),
        h("div", { class: "skel", style: { height: "6px", width: "70%" } }), h("div", { class: "skel", style: { height: "54px", marginTop: "10px" } }), h("div", { class: "skel", style: { height: "6px", width: "40%", marginTop: "auto" } })),
        h("div", { class: "thumb-note", role: "status" }, h("span", { class: "spinner" }), "Rendering preview"));
    }
  };
  const begin = () => { if (started) return; started = true; if (!t.etag || t.status === "archived") return show({ state: "none" }); stop = loadThumb(t.name, t.etag, show); };
  show({ state: "pending" });
  if (lazy && "IntersectionObserver" in window) {
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { io.disconnect(); begin(); } }, { rootMargin: "200px" });
    io.observe(desk); scope.push(() => { io.disconnect(); stop(); });
  } else { begin(); scope.push(() => stop()); }
  return desk;
}
