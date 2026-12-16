// Sample-rows grid: sticky header, horizontal scroll, search within the sample, click a cell to copy it.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { emptyState } from "../ui/kit.js";

export const typeClass = (t) => (/NUMBER|FLOAT|INT|DECIMAL/i.test(t) ? "info" : /DATE|TIME/i.test(t) ? "warn" : "");
export const isNumeric = (t) => /NUMBER|FLOAT|INT|DECIMAL/i.test(t);
export const show = (v) => (v === null || v === undefined ? "" : typeof v === "object" ? JSON.stringify(v) : String(v));
export const matches = (row, needle) => !needle || row.some((v) => show(v).toLowerCase().includes(needle));

async function copy(text) {
  try { await navigator.clipboard.writeText(text); toast("Copied to clipboard."); }
  catch { const ta = Object.assign(document.createElement("textarea"), { value: text }); document.body.append(ta); ta.select(); try { document.execCommand("copy"); toast("Copied to clipboard."); } catch { toast("Copy is not allowed here.", "error"); } ta.remove(); }
}

export function gridView(sample) {
  let needle = "";
  const wrap = h("div", { class: "grid-scroll", tabindex: 0, role: "region", "aria-label": "Sample rows" }), note = h("span", { class: "muted small num", role: "status" });
  const num = sample.columns.map((c) => isNumeric(c.type));
  function paint() {
    const rows = sample.rows.filter((r) => matches(r, needle));
    note.textContent = needle ? `${rows.length} of ${sample.rows.length} rows match` : `${sample.rows.length} ${sample.rows.length === 1 ? "row" : "rows"}`;
    fill(wrap, rows.length ? h("table", { class: "dgrid" }, h("thead", {}, h("tr", {}, h("th", { class: "rn" }, ""), ...sample.columns.map((c, i) => h("th", { class: num[i] ? "r" : "", title: c.type }, h("span", { class: "cn" }, c.name), h("span", { class: "ct" }, c.type.toLowerCase()))))),
      h("tbody", {}, ...rows.map((r, ri) => h("tr", {}, h("td", { class: "rn num" }, String(ri + 1)), ...r.map((v, i) => { const t = show(v);
        return h("td", { class: (num[i] ? "r num " : "") + (v === null ? "nul" : ""), tabindex: -1, title: t ? "Click to copy" : "", onclick: () => t && copy(t), onkeydown: (e) => e.key === "Enter" && t && copy(t) }, v === null ? "null" : t); }))))) : emptyState({ ico: "search", title: "No rows match", body: "Clear the search to see the whole sample." }));
  }
  paint();
  return h("div", {}, h("div", { class: "grid-tools" }, h("div", { class: "input-icon" }, icon("search", 16), h("input", { type: "search", placeholder: "Search within these rows", "aria-label": "Search within the sample", autocomplete: "off", oninput: (e) => { needle = e.target.value.toLowerCase(); paint(); } })),
    note, h("span", { class: "grow" }), h("span", { class: "hint" }, "Click a cell to copy it")), wrap);
}
