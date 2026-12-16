// Non-sensitive display values for interactive authoring surfaces.
const PHI = new Set(["PHI", "PII", "RESTRICTED", "PROTECTED_HEALTH_INFORMATION"]);
const SENSITIVE = /(?:^|_)(?:TIN|NPI|SSN|MBR|MEMBER|DOB|BIRTH|PHONE|EMAIL|ADDR|ZIP|PATIENT|PERSON)(?:$|_)|PROV_TIN|_ID$|_NBR$|(?:PROV|PROVIDER|ORG|MBR|MEMBER|PATIENT)[A-Z_]*(?:NM|NAME)$/i;
const EMAIL = /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi;
const PHONE = /\b(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b/g;
const DIGITS = /(?<!\d)\d{6,}(?!\d)/g;

export const isPhiClassification = value => PHI.has(String(value || "").toUpperCase());
export function isSensitiveField(field) {
  const name = typeof field === "string" ? field : field?.name || field?.label || "";
  return SENSITIVE.test(name) || isPhiClassification(field?.classification) || field?.semantic_role === "identifier";
}
export function maskIdentifier(value) {
  if (value == null || value === "") return "—";
  const text = String(value);
  return text.length <= 4 ? "••••" : `••••${text.slice(-4)}`;
}
export function safeValue(value, field, classification) {
  if (value == null || value === "") return "—";
  if (isPhiClassification(classification || field?.classification) || isSensitiveField(field)) return maskIdentifier(value);
  if (typeof value === "number" || typeof value === "boolean") return value;
  return safeText(value);
}
export function safeText(value) {
  return String(value ?? "")
    .replace(EMAIL, "[redacted email]")
    .replace(PHONE, "[redacted phone]")
    .replace(DIGITS, match => `••••${match.slice(-4)}`);
}
export const safeRows = (rows, fields, classification) => (rows || []).map(row => {
  const out = {};
  for (const field of fields || []) out[field.name] = safeValue(row[field.name], field, classification);
  return out;
});
export const safeJson = value => { try { return safeText(JSON.stringify(value)); } catch { return "[unavailable]"; } };
export function publicParams(params) {
  return Object.fromEntries(Object.entries(params || {})
    .filter(([name]) => !isSensitiveField(name))
    .map(([name, value]) => [name, safeText(value)]));
}
export function restoreParams(tid) {
  try { return JSON.parse(sessionStorage.getItem("pdfstudio.safe-params." + tid) || "{}"); }
  catch { return {}; }
}
export function preserveParams(tid, params) {
  try { sessionStorage.setItem("pdfstudio.safe-params." + tid, JSON.stringify(publicParams(params))); }
  catch { /* values stay in memory when storage is unavailable */ }
}
