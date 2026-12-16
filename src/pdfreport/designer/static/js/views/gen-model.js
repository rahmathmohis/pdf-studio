// Pure helpers for the Generate view (unit tested).
export const ACTIVE = new Set(["queued", "running"]);
export const isActive = (j) => ACTIVE.has(j.state);
export const STATE = { queued: ["", "Queued"], running: ["info", "Generating"], done: ["ok", "Ready"], error: ["bad", "Failed"] };

/** Seconds a job has been running (live) or took (finished). `created` is epoch seconds. */
export const elapsed = (job, nowMs = Date.now()) => (isActive(job) ? Math.max(0, nowMs / 1000 - job.created) : job.seconds || 0);

/** Providers for the picker: matching the search, fitting providers first, then most contracts. */
export function pickProviders(providers, { q = "", kind = "interim", onlyFit = true } = {}) {
  const needle = q.trim().toLowerCase();
  const fit = (p) => (kind === "informational" ? p.informational : p.interim);
  return providers.filter((p) => (!onlyFit || fit(p)) && (!needle || String(p.name || "").toLowerCase().includes(needle) || p.tin.includes(needle.replace(/-/g, ""))))
    .sort((a, b) => fit(b) - fit(a) || b.contracts - a.contracts || String(a.name).localeCompare(String(b.name)));
}
export const misfits = (providers, tins, kind) => providers.filter((p) => tins.includes(p.tin) && !(kind === "informational" ? p.informational : p.interim));
export const pdfUrl = (job, download) => `/job/${job.id}/${encodeURIComponent(job.pdf)}${download ? "?download=1" : ""}`;
export const pageUrl = (job, page) => `/job/${job.id}/${encodeURIComponent(page.file)}`;
