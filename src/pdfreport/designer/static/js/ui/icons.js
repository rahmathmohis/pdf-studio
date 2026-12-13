import { h } from "./dom.js";
const NS = "http://www.w3.org/2000/svg";
function svg(paths, size = 16) {
  const el = document.createElementNS(NS, "svg");
  el.setAttribute("viewBox", "0 0 20 20"); el.setAttribute("width", size); el.setAttribute("height", size);
  el.setAttribute("fill", "none"); el.setAttribute("stroke", "currentColor"); el.setAttribute("stroke-width", "1.7");
  el.setAttribute("stroke-linecap", "round"); el.setAttribute("stroke-linejoin", "round"); el.setAttribute("aria-hidden", "true");
  for (const d of paths) { const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); el.append(p); }
  return el;
}
const P = {
  undo: ["M7 5L3 9l4 4", "M3 9h9a5 5 0 010 10h-2"], redo: ["M13 5l4 4-4 4", "M17 9H8a5 5 0 000 10h2"],
  save: ["M4 3h10l3 3v11H4z", "M7 3v5h6V3", "M7 17v-5h6v5"], eye: ["M2 10s3-6 8-6 8 6 8 6-3 6-8 6-8-6-8-6z", "M10 12.5a2.5 2.5 0 100-5 2.5 2.5 0 000 5z"],
  plus: ["M10 4v12", "M4 10h12"], minus: ["M4 10h12"], trash: ["M4 6h12", "M8 6V4h4v2", "M6 6l1 11h6l1-11"], copy: ["M7 7h9v10H7z", "M4 13V3h9"],
  sparkle: ["M10 2l1.8 5.2L17 9l-5.2 1.8L10 16l-1.8-5.2L3 9l5.2-1.8z"], send: ["M3 10l14-7-5 14-2-6z"],
  left: ["M3 4h14v12H3z", "M8 4v12"], right: ["M3 4h14v12H3z", "M12 4v12"], list: ["M6 5h11", "M6 10h11", "M6 15h11", "M3 5h.01", "M3 10h.01", "M3 15h.01"],
  alert: ["M10 3l8 14H2z", "M10 8v4", "M10 14.5h.01"], check: ["M4 10l4 4 8-8"], x: ["M5 5l10 10", "M15 5L5 15"], refresh: ["M16 4v4h-4", "M4 16v-4h4", "M15 8a6 6 0 00-10-2", "M5 12a6 6 0 0010 2"],
  more: ["M5 10h.01", "M10 10h.01", "M15 10h.01"], keyboard: ["M2 5h16v10H2z", "M5 8h.01M8 8h.01M11 8h.01M14 8h.01", "M6 12h8"],
};
export const icon = (name, size) => h("span", { class: "ico", style: { display: "inline-flex" } }, svg(P[name] || P.more, size));
