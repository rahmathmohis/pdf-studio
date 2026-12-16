// Generate: choose a template and providers, run, watch progress, read the result.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { skel, errorState, emptyState, kindBadge, spinner } from "../ui/kit.js";
import { post } from "../core/api.js";
import { app, liveTemplates, kindOf } from "../core/data.js";
import { href } from "../core/router.js";
import { seconds, timeAgo, plural, tin as fmtTin, count } from "../core/format.js";
import { pickProviders, misfits, isActive, elapsed, STATE, pdfUrl } from "./gen-model.js";
import { viewer } from "./gen-viewer.js";
import { filterForm, complete } from "./filter-form.js";

const PAGE = 40;
let runs = new Map();                    // job id -> job, kept while you move around the app

export function mount(el, ctx) {
  ctx.setCrumbs([{ label: "Generate" }]);
  let gone = false, tpl = ctx.params.template || "", q = "", onlyFit = true, shown = PAGE, current = ctx.query.get("job") || "", timer = null, tick = null;
  const tplParams = new Map(); let form = null, formKey = "";
  const selected = new Set(ctx.query.get("tin") ? [ctx.query.get("tin")] : []);
  const page = h("div", { class: "screen view-enter" }), left = h("div", { class: "gen-left" }), right = h("aside", { class: "gen-right", "aria-label": "Run summary" }), out = h("div", { class: "gen-out" });
  el.append(page);
  const name = (j) => { const p = (app.data ? app.data.providers : []).find((x) => x.tin === j.tin); return p ? p.name : "TIN " + fmtTin(j.tin); };
  const ttitle = (n) => ((app.data && app.data.templates.find((t) => t.name === n)) || {}).title || n;

  function drawAll() {
    if (gone) return;
    const s = app.get(), d = s.data;
    if (!d) { fill(page, head(), s.status === "error" ? errorState(s.error, () => app.load(true).catch(() => {}), "Could not load templates and providers") : h("div", { class: "gen-grid" }, skel("100%", 360, { borderRadius: 12 }), skel("100%", 200, { borderRadius: 12 }))); return; }
    const live = liveTemplates(d);
    if (!tpl || !live.some((t) => t.name === tpl)) tpl = (live[0] || {}).name || "";
    fill(page, head(), h("div", { class: "gen-grid" }, left, right), out);
    if (tpl && !tplParams.has(tpl)) post("/api/template", { name: tpl }).then((r) => { tplParams.set(tpl, r.params || []); if (!gone) drawRight(app.data); }).catch(() => { tplParams.set(tpl, []); });
    drawLeft(d, live); drawRight(d); drawOut();
  }
  const head = () => h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Generate reports"), h("p", {}, "Pick a template and one or more providers. Each provider gets its own PDF, drawn from live Snowflake data.")));

  function drawLeft(d, live) {
    const t = live.find((x) => x.name === tpl), kind = kindOf(t);
    const list = pickProviders(d.providers, { q, kind, onlyFit });
    fill(left, 
      h("section", { class: "card step" }, h("div", { class: "step-head" }, h("span", { class: "step-n" }, "1"), h("div", {}, h("h2", {}, "Template"), h("p", {}, "The report to draw for each provider."))),
        h("div", { class: "tpl-pick", role: "radiogroup", "aria-label": "Template" }, ...live.map((x) => h("label", { class: "tpl-opt" + (x.name === tpl ? " on" : "") },
          h("input", { type: "radio", name: "tpl", value: x.name, checked: x.name === tpl, onchange: () => { tpl = x.name; history.replaceState(null, "", href("generate", tpl)); shown = PAGE; drawAll(); } }),
          h("span", { class: "tpl-t" }, x.title), h("span", { class: "tpl-m" }, kindBadge(x.informational), h("span", { class: "muted" }, plural(x.pages, "page"))))))),
      h("section", { class: "card step" }, h("div", { class: "step-head" }, h("span", { class: "step-n" }, "2"), h("div", { class: "grow" }, h("h2", {}, "Providers"), h("p", {}, `Pick the providers to report on. This template needs ${kind} data.`)),
        h("div", { class: "seg compact", role: "group", "aria-label": "Provider filter" }, h("button", { class: onlyFit ? "on" : "", "aria-pressed": String(onlyFit), onclick: () => { onlyFit = true; shown = PAGE; drawLeft(d, live); } }, "Fits this template"),
          h("button", { class: !onlyFit ? "on" : "", "aria-pressed": String(!onlyFit), onclick: () => { onlyFit = false; shown = PAGE; drawLeft(d, live); } }, "All providers"))),
        h("div", { class: "prov-tools" }, h("div", { class: "input-icon grow" }, icon("search", 16), h("input", { id: "gen-q", type: "search", placeholder: "Search by provider name or TIN", value: q, autocomplete: "off", "aria-label": "Search providers",
          oninput: (e) => { q = e.target.value; shown = PAGE; const pos = e.target.selectionStart; drawLeft(d, live); const n = left.querySelector("#gen-q"); n.focus(); n.setSelectionRange(pos, pos); } })),
          h("span", { class: "muted small num", role: "status" }, `${count(list.length)} of ${count(d.providers.length)}`)),
        list.length ? h("ul", { class: "prov-list" }, ...list.slice(0, shown).map((p) => provRow(p, kind))) : emptyState({ ico: "search", title: onlyFit ? `No providers have ${kind} data` : "No providers match", body: onlyFit && d.providers.length ? "Switch to All providers to see everyone." : "Try another name or TIN." }),
        list.length > shown ? h("div", { class: "prov-more" }, h("button", { class: "btn small", onclick: () => { shown += PAGE; drawLeft(d, live); } }, `Show ${Math.min(PAGE, list.length - shown)} more`)) : null));
  }
  function provRow(p, kind) {
    const fit = kind === "informational" ? p.informational : p.interim, on = selected.has(p.tin);
    return h("li", {}, h("label", { class: "prov" + (on ? " on" : "") + (fit ? "" : " nofit") },
      h("input", { type: "checkbox", checked: on, "aria-label": `${p.name || p.tin}, TIN ${p.tin}`, onchange: (e) => { e.target.checked ? selected.add(p.tin) : selected.delete(p.tin); e.target.closest(".prov").classList.toggle("on", e.target.checked); drawRight(app.data); } }),
      h("span", { class: "prov-name trunc" }, p.name || "Unnamed provider"), h("span", { class: "prov-tin mono" }, fmtTin(p.tin)), h("span", { class: "prov-c num muted" }, plural(p.contracts, "contract")),
      h("span", { class: "prov-k" }, p.interim ? h("span", { class: "badge outline" }, "Interim") : null, p.informational ? h("span", { class: "badge info" }, "Informational") : null)));
  }

  function ensureForm() {
    const params = tplParams.get(tpl) || [], first = [...selected][0] || "", key = tpl + "|" + (params.some((p) => p.level === "provider") ? first : "") + "|" + params.length;
    if (key !== formKey) { formKey = key; form = params.length ? filterForm({ template: tpl, params, tin: first, onChange: () => drawRight(app.data) }) : null; }
    return { params, form };
  }
  function drawRight(d) {
    if (!d) return;
    const { params, form: fm } = ensureForm(), ready = !params.length || complete(params, fm ? fm.values() : {});
    const t = d.templates.find((x) => x.name === tpl), tins = [...selected], bad = t ? misfits(d.providers, tins, kindOf(t)) : [];
    fill(right, h("section", { class: "card step run-card" }, h("div", { class: "step-head" }, h("span", { class: "step-n" }, "3"), h("div", {}, h("h2", {}, "Run"), h("p", {}, t ? t.title : ""))),
      params.length && fm ? h("div", { class: "filters-box" }, h("h3", { class: "filters-t" }, icon("filter", 16), "Report filters"), fm.el) : null,
      tins.length ? h("div", { class: "chips sel-chips" }, ...tins.slice(0, 30).map((tn) => { const p = d.providers.find((x) => x.tin === tn); return h("span", { class: "chip removable" }, h("span", { class: "trunc" }, p ? p.name : tn),
        h("button", { "aria-label": `Remove ${p ? p.name : tn}`, onclick: () => { selected.delete(tn); drawAll(); } }, icon("x", 12))); }), tins.length > 30 ? h("span", { class: "muted small" }, `+${tins.length - 30} more`) : null)
        : h("p", { class: "muted none-sel" }, "No providers selected yet."),
      bad.length ? h("div", { class: "note warn", role: "status" }, icon("alert", 16), h("span", {}, `${plural(bad.length, "selected provider")} ${bad.length === 1 ? "has" : "have"} no ${kindOf(t)} data. ${bad.length === 1 ? "Its" : "Their"} report may be empty or fail.`)) : null,
      tins.length > 8 ? h("div", { class: "note", role: "status" }, icon("clock", 16), h("span", {}, `Each report takes 10 to 40 seconds. ${tins.length} will take a few minutes.`)) : null,
      h("div", { class: "run-actions" }, h("button", { class: "btn primary large grow", disabled: !tins.length || !t || !ready, title: ready ? "" : "Choose the required filters first", onclick: run }, icon("play", 16), tins.length ? `Generate ${plural(tins.length, "report")}` : "Generate"), tins.length ? h("button", { class: "btn ghost", onclick: () => { selected.clear(); drawAll(); } }, "Clear") : null)));
  }
  async function run() {
    const tins = [...selected]; if (!tins.length) return;
    try { const r = await post("/api/render", { template: tpl, tins, params: form ? form.values() : {} }); r.jobs.forEach((j) => runs.set(j.id, j)); current = ""; toast(`Started ${plural(r.jobs.length, "report")}.`); drawOut(); poll(); out.scrollIntoView({ behavior: "smooth", block: "start" }); }
    catch (e) { toast(e.message, "error"); }
  }

  // ---- runs
  function drawOut() {
    const jobs = [...runs.values()].sort((a, b) => b.created - a.created), active = jobs.filter((j) => !j.old && isActive(j));
    const sel = runs.get(current) || null;
    out.replaceChildren();
    if (!jobs.length) return;
    out.append(h("div", { class: "runs-head" }, h("h2", {}, "Runs"), active.length ? h("span", { class: "badge info" }, spinner(), `${active.length} in progress`) : null));
    out.append(h("div", { class: "run-cards" }, ...jobs.filter((j) => isActive(j) || j.state === "error" || j.id === current).slice(0, 12).map((j) => runCard(j))));
    if (sel && sel.state === "done") out.append(viewer(sel, { title: ttitle(sel.template), provider: name(sel) }));
    out.append(h("section", { class: "card" }, h("div", { class: "card-head" }, icon("history", 18), h("h2", {}, "Recent runs"), h("span", { class: "muted small" }, "Kept until the server restarts")),
      h("div", { class: "table-wrap" }, h("table", { class: "ttable runs-table" }, h("thead", {}, h("tr", {}, ...["Template", "Provider", "Status", "Time", "Started", ""].map((x) => h("th", { scope: "col" }, x)))),
        h("tbody", {}, ...jobs.map((j) => h("tr", { class: j.id === current ? "cur" : "" }, h("td", {}, h("a", { href: href("t", j.template) }, ttitle(j.template))), h("td", {}, h("div", { class: "trunc", style: { maxWidth: "320px" } }, name(j)), h("div", { class: "mono muted small" }, fmtTin(j.tin))),
          h("td", {}, stateBadge(j)), h("td", { class: "num", "data-job-time": j.id }, seconds(elapsed(j))), h("td", { class: "muted" }, timeAgo(j.created)),
          h("td", { class: "c-act" }, j.state === "done" ? h("div", { class: "row-actions" }, h("button", { class: "btn small", onclick: () => { current = j.id; drawOut(); out.querySelector(".viewer")?.scrollIntoView({ behavior: "smooth", block: "start" }); } }, icon("eye", 14), "View"),
            h("a", { class: "btn small ghost icon", "aria-label": "Download PDF", href: pdfUrl(j, true) }, icon("download", 14))) : null))))))));
  }
  const stateBadge = (j) => { const [tone, label] = STATE[j.state] || ["", j.state]; return h("span", { class: "badge " + tone }, isActive(j) ? spinner() : h("span", { class: "dot" }), label); };
  function runCard(j) {
    return h("article", { class: "run-card2 " + j.state + (j.id === current ? " cur" : ""), "aria-label": `${ttitle(j.template)} for ${name(j)}` },
      h("div", { class: "rc-top" }, h("div", { class: "grow", style: { minWidth: 0 } }, h("div", { class: "rc-name trunc" }, name(j)), h("div", { class: "muted small" }, `${ttitle(j.template)}, TIN ${fmtTin(j.tin)}`)), stateBadge(j)),
      isActive(j) ? h("div", { class: "progress", role: "progressbar", "aria-label": "Generating" }, h("span", { class: j.state })) : null,
      h("div", { class: "rc-foot" }, h("span", { class: "num muted", "data-job-time": j.id }, j.state === "queued" ? "Waiting for a free worker" : seconds(elapsed(j))),
        j.state === "done" ? h("button", { class: "btn small", onclick: () => { current = j.id; drawOut(); } }, "View pages") : null),
      j.state === "error" ? h("div", { class: "rc-err", role: "alert" }, icon("alert", 14), h("span", {}, j.message || "The report failed.")) : null);
  }
  async function poll() {
    clearTimeout(timer);
    try { const r = await post("/api/jobs"); for (const j of r.jobs) { const before = runs.get(j.id); runs.set(j.id, j); if (before && isActive(before) && j.state === "done" && !current) current = j.id; if (before && isActive(before) && j.state === "error") toast(`Report for ${name(j)} failed.`, "error"); } }
    catch { /* the pill shows connection trouble; keep trying */ }
    if (gone) return;
    if (!tick) tick = setInterval(() => out.querySelectorAll("[data-job-time]").forEach((n) => { const j = runs.get(n.dataset.jobTime); if (j && isActive(j) && j.state === "running") n.textContent = seconds(elapsed(j)); }), 1000);
    const wasActive = [...runs.values()].some(isActive); drawOut();
    if (wasActive) timer = setTimeout(poll, 1500);
  }

  drawAll();
  const off = app.subscribe((s) => { if (s.status === "ready" || s.status === "error") { drawAll(); } });
  app.load().catch(() => {});
  poll();
  return { unmount() { gone = true; off(); clearTimeout(timer); clearInterval(tick); } };
}
