// "New template": start blank (one page section, standard provider query) or duplicate an existing template.
import { h, fill } from "../ui/dom.js";
import { modal } from "../ui/dialog.js";
import { toast } from "../ui/toast.js";
import { post } from "../core/api.js";
import { app, liveTemplates } from "../core/data.js";
import { href } from "../core/router.js";
import { formRow } from "../ui/kit.js";
import { slug, categories } from "./templates-filter.js";

export function newTemplateDialog({ copyOf = "" } = {}) {
  const d = app.data, live = liveTemplates(d);
  if (!d) return toast("The library is still loading. Try again in a moment.", "error");
  let mode = copyOf ? "copy" : "blank", idTouched = false, busy = false;
  const src = copyOf ? app.template(copyOf) : null;
  const title = h("input", { id: "nt-title", type: "text", placeholder: "e.g. Quarterly scorecard", value: src ? src.title + " (copy)" : "", autocomplete: "off" });
  const id = h("input", { id: "nt-id", type: "text", class: "mono", value: src ? slug(src.title + " copy") : "", autocomplete: "off", spellcheck: false });
  const desc = h("textarea", { id: "nt-desc", rows: 2, placeholder: "What this report is for", value: src ? src.description : "" });
  const cat = h("input", { id: "nt-cat", type: "text", list: "nt-cats", value: src ? src.category : "", placeholder: "Performance", autocomplete: "off" });
  const cats = h("datalist", { id: "nt-cats" }, ...categories(d.templates).map((c) => h("option", { value: c })));
  const from = h("select", { id: "nt-from", "aria-label": "Template to duplicate" }, ...live.map((t) => h("option", { value: t.name, selected: t.name === copyOf }, t.title)));
  const sect = h("select", { id: "nt-sect", "aria-label": "First page section" }, h("option", { value: "__new__" }, "A new blank page (start from scratch)"), ...d.sections.map((s) => h("option", { value: s.name }, `${s.name} (${s.rows} rows)`)));
  const err = h("div", { class: "field-error", role: "alert" });
  const fileName = h("input", { id: "nt-file", type: "text", class: "mono", placeholder: "{provider}_{tin}_report.pdf", autocomplete: "off", spellcheck: false });
  const dataQ = h("textarea", { id: "nt-q", rows: 3, class: "mono", spellcheck: false, placeholder: "Leave empty to use the standard provider query" });
  const advanced = h("details", { class: "nt-adv" }, h("summary", {}, "Advanced: file name and data query"), formRow("PDF file name", fileName, { id: "nt-file", help: "Placeholders such as {provider} and {tin} are filled in for each report. Empty uses the default." }),
    formRow("Data query", dataQ, { id: "nt-q", help: "The query that lists what each report covers. Any read-only SELECT works. Empty uses the standard one." }));
  title.addEventListener("input", () => { if (!idTouched) id.value = slug(title.value); });
  id.addEventListener("input", () => { idTouched = true; });
  const blankOnly = h("div", { class: "form-row" }), copyOnly = h("div", { class: "form-row" });
  blankOnly.append(h("label", { class: "field-label", for: "nt-sect" }, "First page section"), sect, h("div", { class: "field-help" }, "Start from scratch with an empty page you design yourself, or reuse an existing page. Add more pages later on the details page."));
  copyOnly.append(h("label", { class: "field-label", for: "nt-from" }, "Duplicate from"), from, h("div", { class: "field-help" }, "Pages, query, footer and file name are copied. Pages stay shared with the original."));
  const seg = h("div", { class: "seg", role: "group", "aria-label": "How to start" });
  const paint = () => { fill(seg, ...[["blank", "Blank template"], ["copy", "Duplicate existing"]].map(([k, t]) => h("button", { type: "button", class: mode === k ? "on" : "", "aria-pressed": String(mode === k), onclick: () => { mode = k; paint(); } }, t)));
    blankOnly.classList.toggle("hidden", mode !== "blank"); advanced.classList.toggle("hidden", mode !== "blank"); copyOnly.classList.toggle("hidden", mode !== "copy"); };
  paint();

  async function submit(close, create) {
    if (busy) return; err.textContent = "";
    const name = id.value.trim(); if (!title.value.trim()) { err.textContent = "Give the template a title."; return title.focus(); }
    busy = true; create.disabled = true; create.textContent = "Creating";
    try {
      const fields = { title: title.value.trim(), description: desc.value.trim(), category: cat.value.trim() };
      if (mode === "copy") await post("/api/template/create", { name, fields, copy_of: from.value });
      else {
        const base = await post("/api/template", { name: (live.find((t) => t.informational === false) || live[0] || {}).name });
        let section = sect.value;
        if (section === "__new__") { section = ("PDF_" + name + "_PAGE").toUpperCase(); await post("/api/section/create", { name: section, title: fields.title }); }
        await post("/api/template/create", { name, fields: { ...fields, file_name: fileName.value.trim() || `{provider}_{tin}_${name}.pdf`, provider_sql: dataQ.value.trim() || base.provider_sql, footer: base.footer,
          parts: [{ sub_area: section, per: "provider" }] } });
      }
      await app.load(true); toast(`Created ${fields.title}.`); close(name); location.hash = href("t", name);
    } catch (e) { err.textContent = e.message; busy = false; create.disabled = false; create.textContent = "Create template"; }
  }
  return modal((close) => {
    const create = h("button", { class: "btn primary", onclick: () => submit(close, create) }, "Create template");
    return { title: "New template", icon: "plus", wide: true, focus: () => title,
      body: h("form", { class: "form-grid", onsubmit: (e) => { e.preventDefault(); create.click(); } }, h("button", { type: "submit", class: "sr-only", tabindex: -1 }, "Create"),
        h("div", { class: "form-row" }, h("label", { class: "field-label" }, "Start from"), seg), copyOnly, blankOnly,
        formRow("Title", title, { id: "nt-title" }), formRow("Template id", id, { id: "nt-id", help: "Lower-case letters, digits and underscore. It cannot change later." }),
        formRow("Category", cat, { id: "nt-cat" }), cats, formRow("Description", desc, { id: "nt-desc" }), advanced, err),
      actions: [h("button", { class: "btn", onclick: () => close() }, "Cancel"), create] };
  }).done;
}
