// Pure filtering, sorting and totals for the template library (unit tested).
export const SORTS = { updated: "Recently updated", name: "Name", pages: "Most pages", category: "Category" };
export const STATUS_FILTERS = [["all", "Any status"], ["published", "Published"], ["draft", "Has drafts"], ["broken", "Broken"], ["archived", "Archived"]];

export function filterTemplates(list, { q = "", category = "all", status = "all", kind = "all", sort = "updated" } = {}) {
  const needle = q.trim().toLowerCase();
  const out = list.filter((t) => {
    if (status === "archived" ? t.status !== "archived" : t.status === "archived") return false;
    if (status !== "all" && status !== "archived" && t.status !== status) return false;
    if (category !== "all" && (t.category || "General") !== category) return false;
    if (kind !== "all" && (kind === "informational") !== !!t.informational) return false;
    return !needle || [t.name, t.title, t.description, t.category].some((x) => String(x || "").toLowerCase().includes(needle));
  });
  const by = { updated: (a, b) => String(b.updated || "").localeCompare(String(a.updated || "")), name: (a, b) => String(a.title).localeCompare(String(b.title)),
    pages: (a, b) => (b.pages || 0) - (a.pages || 0) || String(a.title).localeCompare(String(b.title)), category: (a, b) => String(a.category).localeCompare(String(b.category)) || String(a.title).localeCompare(String(b.title)) };
  return out.sort(by[sort] || by.updated);
}

export function totals(templates, providers) {
  const live = templates.filter((t) => t.status !== "archived");
  const n = (s) => live.filter((t) => t.status === s).length;
  return { templates: live.length, published: n("published"), drafts: n("draft"), broken: n("broken"), archived: templates.length - live.length,
    providers: providers.length, informationalProviders: providers.filter((p) => p.informational).length, interimProviders: providers.filter((p) => p.interim).length };
}
export const categories = (templates) => [...new Set(templates.filter((t) => t.status !== "archived").map((t) => t.category || "General"))].sort();

/** Newest first: template updates and generated reports, as one feed. `at` is a Date. */
export function activity(templates, jobs, limit = 8) {
  const items = [];
  for (const t of templates) if (t.updated && t.status !== "archived") items.push({ kind: "template", at: new Date(t.updated), template: t });
  for (const j of jobs) items.push({ kind: "job", at: new Date(j.created * 1000), job: j });
  return items.filter((i) => !isNaN(i.at)).sort((a, b) => b.at - a.at).slice(0, limit);
}
export const slug = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").replace(/^(?=\d)/, "t_").slice(0, 32);
