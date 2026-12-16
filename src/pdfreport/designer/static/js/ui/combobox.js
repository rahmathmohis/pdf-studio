// A type-to-search choice box: type to narrow the list, arrows + Enter to pick, Esc to close.
import { h } from "./dom.js";

const MAX_SHOWN = 100;
/** Pure: the text shown for a choice. */
export const optionText = (o) => (o.label === o.value || !o.label ? String(o.value) : `${o.label} (${o.value})`);
/** Pure: choices whose label or value contains every typed word (any case). */
export function matchOptions(options, query) {
  const words = String(query || "").toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return options;
  return options.filter((o) => { const t = (optionText(o) + " " + o.value).toLowerCase(); return words.every((w) => t.includes(w)); });
}

/**
 * combobox({ id, label, options, value, anyLabel, placeholder, disabled, onPick(value) }) -> element
 * `anyLabel` adds a first choice that clears the value (omit it for a required filter).
 */
export function combobox({ id, label, options, value = "", anyLabel = "", placeholder = "", disabled = false, onPick }) {
  const all = anyLabel ? [{ value: "", label: anyLabel }, ...options] : options;
  const current = all.find((o) => o.value === value);
  const shown = () => (current && current.value !== "" ? optionText(current) : "");
  const input = h("input", { id, type: "text", role: "combobox", autocomplete: "off", spellcheck: false, disabled, value: shown(), placeholder,
    "aria-label": label, "aria-expanded": "false", "aria-autocomplete": "list", "aria-controls": id + "-list" });
  const list = h("div", { id: id + "-list", role: "listbox", class: "combo-list", hidden: true });
  const wrap = h("div", { class: "combobox" + (disabled ? " is-disabled" : "") }, input, list);
  let found = [], at = -1;

  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); at = -1; };
  const mark = (i) => {
    at = i;
    [...list.querySelectorAll("[role=option]")].forEach((el, k) => { el.classList.toggle("on", k === i); el.setAttribute("aria-selected", String(k === i)); if (k === i) { input.setAttribute("aria-activedescendant", el.id); el.scrollIntoView({ block: "nearest" }); } });
  };
  const pick = (o) => { input.value = o.value === "" ? "" : optionText(o); close(); if (o.value !== value) onPick && onPick(o.value); };
  const draw = (query) => {
    found = matchOptions(all, query);
    list.replaceChildren(...found.slice(0, MAX_SHOWN).map((o, i) => {
      const b = h("div", { id: `${id}-o${i}`, role: "option", class: "combo-opt" + (o.value === value ? " cur" : "") + (o.value === "" ? " any" : ""), "aria-selected": "false" }, o.value === "" ? o.label : optionText(o));
      b.addEventListener("mousedown", (e) => { e.preventDefault(); pick(o); });
      return b;
    }));
    if (!found.length) list.append(h("div", { class: "combo-empty", role: "option", "aria-disabled": "true" }, `No match for "${query}"`));
    if (found.length > MAX_SHOWN) list.append(h("div", { class: "combo-foot" }, `${MAX_SHOWN} of ${found.length} shown · type to narrow`));
    list.hidden = false; input.setAttribute("aria-expanded", "true");
    mark(found.length ? Math.max(0, found.slice(0, MAX_SHOWN).findIndex((o) => o.value === value)) : -1);
  };
  input.addEventListener("focus", () => { input.select(); draw(""); });
  input.addEventListener("click", () => { if (list.hidden) draw(""); });
  input.addEventListener("input", () => draw(input.value));
  input.addEventListener("blur", () => { close(); input.value = shown(); });
  input.addEventListener("keydown", (e) => {
    const n = Math.min(found.length, MAX_SHOWN);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (list.hidden) return draw(""); if (n) mark((at + (e.key === "ArrowDown" ? 1 : n - 1)) % n); }
    else if (e.key === "Enter") { if (!list.hidden && found[at]) { e.preventDefault(); pick(found[at]); } }
    else if (e.key === "Escape") { if (!list.hidden) { e.stopPropagation(); close(); input.value = shown(); } }
  });
  return wrap;
}
