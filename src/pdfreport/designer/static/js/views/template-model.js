// Pure helpers for the template details form (unit tested).
const NOT_DRAFT = new Set(["PST_ACTV", "NA", "PST_PREV", "PST_ARCH", "PST_TMP"]);

/** The editable subset of /api/template, in the shape /api/template/save wants. */
export function toFields(d) {
  return { title: d.title || "", description: d.description || "", category: d.category || "", file_name: d.file_name || "", provider_sql: d.provider_sql || "",
    footer: d.footer ? { text: d.footer.text, x: d.footer.x, y: d.footer.y, font_name: d.footer.font_name, font_size: d.footer.font_size, color: d.footer.color, skip_pages: [...d.footer.skip_pages] } : null,
    parts: d.parts.map((p) => ({ sub_area: p.sub_area, per: p.per })), params: (d.params || []).map((p) => ({ ...p })) };
}
export const isDirty = (a, b) => JSON.stringify(a) !== JSON.stringify(b);

export function move(list, from, to) {
  if (from === to || from < 0 || to < 0 || from >= list.length || to >= list.length) return list;
  const next = list.slice(); const [item] = next.splice(from, 1); next.splice(to, 0, item); return next;
}
/** "0, 2 ,x" -> [0, 2]. Anything that is not a whole number is dropped. */
export const parseSkip = (text) => [...new Set(String(text).split(/[\s,;]+/).filter((x) => /^\d+$/.test(x)).map(Number))].sort((a, b) => a - b);
export const footerSample = (text, page = 2, total = 5) => String(text || "").replace(/\{actual_page_number\}/g, page).replace(/\{total_pages\}/g, total);
export const hasDraft = (section) => !!section && Object.keys(section.codes || {}).some((c) => !NOT_DRAFT.has(c));
export const insertAt = (el, text) => {
  const a = el.selectionStart ?? el.value.length, b = el.selectionEnd ?? a;
  el.value = el.value.slice(0, a) + text + el.value.slice(b); el.selectionStart = el.selectionEnd = a + text.length;
  el.dispatchEvent(new Event("input", { bubbles: true })); el.focus();
};
export const fileExample = (tpl, name, tin) => String(tpl || "").replace(/\{provider\}/g, String(name || "Provider").replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "")).replace(/\{tin\}/g, tin || "123456789");

export function problems(f) {
  const out = {};
  if (!f.title.trim()) out.title = "A title is required.";
  if (!f.file_name.trim()) out.file_name = "The output file name is required.";
  else if (!/\.pdf$/i.test(f.file_name.trim())) out.file_name = "End the file name with .pdf.";
  if (!f.provider_sql.trim()) out.provider_sql = "The provider query is required.";
  else if (!/^\s*(select|with)\b/i.test(f.provider_sql)) out.provider_sql = "The query must be a SELECT.";
  if (!f.parts.length) out.parts = "Add at least one page section.";
  if (f.footer) for (const k of ["x", "y", "font_size"]) if (!Number.isFinite(Number(f.footer[k]))) out["footer_" + k] = "Enter a number.";
  return out;
}
