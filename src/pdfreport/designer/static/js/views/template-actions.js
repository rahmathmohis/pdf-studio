// Things you can do to a template, shared by the library and the details page.
import { h } from "../ui/dom.js";
import { toast } from "../ui/toast.js";
import { confirmDialog } from "../ui/dialog.js";
import { post } from "../core/api.js";
import { app } from "../core/data.js";
import { href } from "../core/router.js";
import { newTemplateDialog } from "./new-template.js";

export const studioLink = (t) => (t.parts && t.parts[0] ? href("studio", t.parts[0].sub_area) + "?report=" + encodeURIComponent(t.name) : href("studio"));

export async function archiveTemplate(t) {
  const ok = await confirmDialog({ title: `Archive ${t.title}?`, danger: true, ok: "Archive", ico: "archive",
    body: h("div", {}, h("p", {}, "It disappears from the library and can no longer be generated."), h("p", {}, "Its pages and versions are kept. You can restore it from the Archived filter at any time.")) });
  if (!ok) return false;
  try { await post("/api/template/archive", { name: t.name }); toast(`Archived ${t.title}.`); await app.load(true); return true; }
  catch (e) { toast(e.message, "error"); return false; }
}
export async function restoreTemplate(t) {
  try { await post("/api/template/restore", { name: t.name }); toast(`Restored ${t.title}.`); await app.load(true); return true; }
  catch (e) { toast(e.message, "error"); return false; }
}
export const duplicateTemplate = (t) => newTemplateDialog({ copyOf: t.name });

/** Menu items for a template card or header. `go` navigates. */
export function templateMenu(t, { onChange } = {}) {
  const done = (ok) => ok && onChange && onChange();
  if (t.status === "archived") return [{ label: "Restore", icon: "restore", onclick: async () => done(await restoreTemplate(t)) }];
  return [
    { label: "Open in Studio", icon: "studio", onclick: () => (location.hash = studioLink(t)) },
    { label: "Generate report", icon: "generate", onclick: () => (location.hash = href("generate", t.name)) },
    { label: "Details and settings", icon: "edit", onclick: () => (location.hash = href("t", t.name)) },
    { sep: true },
    { label: "Duplicate", icon: "copy", onclick: () => duplicateTemplate(t) },
    { label: "Archive", icon: "archive", danger: true, onclick: async () => done(await archiveTemplate(t)) },
  ];
}
