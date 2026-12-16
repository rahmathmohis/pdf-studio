// Mouse-only controls: nothing here needs the keyboard. Each takes the current value and calls onchange(newValue) on every click.
import { h } from "./dom.js";

/** Colours offered first: the report's own blues, greys and zone colours, then white and black. */
export const PALETTE = ["#6495ED", "#0066CC", "#418cf0", "#33CC33", "#ADEBAD", "#FFDAC2", "#FF9999", "#FF0000", "#800000", "#F0F0F0", "#D3D3D3", "#C0C0C0", "#808080", "#696969", "#000000", "#FFFFFF"];
const NAMED = { white: "#ffffff", black: "#000000", red: "#ff0000", blue: "#0000ff", green: "#008000", gray: "#808080", grey: "#808080", lightgray: "#d3d3d3", lightgrey: "#d3d3d3" };
export const toHex = (c) => { const v = String(c ?? "").trim().toLowerCase(); return /^#[0-9a-f]{6}$/.test(v) ? v : NAMED[v] || null; };

const decimals = (step) => (String(step).split(".")[1] || "").length;
export const clamp = (v, min, max) => Math.min(max ?? Infinity, Math.max(min ?? -Infinity, v));

/** − value + : a number changed by clicking. Hold the button to repeat. */
export function stepper({ value, min, max, step = 1, unit = "", label = "", onchange }) {
  const digits = decimals(step);
  let cur = Number(value);
  if (!Number.isFinite(cur)) cur = min ?? 0;
  const out = h("output", { class: "stp-value tnum", "aria-live": "polite" });
  const show = () => { out.textContent = cur.toFixed(digits) + unit; dec.disabled = min != null && cur <= min; inc.disabled = max != null && cur >= max; };
  const move = (dir) => { cur = Number(clamp(cur + dir * step, min, max).toFixed(digits)); show(); onchange(cur); };
  const hold = (dir) => (e) => { e.preventDefault(); move(dir); let t = setTimeout(function again() { move(dir); t = setTimeout(again, 70); }, 380); const stop = () => { clearTimeout(t); removeEventListener("pointerup", stop); removeEventListener("pointerleave", stop); }; addEventListener("pointerup", stop); addEventListener("pointerleave", stop); };
  const dec = h("button", { type: "button", class: "stp-btn", "aria-label": `Less ${label}`.trim(), onpointerdown: hold(-1), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); move(-1); } } }, "−");
  const inc = h("button", { type: "button", class: "stp-btn", "aria-label": `More ${label}`.trim(), onpointerdown: hold(1), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); move(1); } } }, "+");
  show();
  return h("div", { class: "stp", role: "group", "aria-label": label || null }, dec, out, inc);
}

/** One of several fixed options, as buttons. options: [[value, label], ...] or plain values. */
export function chips({ value, options, onchange, label = "" }) {
  const norm = options.map((o) => (Array.isArray(o) ? o : [o, String(o) || "None"]));
  const box = h("div", { class: "chips pick-chips", role: "group", "aria-label": label || null });
  const draw = () => box.replaceChildren(...norm.map(([v, name]) => { const on = String(v).toLowerCase() === String(value ?? "").toLowerCase();
    return h("button", { type: "button", class: "chip pick-chip" + (on ? " on" : ""), "aria-pressed": String(on), onclick: () => { value = v; draw(); onchange(v); } }, name); }));
  draw();
  return box;
}

/** On / off. */
export function toggle({ value, onchange, label = "", onText = "On", offText = "Off" }) {
  let on = value === true || value === 1 || value === "1" || value === "true";
  const b = h("button", { type: "button", class: "tgl", role: "switch", "aria-label": label || null, onclick: () => { on = !on; draw(); onchange(on); } });
  const draw = () => { b.setAttribute("aria-checked", String(on)); b.classList.toggle("on", on); b.replaceChildren(h("span", { class: "tgl-knob" }), h("span", { class: "tgl-text" }, on ? onText : offText)); };
  draw();
  return b;
}

/** A colour chosen from swatches, or with the browser's own colour dialog (still only clicks). */
export function swatches({ value, onchange, label = "", palette = PALETTE }) {
  let cur = value;
  const box = h("div", { class: "sw", role: "group", "aria-label": label || null });
  const dialog = h("input", { type: "color", class: "sw-dialog", "aria-label": `${label} custom colour`.trim(), value: toHex(cur) || "#888888", oninput: (e) => set(e.target.value) });
  const set = (c) => { cur = c; draw(); onchange(c); };
  const draw = () => {
    const hex = toHex(cur), listed = palette.some((p) => p.toLowerCase() === hex);
    box.replaceChildren(...[...palette.map((p) => h("button", { type: "button", class: "sw-dot" + (p.toLowerCase() === hex ? " on" : ""), style: { background: p }, title: p, "aria-label": p, "aria-pressed": String(p.toLowerCase() === hex), onclick: () => set(p) })),
      ...(!listed && cur ? [h("button", { type: "button", class: "sw-dot on", style: { background: hex || "#ffffff" }, title: String(cur), "aria-label": String(cur), "aria-pressed": "true" })] : []),
      h("button", { type: "button", class: "sw-more", title: "Other colour…", onclick: () => { dialog.value = hex || "#888888"; dialog.click(); } }, "Other…"), dialog].filter(Boolean));
  };
  draw();
  return box;
}
