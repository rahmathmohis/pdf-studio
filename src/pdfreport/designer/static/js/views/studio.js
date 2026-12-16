// Studio: the page editor (outline, canvas, inspector, assistant and publish drawers) inside the app shell.
import { h, $, debounce, fill } from "../ui/dom.js";
import { toast } from "../ui/toast.js";
import { confirmDialog } from "../ui/dialog.js";
import { errorState, skel } from "../ui/kit.js";
import { post } from "../core/api.js";
import { app, reportsUsing, fits } from "../core/data.js";
import { href } from "../core/router.js";
import { createStore, initialState, primary, layoutRows } from "../core/store.js";
import { createCommands } from "../core/commands.js";
import { SHORTCUTS, installKeys } from "../core/keys.js";
import { renderStage } from "../canvas/stage.js";
import { attachCanvas } from "../canvas/controller.js";
import { neighbour, resizeColumns, clamp } from "../canvas/interact.js";
import { renderOutline } from "../panels/outline.js";
import { renderInspector } from "../panels/inspector.js";
import { renderAssistant } from "../panels/assistant.js";
import { renderPublish } from "../panels/publish.js";
import { renderToolbar, renderPreviewBar } from "../panels/toolbar.js";
import { renderStatus, renderProblems } from "../panels/statusbar.js";
import { studioIndex } from "./studio-index.js";
import { filterForm, complete } from "./filter-form.js";
import { combobox } from "../ui/combobox.js";

const ZOOM_HOME = 1.35;

export async function mount(el, ctx) {
  const sub = ctx.params.sub;
  if (!sub) { ctx.setCrumbs([{ label: "Studio" }]); ctx.shell.setFlush(false); return studioIndex(el, ctx); }
  ctx.setCrumbs([{ label: "Templates", href: "#/" }, { label: "Studio", href: href("studio") }, { label: sub }]);
  let gone = false;
  const store = createStore(structuredClone(initialState));
  if (window.innerWidth < 1100) store.set({ panels: { ...store.get().panels, left: false, right: false } });     // narrow window: panels start closed
  const scheduleAuto = debounce(() => { const s = store.get(); if (!gone && s.autoPreview && s.view && s.preview.pages.length) ui.preview(); }, 1500);
  const commands = createCommands(store, { onContentChange: scheduleAuto });
  const refreshOverview = () => post("/api/overview").then((o) => { if (!gone) store.set({ overview: o }); }).catch(() => {});
  const afterChange = () => { refreshOverview(); app.load(true).catch(() => {}); };      // a published page changes the template thumbnails

  /** A zoom that fits the first page into the stage (the stage is narrower when the side panels are open). */
  const fitZoom = (s) => { const w = s.preview.pages[0] && s.preview.pages[0].width; return w && stage.clientWidth > 200 ? clamp(Math.round(((stage.clientWidth - 64) / w) * 20) / 20, 0.5, ZOOM_HOME) : ZOOM_HOME; };
  // Report filters (report month, contract...) of the template the preview is drawn with.
  const tpls = new Map(); let ffm = null, fkey = "", fparams = [];
  async function syncFilters() {
    const s = store.get(); if (!s.report) return;
    if (!tpls.has(s.report)) { try { tpls.set(s.report, (await post("/api/template", { name: s.report })).params || []); } catch { tpls.set(s.report, []); } }
    if (gone) return;
    fparams = tpls.get(s.report); store.set({ filterDefs: fparams.map((p) => ({ name: p.name, label: p.label })) });
    const key = s.report + "|" + (fparams.some((p) => p.level === "provider") ? s.tin : "") + "|" + fparams.length;
    if (key === fkey) return;
    fkey = key; store.set({ params: {} });
    ffm = fparams.length ? filterForm({ template: s.report, params: fparams, tin: s.tin, onChange: (v) => { const before = JSON.stringify(store.get().params); store.set({ params: v }); if (JSON.stringify(v) !== before && complete(fparams, v)) ui.preview(); } }) : null;
    render();
  }
  const ui = {
    filtersEl: () => (ffm ? ffm.el : null),
    open: (name) => (location.hash = href("studio", name) + (store.get().report ? "?report=" + encodeURIComponent(store.get().report) : "")),
    async preview() {
      const s = store.get();
      if (!s.view || s.preview.loading) return;
      await syncFilters();
      if (fparams.length && !complete(fparams, store.get().params || {})) { store.set((x) => ({ preview: { ...x.preview, error: "Choose the report filters above to draw the page." } })); return; }
      store.set({ preview: { ...s.preview, loading: true, error: "" } });
      try {
        const r = await commands.enqueue(() => post("/api/preview", { report: s.report, tin: s.tin, params: store.get().params || {} }));
        if (gone) return;
        const first = !store.get().preview.pages.length;
        store.set((x) => ({ preview: { pages: r.pages, rects: r.rects, loading: false, stale: x.view && x.view.revision !== r.revision, error: "", at: Date.now() } }));
        if (first) ui.zoom(0);
        if (store.get().view.revision !== r.revision) scheduleAuto();
      } catch (e) { if (!gone) store.set((x) => ({ preview: { ...x.preview, loading: false, error: e.message } })); }
    },
    toggle: (k) => store.set((s) => ({ panels: { ...s.panels, [k]: !s.panels[k] } })),
    zoom: (f) => store.set((s) => ({ zoom: f === 0 ? fitZoom(s) : clamp(s.zoom * f, 0.5, 3) })),
    setReport(report) { const t = app.template(report); store.set({ report, ...(t && t.sample_tin ? { tin: t.sample_tin } : {}) }); ui.preview(); },
    setTin(tin) { store.set({ tin }); ui.preview(); },
    setAuto: (autoPreview) => store.set({ autoPreview }),
    assistant: () => store.set((s) => ({ panels: { ...s.panels, drawer: s.panels.drawer === "assistant" ? null : "assistant" } })),
    help: () => confirmDialog({ title: "Studio shortcuts", ok: "Close", cancel: "Done", ico: "keyboard", body: h("div", { class: "keys" }, SHORTCUTS.flatMap(([k, d]) => [h("kbd", {}, k), h("span", {}, d)])) }),
    publish: () => store.set((s) => ({ panels: { ...s.panels, drawer: s.panels.drawer === "publish" ? null : "publish" } })),
    async publishNow() {
      if (await confirmDialog({ title: "Publish this draft?", body: "It becomes the live version. The current one is kept so you can roll back.", ok: "Publish" }))
        commands.publish().then(() => { store.set((s) => ({ panels: { ...s.panels, drawer: null } })); toast("Published. The previous version is kept for roll back."); afterChange(); }).catch(() => {});
    },
    async rollBack() { if (await confirmDialog({ title: "Roll back?", body: "Go back to the version before the last publish.", ok: "Roll back", danger: true })) commands.rollBack().then(afterChange).catch(() => {}); },
    async discard() { if (await confirmDialog({ title: "Discard the draft?", body: "The saved draft is deleted and you start again from the published version.", ok: "Discard", danger: true })) commands.discard().then(afterChange).catch(() => {}); },
    /** Which provider the preview uses: only those with data this template can show. */
    providerSelect() {
      const s = store.get(), t = app.template(s.report), provs = (app.data ? app.data.providers : []).filter((p) => !t || fits(p, t));
      if (!provs.length) return null;
      const list = provs.some((p) => p.tin === s.tin) ? provs : [{ tin: s.tin, name: "TIN " + s.tin }, ...provs];
      return combobox({ id: "pv-prov", label: "Preview provider", options: list.map((p) => ({ value: p.tin, label: p.name || p.tin })), value: s.tin, placeholder: "Type a provider name or TIN", onPick: (v) => v && ui.setTin(v) });
    },
  };

  // ---- layout ----
  const toolbar = h("header", { class: "toolbar", role: "toolbar", "aria-label": "Studio" }), rail = h("aside", { class: "rail", "aria-label": "Outline" }), stage = h("main", { class: "stage", "aria-label": "Page" }),
    inspector = h("aside", { class: "inspector", "aria-label": "Inspector" }), drawer = h("aside", { class: "drawer hidden", "aria-label": "Side drawer" }),
    pbar = h("div", { class: "previewbar" }), center = h("div", { class: "center" }), bottom = h("section", { class: "bottom hidden", "aria-label": "Problems" }), statusbar = h("footer", { class: "statusbar" });
  const loading = h("div", { class: "studio-loading" }, skel(260, 18), skel(420, 14, { marginTop: 10 }));
  center.append(pbar, stage);
  el.append(toolbar, h("div", { class: "workspace" }, rail, center, inspector, drawer), bottom, statusbar);
  stage.append(loading);
  const detach = attachCanvas({ stage, store, commands });

  function render() {
    const s = store.get();
    if (!s.overview || gone) return;
    renderToolbar(toolbar, s, commands, ui); renderPreviewBar(pbar, s, ui);
    rail.classList.toggle("hidden", !s.panels.left); inspector.classList.toggle("hidden", !s.panels.right);
    bottom.classList.toggle("hidden", !s.panels.problems); drawer.classList.toggle("hidden", !s.panels.drawer);
    if (s.panels.left) renderOutline(rail, s, commands);
    if (s.panels.right) renderInspector(inspector, s, commands);
    if (s.panels.problems) renderProblems(bottom, s, commands);
    if (s.panels.drawer === "assistant") renderAssistant(drawer, s, commands, store);
    if (s.panels.drawer === "publish") renderPublish(drawer, s, commands, store, ui);
    if (s.view) loading.remove();
    renderStage(stage, s);
    renderStatus(statusbar, s, store);
  }
  // Typing in a form field must not be wiped by a re-render of the same field, so skip while one has focus and nothing relevant changed.
  let queued = false;
  const unsub = store.subscribe((s, before) => {
    if (queued) return;
    queued = true;
    queueMicrotask(() => { queued = false; const typing = document.activeElement && inspector.contains(document.activeElement) && s.row === before.row && s.view === before.view; if (!typing) render(); else { renderStatus(statusbar, store.get(), store); renderToolbar(toolbar, store.get(), commands, ui); renderPreviewBar(pbar, store.get(), ui); } });
  });

  // ---- keyboard ----
  const selectedRows = () => { const s = store.get(); return layoutRows(s).filter((r) => s.selection.includes(r.id)); };
  const swapOps = (frameRows, i, j, r) => { const next = frameRows.slice(); [next[i], next[j]] = [next[j], next[i]]; return next.map((x, k) => ({ op: "move_row", args: { id: x.id, page: r.page, frame: r.frame, order: k + 1 } })); };
  const uninstallKeys = installKeys({
    save: () => store.get().view && store.get().view.unsaved && commands.save().then(() => toast("Draft saved.")).catch(() => {}),
    escape: () => { const s = store.get(); if (s.panels.drawer) store.set({ panels: { ...s.panels, drawer: null } }); else if (s.part) store.set({ part: null }); else if (s.selection.length) commands.select([]); },
    undo: () => commands.undo().catch(() => {}), redo: () => commands.redo().catch(() => {}),
    duplicate: () => { const id = primary(store.get()); if (id) commands.duplicateRow(id).catch(() => {}); },
    remove: () => { const ids = store.get().selection; if (ids.length) commands.deleteRows(ids).catch(() => {}); },
    toggle: ui.toggle, zoom: ui.zoom, help: ui.help,
    nudge([dx, dy], step) {
      const rows = selectedRows(); const s = store.get();
      if (rows.length === 1 && resizeColumns(rows[0].type) && (dx || dy)) {
        const cols = resizeColumns(rows[0].type), col = dx ? cols.w : cols.h;
        if (!col) return;
        return post("/api/row", { id: rows[0].id }).then((r) => commands.setField(rows[0].id, col, Math.max(1, (Number(r.fields[col]) || 0) + (dx || dy) * step))).catch(() => {});
      }
      if (dy) { const id = neighbour(layoutRows(s), primary(s), dy); if (id) commands.select([id]); }
    },
    reorder([, dy]) {
      const s = store.get(), id = primary(s); if (!id || !dy) return;
      const rows = layoutRows(s), r = rows.find((x) => x.id === id), inFrame = rows.filter((x) => x.page === r.page && x.frame === r.frame).sort((a, b) => a.order - b.order);
      const i = inFrame.findIndex((x) => x.id === id), j = i + dy;
      if (j < 0 || j >= inFrame.length) return;
      commands.batch(swapOps(inFrame, i, j, r), [id]).catch(() => {});
    },
  });
  const onUnload = (e) => { const v = store.get().view; if (v && v.unsaved) { e.preventDefault(); e.returnValue = ""; } };
  window.addEventListener("beforeunload", onUnload);

  // ---- start ----
  async function start() {
    commands.setStatus("Connecting to Snowflake");
    try {
      const [o] = await Promise.all([post("/api/overview"), app.load().catch(() => null)]);
      if (gone) return;
      const area = o.sub_areas.find((a) => a.name === sub);
      if (!area) throw new Error(`There is no page section called ${sub}.`);
      const wanted = ctx.query.get("report"), used = reportsUsing(app.data, sub).map((t) => t.name);
      const report = area.reports.includes(wanted) ? wanted : used[0] || area.reports[0] || "";
      const t = app.template(report);
      store.set({ overview: o, report, ...(t && t.sample_tin ? { tin: t.sample_tin } : {}) });
      ctx.setCrumbs([{ label: "Templates", href: "#/" }, ...(t ? [{ label: t.title, href: href("t", t.name) }] : []), { label: sub }]);
      if (o.open && o.open.sub_area === sub) await commands.applyView(o.open); else await commands.open(sub);
      commands.setStatus("");
      ui.preview();
    } catch (e) {
      if (gone) return;
      commands.setStatus("");
      fill(stage, errorState(e, () => { fill(stage, loading); start(); }, "Could not open this page section"));
    }
  }
  start();

  return {
    unmount() { gone = true; unsub(); uninstallKeys(); detach(); window.removeEventListener("beforeunload", onUnload); },
    canLeave: async (next) => { const v = store.get().view; return !(v && v.unsaved) || confirmDialog({ title: "Leave with unsaved edits?", body: "Edits that are not saved as a draft stay in this session only until you open another page section.", ok: "Leave", cancel: "Keep editing", danger: true }); },
  };
}
