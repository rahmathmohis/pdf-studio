// Small pure helpers for showing values.
export const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;

/** ISO text without a zone is taken as local time (that is how the server writes it). */
export const parseTime = (v) => (v === null || v === undefined || v === "" ? null : typeof v === "number" ? new Date(v * 1000) : new Date(v));

export function timeAgo(v, now = Date.now()) {
  const d = parseTime(v);
  if (!d || isNaN(d)) return "";
  const s = Math.max(0, Math.round((now - d.getTime()) / 1000));
  if (s < 45) return "just now";
  if (s < 3600) return `${Math.max(1, Math.round(s / 60))}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  if (s < 86400 * 14) return `${Math.round(s / 86400)}d ago`;
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}
export const dateTime = (v) => { const d = parseTime(v); return d && !isNaN(d) ? d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : ""; };

export function bytes(n) {
  n = Number(n) || 0;
  if (n < 1024) return `${n} B`;
  const u = ["KB", "MB", "GB", "TB"]; let i = -1;
  do { n /= 1024; i++; } while (n >= 1024 && i < u.length - 1);
  return `${n >= 100 ? n.toFixed(0) : n.toFixed(1)} ${u[i]}`;
}
export const count = (n) => Number(n || 0).toLocaleString();
export const initials = (name) => { const p = String(name || "?").split(/[\s._-]+/).filter(Boolean); return ((p[0] || "?")[0] + (p[1] ? p[1][0] : (p[0] || "")[1] || "")).toUpperCase(); };
export const titleCase = (s) => String(s || "").replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
export const seconds = (s) => (s >= 60 ? `${Math.floor(s / 60)}m ${Math.round(s % 60)}s` : `${s.toFixed(s < 10 ? 1 : 0)}s`);
export const tin = (t) => String(t || "").replace(/^(\d{2})(\d{7})$/, "$1-$2");
/** Fill {name} placeholders; unknown names stay visible. */
export const fill = (tpl, vars) => String(tpl).replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
