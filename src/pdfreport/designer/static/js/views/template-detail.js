// Template details: title, file name, provider query, footer and the ordered page sections.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { menuButton } from "../ui/menu.js";
import { confirmDialog } from "../ui/dialog.js";
import { statusBadge, kindBadge, formRow, skel, errorState, emptyState } from "../ui/kit.js";
import { post } from "../core/api.js";
import { app } from "../core/data.js";
import { href } from "../core/router.js";
import { timeAgo, dateTime, plural, tin as fmtTin } from "../core/format.js";
import { toFields, isDirty, problems, insertAt, fileExample } from "./template-model.js";
import { partsEditor } from "./parts-editor.js";
import { footerForm } from "./footer-form.js";
import { filtersEditor } from "./filters-editor.js";
import { thumb } from "./thumb.js";
import { templateMenu, studioLink } from "./template-actions.js";

const section = (title, sub, ...body) => h("section", { class: "card dsec" }, h("div", { class: "dsec-head" }, h("h2", {}, title), sub ? h("p", {}, sub) : null), h("div", { class: "dsec-body" }, ...body));

export async function mount(el, ctx) {
  const name = ctx.params.name;
  let scope = [], gone = false, detail = null, base = null, f = null, errors = {}, saving = false, serverError = "";
  ctx.setCrumbs([{ label: "Templates", href: "#/" }, { label: name }]);
  const page = h("div", { class: "screen view-enter" });
  el.append(page);

  async function load() {
    fill(page, h("div", { class: "page-head" }, h("div", {}, skel(280, 30), skel(420, 14, { marginTop: 10 }))), h("div", { class: "detail" }, h("div", { class: "dmain" }, skel("100%", 180, { borderRadius: 12 }), skel("100%", 140, { borderRadius: 12, marginTop: 16 })), h("div", {})));
    try { [detail] = await Promise.all([post("/api/template", { name }), app.load().catch(() => null)]); }
    catch (e) { return fill(page, errorState(e, load, "Could not open this template")); }
    if (gone) return;
    base = toFields(detail); f = structuredClone(base); errors = {}; serverError = "";
    ctx.setCrumbs([{ label: "Templates", href: "#/" }, { label: detail.title }]);
    build();
  }

  function build() {
    scope.forEach((x) => x()); scope = [];
    const t = app.template(name) || { name, title: detail.title, pages: detail.parts.length, etag: "", status: "published", parts: detail.parts, informational: detail.informational };
    const provider = (app.data ? app.data.providers : []).find((p) => p.tin === t.sample_tin);
    // -- basics
    const title = h("input", { id: "f-title", type: "text", value: f.title, autocomplete: "off", oninput: (e) => { f.title = e.target.value; dirty(); h1.textContent = f.title || "Untitled template"; } });
    const cats = h("datalist", { id: "f-cats" }, ...[...new Set((app.data ? app.data.templates : []).map((x) => x.category).filter(Boolean))].map((c) => h("option", { value: c })));
    const cat = h("input", { id: "f-cat", type: "text", list: "f-cats", value: f.category, autocomplete: "off", oninput: (e) => { f.category = e.target.value; dirty(); } });
    const desc = h("textarea", { id: "f-desc", rows: 3, value: f.description, oninput: (e) => { f.description = e.target.value; dirty(); } });
    // -- file name
    const example = h("code", { class: "example" });
    const file = h("input", { id: "f-file", type: "text", class: "mono", value: f.file_name, autocomplete: "off", spellcheck: false, oninput: (e) => { f.file_name = e.target.value; showExample(); dirty(); } });
    const showExample = () => { example.textContent = fileExample(f.file_name, provider && provider.name, t.sample_tin); };
    // -- query
    const sql = h("textarea", { id: "f-sql", class: "code", rows: 7, spellcheck: false, value: f.provider_sql, oninput: (e) => { f.provider_sql = e.target.value; dirty(); } });
    const token = (target, tk) => h("button", { class: "chip token", type: "button", title: `Insert ${tk}`, onclick: () => insertAt(target, tk) }, tk);
    const parts = partsEditor({ parts: f.parts, sections: detail.sections, templateName: name, error: errors.parts, onChange: (p) => { f.parts = p; dirty(); } });
    const filters = filtersEditor({ params: f.params, templateName: name, tin: t.sample_tin, onChange: (list) => { f.params = list; if (!isDirty(base, f) || true) dirty(); } });
    const footer = footerForm(f.footer, (v) => { f.footer = v; dirty(); }, errors);
    const bar = h("div", { class: "savebar", role: "region", "aria-label": "Save changes" });
    const h1 = h("h1", {}, f.title || "Untitled template");

    function dirty() { showErrors(); paintBar(); }
    function showErrors() {
      errors = problems(f);
      const fp = filters.problems(); if (Object.keys(fp).length) errors.params = "Fix the highlighted filters.";
      for (const [id, key] of [["f-title", "title"], ["f-file", "file_name"], ["f-sql", "provider_sql"]]) {
        const row = page.querySelector("#" + id)?.closest(".form-row"); if (!row) continue;
        row.querySelector(".field-error")?.remove(); page.querySelector("#" + id).setAttribute("aria-invalid", errors[key] ? "true" : "false");
        if (errors[key] && isDirty(base, f)) row.append(h("div", { class: "field-error", role: "alert" }, errors[key]));
      }
    }
    function paintBar() {
      const d = isDirty(base, f), bad = Object.keys(errors).length;
      bar.classList.toggle("dirty", d);
      fill(bar, h("div", { class: "savebar-msg" }, d ? [icon("alert", 16), h("b", {}, "Unsaved changes"), h("span", { class: "muted" }, "Saving publishes immediately. The version it replaces is kept so you can roll back.")]
        : [icon("check", 16), h("span", { class: "muted" }, "All changes are published.")]),
      serverError ? h("div", { class: "savebar-err", role: "alert" }, serverError) : null,
      h("div", { class: "grow" }), d ? h("button", { class: "btn", onclick: discard }, "Discard changes") : null,
      h("button", { class: "btn primary", disabled: !d || saving || bad > 0, title: bad ? "Fix the highlighted fields first" : "", onclick: save }, saving ? h("span", { class: "spinner" }) : icon("check", 16), saving ? "Publishing" : "Save and publish"));
    }
    async function save() {
      showErrors(); if (Object.keys(errors).length) return;
      saving = true; serverError = ""; paintBar();
      try {
        await post("/api/template/save", { name, fields: f });
        toast(`Published ${f.title}. The previous version is kept: roll back any time from this page.`);
        saving = false; await app.load(true).catch(() => {}); await load();
      } catch (e) { serverError = e.message; saving = false; paintBar(); toast(e.message, "error"); }
    }
    async function discard() { f = structuredClone(base); serverError = ""; build(); }
    async function rollback() {
      const ok = await confirmDialog({ title: "Roll back to the previous version?", danger: true, ok: "Roll back", ico: "restore",
        body: h("div", {}, h("p", {}, "The previous version becomes the live template again. Anyone generating a report from now on gets that version."), isDirty(base, f) ? h("p", {}, "Your unsaved changes on this page will be lost.") : null) });
      if (!ok) return;
      try { await post("/api/template/rollback", { name }); toast("Rolled back to the previous version."); await app.load(true).catch(() => {}); await load(); } catch (e) { toast(e.message, "error"); }
    }

    const canRoll = t.can_roll_back;
    fill(page, 
      h("div", { class: "page-head" }, h("div", { class: "grow" }, h("div", { class: "head-badges" }, statusBadge(t.status), kindBadge(detail.informational), t.updated ? h("span", { class: "muted small", title: dateTime(t.updated) }, `Updated ${timeAgo(t.updated)}`) : null), h1,
        h("p", {}, h("span", { class: "mono" }, name), " is made of ", plural(detail.parts.length, "page section"), ".")),
        h("div", { class: "actions" }, h("a", { class: "btn", href: studioLink({ ...t, parts: detail.parts }) }, icon("studio", 16), "Open in Studio"), h("a", { class: "btn primary", href: href("generate", name) }, icon("generate", 16), "Generate"),
          menuButton("More actions", () => templateMenu(t, { onChange: () => (location.hash = "#/") }).filter((i) => ["Duplicate", "Archive", "Restore"].includes(i.label)), "btn icon"))),
      h("div", { class: "detail" },
        h("div", { class: "dmain" },
          section("Basics", "How the template appears in the library.", formRow("Title", title, { id: "f-title" }), formRow("Category", h("div", {}, cat, cats), { id: "f-cat" }), formRow("Description", desc, { id: "f-desc" })),
          section("Output file name", "Name of each generated PDF. Placeholders are filled in for every provider.",
            formRow("File name template", h("div", {}, file, h("div", { class: "chips", style: { marginTop: "8px" } }, token(file, "{provider}"), token(file, "{tin}"))), { id: "f-file" }),
            h("div", { class: "example-row" }, h("span", { class: "muted" }, "Example"), example)),
          section("Provider query", "Returns the contracts to draw for one provider. Runs for each report you generate.",
            formRow("Query", sql, { id: "f-sql", help: h("span", { class: "hint-row" }, icon("check", 14), "Checked as a read-only SELECT when you save. Placeholders: ", token(sql, "{db_name}"), token(sql, "{temp_prov_tin}")) })),
          section("Run filters", "Choices a person makes before a report runs, such as report month or contract. Each one fills a {name} placeholder in every query of this template.", filters.el),
          section("Footer", "Drawn at the same spot on every page of the PDF.", footer),
          section("Page sections", "The pages of this report, in order. Each page section is edited in the Studio and can be shared between templates.", parts.el)),
        h("aside", { class: "daside" },
          h("section", { class: "card preview-card" }, h("div", { class: "card-head" }, icon("eye", 18), h("h2", {}, "First page")), thumb(t, scope, { lazy: false }),
            h("div", { class: "preview-foot muted" }, provider ? `Shown for ${provider.name}, TIN ${fmtTin(provider.tin)}` : "Shown for a sample provider")),
          h("section", { class: "card side-card" }, h("div", { class: "card-head" }, icon("history", 18), h("h2", {}, "Versions")),
            h("ul", { class: "versions" }, h("li", {}, h("span", { class: "vdot live" }), h("div", {}, h("b", {}, "Live version"), h("span", { class: "muted" }, t.updated ? `Published ${timeAgo(t.updated)}` : "Published"))),
              canRoll ? h("li", {}, h("span", { class: "vdot" }), h("div", {}, h("b", {}, "Previous version"), h("span", { class: "muted" }, "Kept when you last saved"))) : null),
            h("div", { class: "card-foot" }, canRoll ? h("button", { class: "btn small", onclick: rollback }, icon("restore", 14), "Roll back to previous version") : h("span", { class: "hint" }, "No earlier version yet. Saving keeps the current one for roll back."))),
          h("section", { class: "card side-card" }, h("div", { class: "card-head" }, icon("info", 18), h("h2", {}, "Details")),
            h("dl", { class: "kv" }, h("dt", {}, "Template id"), h("dd", { class: "mono" }, name), h("dt", {}, "Report kind"), h("dd", {}, detail.informational ? "Informational" : "Interim"),
              h("dt", {}, "Sample provider"), h("dd", {}, provider ? provider.name : "-"), h("dt", {}, "Library category"), h("dd", {}, t.category || "General"))))),
      bar);
    showExample(); paintBar();
  }

  await load();
  return {
    unmount() { gone = true; scope.forEach((x) => x()); },
    canLeave: async () => !(base && f && isDirty(base, f) && !(await confirmDialog({ title: "Leave without saving?", body: "Your changes to this template have not been published.", ok: "Leave", danger: true, cancel: "Keep editing" }))),
  };
}
