// Validate: check that a PDF says what Snowflake says. Nothing to configure: what to check, where it is on the page and
// what it should say are all read from the template's own metadata (or from the draft open in the Studio).
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { skel, errorState, emptyState, spinner } from "../ui/kit.js";
import { post } from "../core/api.js";
import { app, liveTemplates } from "../core/data.js";
import { timeAgo, plural, seconds, titleCase, tin as fmtTin } from "../core/format.js";
import { KIND, detailLines, isProblem, pagesLabel, rowsFromReport, statusLabel, statusTone, summaryTiles, verdict } from "./validate-model.js";

const WORKING = ["queued", "running"];

export function mount(el, ctx) {
  ctx.setCrumbs([{ label: "Validate" }]);
  let gone = false, timer = null, recent = { runs: [], draft: null }, current = ctx.query.get("run") || "", run = null, busy = false;
  let source = ctx.query.get("draft") ? "draft" : "published", tpl = ctx.params.template || "", tin = ctx.query.get("tin") || "", onlyProblems = true;
  const open = new Set();
  let btn = null;
  const page = h("div", { class: "screen view-enter" }), form = h("section", { class: "card val-form" }), out = h("div", { class: "val-out" }), hist = h("section", { class: "card val-hist" });
  el.append(page);

  const head = () => h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Validate"), h("p", {}, "Check that a PDF says what Snowflake says. What to check, where it sits on the page and what it should say are all read from the template’s own metadata.")));
  const providers = () => (app.data ? app.data.providers : []);
  const templateNames = () => (source === "draft" ? (recent.draft ? recent.draft.templates : []) : liveTemplates(app.data).map((t) => t.name));
  const title = (n) => ((app.data && app.data.templates.find((t) => t.name === n)) || {}).title || n;

  async function refresh() {
    try { recent = await post("/api/validate/recent"); } catch (e) { /* the form still works; the history stays as it was */ }
    if (gone) return;
    if (source === "draft" && !(recent.draft && recent.draft.templates.length)) source = "published";
    const names = templateNames();
    if (!names.includes(tpl)) tpl = names[0] || "";
    if (current && !run) await fetchRun(current, true);
    drawAll();
  }
  async function fetchRun(id, quiet) {
    try {
      run = await post("/api/validate/job", { id }); current = id;
      if (WORKING.includes(run.state)) { clearTimeout(timer); timer = setTimeout(() => fetchRun(id, true).then(() => { if (!gone) drawAll(); }), 1500); }
      else refreshHistoryOnly();
    } catch (e) { if (!quiet) toast(e.message, "error"); run = null; }
  }
  async function refreshHistoryOnly() { try { recent = await post("/api/validate/recent"); if (!gone) drawHist(); } catch (e) { /* keep the old list */ } }

  async function start() {
    busy = true; drawForm();
    try {
      const started = await post("/api/validate", { template: tpl, tin: tin.trim(), draft: source === "draft" });
      current = started.id; run = started; open.clear(); history.replaceState(null, "", `#/validate?run=${started.id}`);
      toast("Validation started.");
      await fetchRun(started.id, true); await refreshHistoryOnly();
    } catch (e) { toast(e.message, "error"); }
    busy = false; drawAll();
  }

  function drawForm() {
    const d = recent.draft, canDraft = !!(d && d.templates.length), names = templateNames();
    const valid = !!tpl && /^\d{9}$/.test(tin.trim()) && !busy && !(run && WORKING.includes(run.state));
    const opt = (id, on, off, t, m) => h("label", { class: "val-opt" + (source === id ? " on" : "") + (off ? " off" : "") },
      h("input", { type: "radio", name: "src", value: id, checked: source === id, disabled: off, onchange: () => { source = id; const n = templateNames(); if (!n.includes(tpl)) tpl = n[0] || ""; drawAll(); } }),
      h("span", {}, h("div", { class: "t" }, t), h("div", { class: "m" }, m)));
    fill(form,
      h("h2", {}, "What to check"),
      h("div", { class: "val-source", role: "radiogroup", "aria-label": "Source" },
        opt("published", false, false, "Published template", "The version people get when they generate a report."),
        opt("draft", false, !canDraft, "Studio draft", canDraft ? `The page section open in the Studio: ${titleCase(d.sub_area)}, including edits you have not saved.` : "Open a page section in the Studio first.")),
      h("div", { class: "form-row" }, h("label", { class: "field-label", for: "val-tpl" }, "Template"),
        h("select", { id: "val-tpl", onchange: (e) => { tpl = e.target.value; } }, ...names.map((n) => h("option", { value: n, selected: n === tpl }, title(n))))),
      h("div", { class: "form-row" }, h("label", { class: "field-label", for: "val-tin" }, "Provider TIN"),
        h("input", { id: "val-tin", type: "text", inputmode: "numeric", maxlength: 9, placeholder: "9 digits", value: tin, list: "val-providers", autocomplete: "off",
          oninput: (e) => { tin = e.target.value.trim(); if (btn) btn.disabled = !(/^\d{9}$/.test(tin) && tpl && !busy && !(run && WORKING.includes(run.state))); } }),
        h("datalist", { id: "val-providers" }, ...providers().slice(0, 400).map((p) => h("option", { value: p.tin }, p.name)))),
      btn = h("button", { class: "btn primary large", disabled: !valid, onclick: start }, busy ? spinner() : icon("validate", 16), "Run validation"),
      h("p", { class: "val-note" }, "The report is drawn for this provider, then every value on the page is compared with the rows Snowflake returns. It takes about a minute."));
  }

  function chip(c) { return h("span", { class: "badge " + statusTone(c.status), title: statusLabel(c.status) }, h("span", { class: "dot" }), `${KIND[c.kind] || c.kind}: ${statusLabel(c.status)}`); }

  function areaItem(r) {
    const isOpen = open.has(r.key);
    const lines = r.checks.flatMap((c) => detailLines(c.check).map((l) => ({ ...l, kind: c.kind })));
    return h("div", { class: "val-item" + (r.problems ? " bad" : "") },
      h("button", { class: "val-row", "aria-expanded": String(isOpen), onclick: () => { isOpen ? open.delete(r.key) : open.add(r.key); drawOut(); } },
        icon(isOpen ? "chevron-down" : "chevron-right", 16), h("span", { class: "val-area" }, titleCase(r.area)),
        h("span", { class: "val-where" }, `${r.contract ? titleCase(r.contract) : "Provider"} · ${pagesLabel(r.pages)}`), h("span", { class: "val-checks" }, ...r.checks.map(chip))),
      isOpen ? h("div", { class: "val-detail" }, lines.length ? lines.map((l) => h("div", { class: "val-line" }, l.label ? h("div", { class: "k" }, `${KIND[l.kind] || l.kind} · ${l.label}`) : null, h("div", { class: "v" }, l.text)))
        : h("div", { class: "val-ok" }, r.checks.some((c) => isProblem(c.status)) ? "No further detail." : "Everything on this page section matched.")) : null);
  }

  function drawOut() {
    if (gone) return;
    if (!run) { fill(out, emptyState({ ico: "validate", title: "No validation yet", body: "Choose what to check and a provider, then run it. Results appear here.", actions: [] })); return; }
    if (WORKING.includes(run.state)) { fill(out, h("section", { class: "card val-wait", role: "status" }, spinner(), h("div", {}, h("b", {}, "Drawing the report and checking every value…"), h("div", { class: "muted" }, `${title(run.template)} · ${fmtTin(run.tin)}`)))); return; }
    if (run.state === "error") { fill(out, errorState({ message: run.message }, null, "The validation could not run")); return; }
    const v = verdict(run), rows = rowsFromReport(run.report), bad = rows.filter((r) => r.problems);
    const shown = onlyProblems && bad.length ? bad : rows;
    fill(out,
      h("section", { class: "card val-verdict " + v.tone }, h("span", { class: "big" }, v.text),
        h("span", { class: "meta" }, `${title(run.template)}${run.draft ? " (Studio draft)" : ""} · ${fmtTin(run.tin)} · ${seconds(run.seconds)} · ${timeAgo(run.created)}`),
        h("span", { class: "grow" }), run.pdf ? h("a", { class: "btn", href: `/validation/${run.id}/${encodeURIComponent(run.pdf)}`, target: "_blank", rel: "noopener" }, icon("external", 16), "Open the PDF") : null),
      h("div", { class: "val-tiles" }, ...summaryTiles(run.summary).map(([l, n, tone]) => h("div", { class: "val-tile " + tone }, h("div", { class: "n" }, n), h("div", { class: "l" }, l)))),
      h("div", { class: "val-filter" }, h("span", { class: "muted" }, `${plural(shown.length, "page section")} shown of ${rows.length}`),
        bad.length ? h("div", { class: "seg compact", role: "group", "aria-label": "Filter" },
          h("button", { class: onlyProblems ? "on" : "", "aria-pressed": String(onlyProblems), onclick: () => { onlyProblems = true; drawOut(); } }, `Only ${plural(bad.length, "problem")}`),
          h("button", { class: onlyProblems ? "" : "on", "aria-pressed": String(!onlyProblems), onclick: () => { onlyProblems = false; drawOut(); } }, "All")) : null),
      h("div", { class: "val-list" }, ...shown.map(areaItem)));
  }

  function drawHist() {
    if (gone) return;
    fill(hist, h("h2", {}, "Recent validations"), recent.runs.length ? recent.runs.map((r) => h("button", { class: "val-hist-row" + (r.id === current ? " on" : ""), onclick: async () => { current = r.id; run = null; open.clear(); await fetchRun(r.id); drawAll(); } },
      h("span", { class: "badge " + (r.state === "error" ? "bad" : WORKING.includes(r.state) ? "warn" : ((r.summary || {}).overall === "PASS" ? "ok" : "bad")) }, h("span", { class: "dot" }), r.state === "error" ? "Error" : WORKING.includes(r.state) ? "Running" : ((r.summary || {}).overall === "PASS" ? "Passed" : "Failed")),
      h("span", { class: "grow" }, `${title(r.template)}${r.draft ? " · draft" : ""} · ${fmtTin(r.tin)}`), h("span", { class: "muted" }, timeAgo(r.created)))) : h("p", { class: "val-note" }, "Nothing has been validated in this session yet."));
  }

  function drawAll() {
    if (gone) return;
    const s = app.get();
    if (!s.data) { fill(page, head(), s.status === "error" ? errorState(s.error, () => app.load(true).catch(() => {}), "Could not load templates and providers") : h("div", { class: "val-grid" }, skel("100%", 320, { borderRadius: 12 }), skel("100%", 200, { borderRadius: 12 }))); return; }
    fill(page, head(), h("div", { class: "val-grid" }, h("div", { style: { display: "grid", gap: "16px" } }, form, hist), out));
    drawForm(); drawOut(); drawHist();
  }

  drawAll();
  const off = app.subscribe((s) => { if (s.status === "ready" || s.status === "error") refresh(); });
  app.load().catch(() => {});
  refresh();
  return { unmount() { gone = true; off(); clearTimeout(timer); } };
}
