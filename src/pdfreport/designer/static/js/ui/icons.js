// Inline SVG icon sprite, written for this app (24 px grid, 1.7 px round stroke). Nothing is fetched.
const A = (d) => `<path d="${d}"/>`;
const SET = {
  templates: A("M8 3h9a2 2 0 012 2v12") + '<rect x="4" y="6" width="12" height="15" rx="2"/>' + A("M8 11h4M8 15h4"),
  studio: '<rect x="3" y="4" width="18" height="16" rx="2"/>' + A("M9 4v16M9 10h12"),
  generate: A("M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z") + A("M14 3v5h5M12 11v6M9.5 14.5L12 17l2.5-2.5"),
  validate: A("M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6z") + A("M9 12l2.2 2.2L15.5 10"),
  data: '<ellipse cx="12" cy="6" rx="8" ry="3"/>' + A("M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"),
  assets: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.7"/>' + A("M21 16l-5-5-9 9"),
  search: '<circle cx="11" cy="11" r="7"/>' + A("M20 20l-3.6-3.6"),
  plus: A("M12 5v14M5 12h14"), minus: A("M5 12h14"), x: A("M6 6l12 12M18 6L6 18"), check: A("M5 12.5l4.5 4.5L19 7"),
  "chevron-right": A("M9 6l6 6-6 6"), "chevron-down": A("M6 9l6 6 6-6"), "chevron-up": A("M6 15l6-6 6 6"), "chevron-left": A("M15 6l-6 6 6 6"),
  "chevrons-left": A("M11 7l-5 5 5 5M18 7l-5 5 5 5"),
  grid: '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
  list: A("M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"),
  more: A("M5 12h.01M12 12h.01M19 12h.01"),
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/>' + A("M5 15V6a2 2 0 012-2h9"),
  archive: '<rect x="3" y="4" width="18" height="5" rx="1.5"/>' + A("M5 9v9a2 2 0 002 2h10a2 2 0 002-2V9M10 13h4"),
  restore: A("M4 12a8 8 0 108-8 8 8 0 00-5.7 2.4L4 9M4 4v5h5"),
  external: A("M14 4h6v6M20 4l-9 9M18 14v4a2 2 0 01-2 2H6a2 2 0 01-2-2V8a2 2 0 012-2h4"),
  download: A("M12 4v11M7.5 10.5L12 15l4.5-4.5M5 20h14"), upload: A("M12 16V5M7.5 9.5L12 5l4.5 4.5M5 20h14"),
  alert: A("M12 4l9.5 16h-19z") + A("M12 10v4.5M12 17.5h.01"), info: '<circle cx="12" cy="12" r="9"/>' + A("M12 11v5M12 8h.01"),
  undo: A("M9 14L4 9l5-5") + A("M4 9h10.5a5.5 5.5 0 010 11H11"), redo: A("M15 14l5-5-5-5") + A("M20 9H9.5a5.5 5.5 0 000 11H13"),
  save: A("M5 4h11l3 3v12a1 1 0 01-1 1H6a1 1 0 01-1-1z") + A("M8 4v5h7V4M8 20v-6h8v6"),
  eye: A("M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z") + '<circle cx="12" cy="12" r="3"/>',
  trash: A("M4 7h16M10 11v6M14 11v6M6 7l1 12a1 1 0 001 1h8a1 1 0 001-1l1-12M9 7V4h6v3"),
  sparkle: A("M12 3l2 5.5L19.5 10 14 12l-2 5.5L10 12 4.5 10 10 8.5z") + A("M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"),
  "panel-left": '<rect x="3" y="4" width="18" height="16" rx="2"/>' + A("M9 4v16"), "panel-right": '<rect x="3" y="4" width="18" height="16" rx="2"/>' + A("M15 4v16"),
  refresh: A("M20 11a8 8 0 00-14-4.5L4 9M4 4v5h5M4 13a8 8 0 0014 4.5L20 15M20 20v-5h-5"),
  grip: A("M9 6h.01M9 12h.01M9 18h.01M15 6h.01M15 12h.01M15 18h.01"),
  "arrow-up": A("M12 19V5M6 11l6-6 6 6"), "arrow-down": A("M12 5v14M6 13l6 6 6-6"),
  clock: '<circle cx="12" cy="12" r="9"/>' + A("M12 7v5l3 2"),
  history: A("M3 12a9 9 0 109-9 9 9 0 00-6.4 2.7L3 8M3 3v5h5M12 8v4l3 2"),
  command: A("M9 6a3 3 0 10-3 3h12a3 3 0 10-3-3v12a3 3 0 103-3H6a3 3 0 103 3z"),
  keyboard: '<rect x="2" y="6" width="20" height="12" rx="2"/>' + A("M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"),
  menu: A("M4 6h16M4 12h16M4 18h16"), type: A("M5 7V5h14v2M12 5v14M9 19h6"),
  file: A("M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z") + A("M14 3v5h5"),
  edit: A("M4 20h4L19 9l-4-4L4 16z") + A("M13.5 6.5l4 4"), zap: A("M13 3L5 13.5h6L10 21l8-10.5h-6z"),
  filter: A("M4 5h16l-6 8v6l-4-2v-4z"), play: A("M7 4.5v15l12-7.5z"),
  layers: A("M12 3l9 5-9 5-9-5z") + A("M3 12.5l9 5 9-5M3 16.5l9 5 9-5"),
  table: '<rect x="3" y="4" width="18" height="16" rx="2"/>' + A("M3 10h18M3 15h18M9 10v10"),
  send: A("M4 12l16-8-6 16-3-7z"), sort: A("M8 5v14M4.5 15.5L8 19l3.5-3.5M16 19V5M12.5 8.5L16 5l3.5 3.5"),
  user: '<circle cx="12" cy="8" r="4"/>' + A("M4 20c1-4 4-6 8-6s7 2 8 6"), database: '<ellipse cx="12" cy="6" rx="8" ry="3"/>' + A("M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6"),
  history2: A("M9 14L4 9l5-5"), image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.7"/>' + A("M21 16l-5-5-9 9"),
  heading: A("M6 5v14M18 5v14M6 12h12"), paragraph: A("M4 6h16M4 10h16M4 14h10M4 18h13"), callout: '<rect x="3" y="5" width="18" height="14" rx="3"/>' + A("M7 10h10M7 14h6"),
  spacer: A("M12 3v6M9 6l3 3 3-3M12 21v-6M9 18l3-3 3 3M4 12h3M10 12h4M17 12h3"), divider: A("M4 12h16M7 8h.01M12 8h.01M17 8h.01M7 16h.01M12 16h.01M17 16h.01"),
  "chart-bar": A("M4 20h16") + '<rect x="5" y="11" width="3.5" height="9" rx="1"/><rect x="10.3" y="5" width="3.5" height="15" rx="1"/><rect x="15.5" y="9" width="3.5" height="11" rx="1"/>',
  "chart-area": A("M4 20h16M4 16l4-5 4 3 4-7 4 4v9H4z"), "chart-hbar": A("M4 4v16") + '<rect x="4" y="5" width="12" height="3.5" rx="1"/><rect x="4" y="10.3" width="16" height="3.5" rx="1"/><rect x="4" y="15.5" width="8" height="3.5" rx="1"/>',
  "chart-rect": '<rect x="3" y="4" width="18" height="16" rx="2"/>' + A("M3 9h18M3 14.5h18M9 4v16M15 4v16"),
  "chart-column": A("M4 20h16") + '<rect x="5" y="8" width="3.5" height="12" rx="1"/><rect x="10.3" y="4" width="3.5" height="16" rx="1"/><rect x="15.5" y="10" width="3.5" height="10" rx="1"/>',
  "chart-scatter": '<circle cx="5" cy="15" r="2"/><circle cx="12" cy="8" r="2"/><circle cx="19" cy="13" r="2"/>' + A("M3 21V4M3 21h18"),
  "chart-gauge": A("M4 17a8 8 0 0116 0M12 8.5V13M12 14.5h.01"),
  "chart-sparkline": A("M3 16l5-5 3 3 5-7") + '<circle cx="16" cy="7" r="1.6"/>',
  logo: '<circle cx="12" cy="12" r="9"/>' + A("M8 12l3 3 5-6"), star: A("M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"),
  donut: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.5"/>' + A("M12 4v4.5M20 12h-4.5"), folder: A("M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2z"), trend: A("M3 17l6-6 4 4 8-8M15 7h6v6"),
  help: '<circle cx="12" cy="12" r="9"/>' + A("M9.5 9.5a2.5 2.5 0 114 2c-.8.6-1.5 1-1.5 2M12 17h.01"),
};
const ALIAS = { left: "panel-left", right: "panel-right" };
const NS = "http://www.w3.org/2000/svg";

/** Insert the sprite once; every `icon()` refers to it with <use>. */
export function installIcons() {
  if (document.getElementById("icon-sprite")) return;
  const host = document.createElement("div");
  host.id = "icon-sprite"; host.setAttribute("aria-hidden", "true"); host.style.cssText = "position:absolute;width:0;height:0;overflow:hidden";
  host.innerHTML = `<svg xmlns="${NS}">${Object.entries(SET).map(([k, v]) => `<symbol id="i-${k}" viewBox="0 0 24 24">${v}</symbol>`).join("")}</svg>`;
  document.body.prepend(host);
}

export function icon(name, size, cls = "") {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("class", `ico ${cls}`.trim()); svg.setAttribute("aria-hidden", "true"); svg.setAttribute("focusable", "false");
  if (size) { svg.setAttribute("width", size); svg.setAttribute("height", size); svg.style.width = size + "px"; svg.style.height = size + "px"; }
  const use = document.createElementNS(NS, "use");
  use.setAttribute("href", `#i-${ALIAS[name] || name}`);
  svg.append(use);
  return svg;
}
export const hasIcon = (n) => n in SET;
