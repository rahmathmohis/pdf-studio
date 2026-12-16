// Upload rules for the asset stage, mirrored from the server so mistakes show before the upload (unit tested).
export const MAX_BYTES = 8_000_000;
export const IMAGE_EXT = [".png", ".jpg", ".jpeg", ".gif", ".svg"];
export const NAME_RE = /^[\w .()-]{1,80}\.[A-Za-z0-9]{2,5}$/;
const ext = (n) => { const i = n.lastIndexOf("."); return i < 0 ? "" : n.slice(i).toLowerCase(); };

/** {kind} for an acceptable file, or {error}. */
export function classify(name, size) {
  if (!NAME_RE.test(name)) return { error: "Use letters, digits, spaces and - _ . ( ) in the name, plus an extension." };
  if (size > MAX_BYTES) return { error: "Files can be up to 8 MB." };
  if (size === 0) return { error: "The file is empty." };
  if (IMAGE_EXT.includes(ext(name))) return { kind: "Images" };
  if (ext(name) === ".ttf") return { kind: "Fonts" };
  return { error: "Images must be png, jpg, gif or svg. Fonts must be .ttf." };
}
export const filterAssets = (files, { tab = "all", q = "" } = {}) => files.filter((f) => (f.kind === "Images" || f.kind === "Fonts") && (tab === "all" || f.kind.toLowerCase() === tab) && (!q || f.name.toLowerCase().includes(q.toLowerCase())));
export const assetUrl = (f) => `/asset/${f.kind}/${encodeURIComponent(f.name)}?v=${f.md5 || ""}`;
export const toBase64 = (file) => new Promise((resolve, reject) => { const r = new FileReader(); r.onload = () => resolve(String(r.result).split(",")[1] || ""); r.onerror = () => reject(new Error("Could not read the file.")); r.readAsDataURL(file); });
