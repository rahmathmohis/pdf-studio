import { h } from "./dom.js";
import { icon } from "./icons.js";

let open = null;
export const closeMenu = () => open && open();

/**
 * Show a menu under `anchor`. items: [{label, icon?, hint?, danger?, disabled?, onclick} | {sep:true} | {heading}].
 * Arrow keys move, Enter picks, Escape closes and returns focus to the anchor.
 */
export function showMenu(anchor, items, { align = "right" } = {}) {
  closeMenu();
  const entries = items.filter(Boolean);
  const el = h("div", { class: "menu-pop", role: "menu" }, ...entries.map((it) => it.sep ? h("div", { class: "menu-sep", role: "separator" })
    : it.heading ? h("div", { class: "menu-label" }, it.heading)
      : h("button", { class: "menu-item" + (it.danger ? " danger" : ""), role: "menuitem", disabled: it.disabled, onclick: () => { close(); it.onclick && it.onclick(); } },
        it.icon ? icon(it.icon, 16) : null, h("span", {}, it.label), it.hint ? h("small", {}, it.hint) : null)));
  document.body.append(el);
  const r = anchor.getBoundingClientRect(), w = el.offsetWidth, hgt = el.offsetHeight;
  const left = align === "right" ? Math.min(r.right - w, innerWidth - w - 8) : Math.min(r.left, innerWidth - w - 8);
  el.style.left = Math.max(8, left) + "px";
  el.style.top = (r.bottom + hgt + 12 > innerHeight && r.top > hgt ? r.top - hgt - 6 : r.bottom + 6) + "px";
  anchor.setAttribute("aria-expanded", "true");
  const buttons = () => [...el.querySelectorAll(".menu-item:not([disabled])")];
  const onKey = (e) => {
    const b = buttons(), i = b.indexOf(document.activeElement);
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); anchor.focus(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); b[(i + 1) % b.length].focus(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); b[(i - 1 + b.length) % b.length].focus(); }
    else if (e.key === "Tab") close();
  };
  const onDown = (e) => { if (!el.contains(e.target) && !anchor.contains(e.target)) close(); };
  function close() { el.remove(); anchor.removeAttribute("aria-expanded"); document.removeEventListener("keydown", onKey, true); document.removeEventListener("mousedown", onDown, true); window.removeEventListener("resize", close); if (open === close) open = null; }
  document.addEventListener("keydown", onKey, true); document.addEventListener("mousedown", onDown, true); window.addEventListener("resize", close);
  open = close;
  buttons()[0]?.focus();
  return close;
}

/** A "more" button that opens `itemsFn()`'s menu. */
export const menuButton = (label, itemsFn, cls = "btn ghost icon small") =>
  h("button", { class: cls, "aria-label": label, title: label, "aria-haspopup": "menu", onclick: (e) => { e.stopPropagation(); showMenu(e.currentTarget, itemsFn()); } }, icon("more", 18));
