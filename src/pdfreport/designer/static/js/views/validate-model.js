// Pure helpers for the Validate view: turn a scan manifest into rows and readable detail. No DOM, so `node --test` runs it.

/** How each check status reads: tone (badge colour), label, and whether it counts as a pass. */
export const STATUS = {
  MATCH: ["ok", "Matches", true],
  MATCHED_NORMALIZED: ["ok", "Matches (formatting differs)", true],
  MATCHED_REORDERED: ["ok", "Matches (order differs)", true],
  NO_DATA: ["", "Nothing to compare", true],
  SKIPPED: ["", "Skipped", true],
  MISMATCH: ["bad", "Differs", false],
  MISSING: ["bad", "Missing on one side", false],
  ERROR: ["bad", "Could not check", false],
};
export const statusTone = (s) => (STATUS[s] || ["", s])[0];
export const statusLabel = (s) => (STATUS[s] || ["", s])[1];
export const isProblem = (s) => (STATUS[s] ? !STATUS[s][2] : true);
export const KIND = { text: "Text", header_text: "Header text", tables: "Tables", table_headers: "Table headers", pdf: "PDF", pages: "Pages" };

const ORDER = ["ERROR", "MISMATCH", "MISSING", "MATCHED_REORDERED", "MATCHED_NORMALIZED", "MATCH", "NO_DATA", "SKIPPED"];
/** The most serious of several statuses. */
export const worst = (statuses) => ORDER.find((s) => statuses.includes(s)) || "NO_DATA";

/** "352528741.CNTRCT_ASTHMA.2025-01-01" -> "CNTRCT_ASTHMA" (the contract id of a scan unit). */
export const contractOf = (pcKey) => String(pcKey || "").split(".").slice(1, -1).join(".") || "";

/** One row per area of one provider/contract, in the order the pages appear in the PDF. */
export function rowsFromReport(report) {
  const rows = (report && report.areas || []).map((a, i) => {
    const checks = (a.checks || []).map((c) => ({ kind: c.kind, status: c.status, check: c }));
    return { key: `${a.name}|${i}`, area: a.name, level: a.level, contract: a.level === "contract" ? contractOf((a.checks[0] || {}).pc_key) : "",
      pages: a.pages || [], checks, status: worst(checks.map((c) => c.status)), problems: checks.filter((c) => isProblem(c.status)).length };
  });
  return rows.sort((x, y) => (x.pages[0] || 1e9) - (y.pages[0] || 1e9) || x.area.localeCompare(y.area));
}

/** Pages as a short label: [3] -> "p. 3", [3,4,5] -> "pp. 3-5", [] -> "not found". */
export function pagesLabel(pages) {
  const p = (pages || []).filter((n) => n > 0);
  return !p.length ? "not found" : p.length === 1 ? `p. ${p[0]}` : `pp. ${p[0]}-${p[p.length - 1]}`;
}

/** The four numbers across the top. */
export function summaryTiles(summary) {
  const s = summary || {};
  return [["Checked", s.checks_total || 0, ""], ["Passed", s.checks_passed || 0, "ok"], ["Failed", (s.checks_failed || 0) + (s.checks_error || 0), (s.checks_failed || s.checks_error) ? "bad" : ""],
    ["Nothing to compare", s.checks_skipped || 0, ""]];
}

const clip = (t, n = 160) => { const s = String(t == null ? "" : t); return s.length > n ? s.slice(0, n) + "…" : s; };

/** What is different in one check, as plain lines [{label, text}]; [] when nothing is. */
export function detailLines(check) {
  if (!check) return [];
  const lines = [];
  if (check.error) lines.push({ label: "Error", text: check.error });
  const fd = check.first_diff || {};
  const t = fd.tokens || {};
  if (t.missing_total) lines.push({ label: `Expected but not on the page (${t.missing_total})`, text: (t.missing || []).join("  ") + (t.missing_total > (t.missing || []).length ? "  …" : "") });
  if (t.extra_total) lines.push({ label: `On the page but not expected (${t.extra_total})`, text: (t.extra || []).join("  ") + (t.extra_total > (t.extra || []).length ? "  …" : "") });
  if (fd.pdf_snippet !== undefined && !lines.length) lines.push({ label: "First difference", text: `page “${clip(fd.pdf_snippet, 90)}” — Snowflake “${clip(fd.sf_snippet, 90)}”` });
  const cells = check.mismatched_cells || [];
  cells.slice(0, 12).forEach((c) => lines.push({ label: `Row ${c.row}, ${c.col || "column " + (c.col_index + 1)}`, text: `page “${clip(c.pdf_value, 60)}” — Snowflake “${clip(c.sf_value, 60)}”` }));
  if (cells.length > 12) lines.push({ label: "", text: `… and ${cells.length - 12} more cells` });
  (check.header_mismatches || []).slice(0, 6).forEach((m) => lines.push({ label: `Header ${m.col_index + 1}`, text: `page “${clip(m.pdf_header, 60)}” — Snowflake “${clip(m.sf_header, 60)}”` }));
  const un = (check.expected || {}).unlocated_tables;
  if (un) lines.push({ label: "Note", text: `${un} table${un === 1 ? "" : "s"} could not be located as a table on the page; ${un === 1 ? "its" : "their"} values are checked as text.` });
  return lines;
}

/** The verdict sentence for a finished run. */
export function verdict(run) {
  const s = (run && run.summary) || {};
  if (!run || run.state === "error") return { tone: "bad", text: "Could not run" };
  if (run.state !== "done") return { tone: "", text: "Running" };
  return s.overall === "PASS" ? { tone: "ok", text: "Passed" } : { tone: "bad", text: `${(s.checks_failed || 0) + (s.checks_error || 0)} to look at` };
}
