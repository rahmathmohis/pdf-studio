// Grid, pan, precision overlays, z-order and section views.
import { h, toast } from "./dom.js";
import { S, frame, findComponent, allComponents, emit } from "./state.js";
import { command, batch, send } from "./commands.js";

let chrome;
const collapsed = new Set();
const fmt = value => Number(value || 0).toFixed(2).replace(/\.00$/, "");

function paint() {
  if (!chrome) return;
  chrome.grid.hidden = !S.grid.visible;
  chrome.rulers.hidden = !S.grid.rulers;
  chrome.gridBtn.setAttribute("aria-pressed", String(S.grid.visible));
  chrome.rulerBtn.setAttribute("aria-pressed", String(S.grid.rulers));
  chrome.snapBtn.setAttribute("aria-pressed", String(S.grid.snap));
  chrome.wrap.classList.toggle("is-pan-tool", S.tool === "pan");
  chrome.pan.setAttribute("aria-pressed", String(S.tool === "pan"));
  chrome.select.setAttribute("aria-pressed", String(S.tool === "select"));
}
export function setCanvasTool(tool) { S.tool = tool; paint(); emit("canvas:tool", tool); }

export function refreshPrecision() {
  if (!chrome) return;
  const selected = (S.selCids || []).map(findComponent).filter(item => item && frame(item.comp));
  if (!selected.length) chrome.hud.textContent = S.tool === "pan" ? "Pan" : "Select";
  else if (selected.length === 1) {
    const point = frame(selected[0].comp);
    chrome.hud.textContent = `x ${fmt(point.x)}  y ${fmt(point.y)}  ·  w ${fmt(point.w)}  h ${fmt(point.h)} pt`;
  } else chrome.hud.textContent = `${selected.length} selected`;
  paint();
  const doc = chrome.iframe.contentDocument;
  for (const found of allComponents()) {
    if (found.comp.kind !== "section") continue;
    const element = doc?.querySelector(`[data-cid="${CSS.escape(found.comp.id)}"]`);
    element?.classList.toggle("precision-collapsed", collapsed.has(found.comp.id));
  }
}

function button(label, text, run) {
  return h("button", { type: "button", class: "precision-tool", title: label, "aria-label": label, "aria-pressed": "false", onclick: run }, text);
}
export function initCanvasPrecision(container, iframe) {
  const zoombar = container.querySelector(".zoombar");
  const wrap = container.querySelector(".canvas-wrap");
  const host = container.querySelector(".canvas-holder");
  if (!zoombar || !wrap || !host) return;
  const select = button("Select tool", "V", () => setCanvasTool("select"));
  const pan = button("Pan canvas", "H", () => setCanvasTool("pan"));
  const gridBtn = button("Toggle layout grid", "▦", () => { S.grid.visible = !S.grid.visible; paint(); });
  const rulerBtn = button("Toggle rulers", "↔", () => { S.grid.rulers = !S.grid.rulers; paint(); });
  const snapBtn = button("Snap to grid and smart guides", "⌁", () => { S.grid.snap = !S.grid.snap; paint(); });
  zoombar.append(h("div", { class: "precision-tools zb-group" }, select, pan, gridBtn, rulerBtn, snapBtn));
  const hud = h("output", { class: "coordinate-hud", "aria-label": "Selected coordinates and dimensions", "aria-live": "polite" });
  zoombar.append(hud);
  const grid = h("div", { class: "precision-grid", hidden: true, "aria-hidden": "true" });
  const rulers = h("div", { class: "precision-rulers", hidden: true, "aria-hidden": "true" },
    h("div", { class: "precision-ruler-x" }), h("div", { class: "precision-ruler-y" }), h("span", { class: "ruler-origin" }, "0"));
  host.append(grid, rulers);
  let gesture = null;
  wrap.addEventListener("pointerdown", event => {
    if (S.tool !== "pan" || event.button !== 0) return;
    event.preventDefault();
    wrap.setPointerCapture?.(event.pointerId);
    gesture = { x: event.clientX, y: event.clientY, left: wrap.scrollLeft, top: wrap.scrollTop };
  }, true);
  wrap.addEventListener("pointermove", event => {
    if (!gesture) return;
    wrap.scrollLeft = gesture.left - (event.clientX - gesture.x);
    wrap.scrollTop = gesture.top - (event.clientY - gesture.y);
  }, true);
  wrap.addEventListener("pointerup", () => { gesture = null; }, true);
  wrap.addEventListener("pointercancel", () => { gesture = null; }, true);
  chrome = { select, pan, gridBtn, rulerBtn, snapBtn, grid, rulers, hud, wrap, host, iframe };
  S.onCanvasGeometry = refreshPrecision;
  refreshPrecision();
  S.canvasZoom = 1;
}

export async function zOrderSelection(direction) {
  const selected = (S.selCids || []).map(findComponent).filter(item => item && !item.comp.locked);
  if (!selected.length) return toast("Select unlocked components to change their layer", "warn");
  const parentOf = item => item.path.slice(0, item.path.lastIndexOf("/"));
  const parent = parentOf(selected[0]);
  if (selected.some(item => parentOf(item) !== parent)) return toast("Layer ordering needs one container", "warn");
  const ids = new Set(selected.map(item => item.comp.id));
  const siblings = allComponents().filter(item => parentOf(item) === parent);
  const boundary = direction > 0 ? siblings.at(-1) : siblings[0];
  if (ids.has(boundary.comp.id)) return;
  const ordered = [...selected].sort((a, b) => direction > 0
    ? Number(b.path.split("/").at(-1)) - Number(a.path.split("/").at(-1))
    : Number(a.path.split("/").at(-1)) - Number(b.path.split("/").at(-1)));
  const edits = ordered.map(item => {
    const index = Number(item.path.split("/").at(-1));
    return command("MoveComponent", { from: { parent, index }, to: { parent, index: index + direction } });
  });
  await send(batch(edits));
  emit("canvas:layer", direction);
}
export function toggleSectionCollapse(cid = S.selCid) {
  if (!findComponent(cid)) return;
  collapsed.has(cid) ? collapsed.delete(cid) : collapsed.add(cid);
  refreshPrecision();
}
export async function insertPrecision(type) {
  const { insertFromPalette } = await import("./palette.js");
  await insertFromPalette(type, () => {});
  setCanvasTool("select");
}
