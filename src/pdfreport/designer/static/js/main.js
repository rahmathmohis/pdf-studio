// Boot: build the shell, connect the store to every panel, install keyboard handling.
import { h, $, debounce } from "./ui/dom.js";
import { toast } from "./ui/toast.js";
import { confirmDialog } from "./ui/dialog.js";
import { post } from "./core/api.js";
import { createStore, initialState, primary, layoutRows } from "./core/store.js";
import { createCommands } from "./core/commands.js";
import { SHORTCUTS, installKeys } from "./core/keys.js";
import { renderStage } from "./canvas/stage.js";
import { attachCanvas } from "./canvas/controller.js";
import { neighbour, resizeColumns, clamp } from "./canvas/interact.js";
import { renderOutline } from "./panels/outline.js";
import { renderInspector } from "./panels/inspector.js";
import { renderAssistant } from "./panels/assistant.js";
import { renderPublish } from "./panels/publish.js";
import { renderToolbar } from "./panels/toolbar.js";
import { renderStatus, renderProblems } from "./panels/statusbar.js";

const store = createStore(structuredClone(initialState));
if (window.innerWidth < 900) store.set({ panels: { ...store.get().panels, left: false, right: false } });   // narrow window: panels start closed
const ZOOM_HOME = 1.35;

const scheduleAuto = debounce(() => { const s = store.get(); if (s.autoPreview && s.view && s.preview.pages.length) ui.preview(); }, 1500);
const commands = createCommands(store, { onContentChange: scheduleAuto });

const ui = {
  open: async (name) => {
    const s = store.get();
    if (s.view && s.view.unsaved && !(await confirmDialog({ title: "Switch sub-area?", body: "Unsaved edits stay only in this session.", ok: "Switch" }))) return render();
    try {
      await commands.open(name);
      const a = store.get().overview.sub_areas.find((x) => x.name === name);
      store.set({ report: a.reports[0] || "" });
      ui.preview();
      post("/api/overview").then((o) => store.set({ overview: o })).catch(() => {});
    } catch (e) { render(); }
  },
  async preview() {
    const s = store.get();
    if (!s.view || s.preview.loading) return;
    store.set({ preview: { ...s.preview, loading: true, error: "" } });
    try {
      const r = await commands.enqueue(() => post("/api/preview", { report: s.report, tin: s.tin }));
      store.set((x) => ({ preview: { pages: r.pages, rects: r.rects, loading: false, stale: x.view && x.view.revision !== r.revision, error: "", at: Date.now() } }));
      if (store.get().view.revision !== r.revision) scheduleAuto();
    } catch (e) { store.set((x) => ({ preview: { ...x.preview, loading: false, error: e.message } })); }
  },
  toggle: (k) => store.set((s) => ({ panels: { ...s.panels, [k]: !s.panels[k] } })),
  zoom: (f) => store.set((s) => ({ zoom: f === 0 ? ZOOM_HOME : clamp(s.zoom * f, 0.5, 3) })),
  setReport: (report) => { store.set({ report }); ui.preview(); },
  setAuto: (autoPreview) => store.set({ autoPreview }),
  assistant: () => store.set((s) => ({ panels: { ...s.panels, drawer: s.panels.drawer === "assistant" ? null : "assistant" } })),
  help: () => confirmDialog({ title: "Keyboard shortcuts", ok: "Close", body: h("div", { class: "keys" }, SHORTCUTS.flatMap(([k, d]) => [h("kbd", {}, k), h("span", {}, d)])) }),
  publish: () => store.set((s) => ({ panels: { ...s.panels, drawer: s.panels.drawer === "publish" ? null : "publish" } })),
  async publishNow() {
    if (await confirmDialog({ title: "Publish this draft?", body: "It becomes the live version. The current one is kept so you can roll back.", ok: "Publish" }))
      commands.publish().then(() => { store.set((s) => ({ panels: { ...s.panels, drawer: null } })); refreshOverview(); }).catch(() => {});
  },
  async rollBack() { if (await confirmDialog({ title: "Roll back?", body: "Go back to the version before the last publish.", ok: "Roll back", danger: true })) commands.rollBack().then(refreshOverview).catch(() => {}); },
  async discard() { if (await confirmDialog({ title: "Discard the draft?", body: "The saved draft is deleted and you start again from the published version.", ok: "Discard", danger: true })) commands.discard().then(refreshOverview).catch(() => {}); },
};
const refreshOverview = () => post("/api/overview").then((o) => store.set({ overview: o })).catch(() => {});

// ---- shell ----------------------------------------------------------------------------------------------
const app = $("#app");
const toolbar = h("header", { class: "toolbar" }), rail = h("aside", { class: "rail", "aria-label": "Outline" }), stage = h("main", { class: "stage", "aria-label": "Page" }),
  inspector = h("aside", { class: "inspector", "aria-label": "Inspector" }), drawer = h("aside", { class: "drawer hidden", "aria-label": "Side drawer" }),
  bottom = h("section", { class: "bottom hidden", "aria-label": "Problems" }), statusbar = h("footer", { class: "statusbar" });
app.append(toolbar, h("div", { class: "workspace" }, rail, stage, inspector, drawer), bottom, statusbar);
attachCanvas({ stage, store, commands });

function render() {
  const s = store.get();
  if (!s.overview) return;
  renderToolbar(toolbar, s, commands, ui);
  rail.classList.toggle("hidden", !s.panels.left); inspector.classList.toggle("hidden", !s.panels.right);
  bottom.classList.toggle("hidden", !s.panels.problems); drawer.classList.toggle("hidden", !s.panels.drawer);
  if (s.panels.left) renderOutline(rail, s, commands);
  if (s.panels.right) renderInspector(inspector, s, commands);
  if (s.panels.problems) renderProblems(bottom, s, commands);
  if (s.panels.drawer === "assistant") renderAssistant(drawer, s, commands, store);
  if (s.panels.drawer === "publish") renderPublish(drawer, s, commands, store, ui);
  renderStage(stage, s);
  renderStatus(statusbar, s, store);
}
// Typing in a form field must not be wiped by a re-render of the same field, so skip while one has focus and nothing relevant changed.
let queued = false;
store.subscribe((s, before) => {
  if (queued) return;
  queued = true;
  queueMicrotask(() => { queued = false; const typing = document.activeElement && inspector.contains(document.activeElement) && s.row === before.row && s.view === before.view; if (!typing) render(); else { renderStatus(statusbar, store.get(), store); renderToolbar(toolbar, store.get(), commands, ui); } });
});

// ---- keyboard -------------------------------------------------------------------------------------------
const selectedRows = () => { const s = store.get(); return layoutRows(s).filter((r) => s.selection.includes(r.id)); };
installKeys({
  save: () => store.get().view && store.get().view.unsaved && commands.save().catch(() => {}),
  escape: () => { const s = store.get(); if (s.panels.drawer) store.set({ panels: { ...s.panels, drawer: null } }); else if (s.selection.length) commands.select([]); },
  undo: () => commands.undo().catch(() => {}), redo: () => commands.redo().catch(() => {}),
  duplicate: () => { const id = primary(store.get()); if (id) commands.duplicateRow(id).catch(() => {}); },
  remove: () => { const ids = store.get().selection; if (ids.length) commands.deleteRows(ids).catch(() => {}); },
  toggle: ui.toggle,
  zoom: ui.zoom, help: ui.help,
  nudge([dx, dy], step) {
    const rows = selectedRows(); const s = store.get();
    if (rows.length === 1 && resizeColumns(rows[0].type) && (dx || dy)) {
      const cols = resizeColumns(rows[0].type), col = dx ? cols.w : cols.h;
      if (!col) return;
      return post("/api/row", { id: rows[0].id }).then((r) => {
        const cur = Number(r.fields[col]) || 0;
        return commands.setField(rows[0].id, col, Math.max(1, cur + (dx || dy) * step));
      }).catch(() => {});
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
function swapOps(frameRows, i, j, r) {
  const next = frameRows.slice(); [next[i], next[j]] = [next[j], next[i]];
  return next.map((x, k) => ({ op: "move_row", args: { id: x.id, page: r.page, frame: r.frame, order: k + 1 } }));
}
window.addEventListener("beforeunload", (e) => { const v = store.get().view; if (v && v.unsaved) { e.preventDefault(); e.returnValue = ""; } });

// ---- start ---------------------------------------------------------------------------------------------
async function start() {
  app.querySelector(".boot-error")?.remove();
  commands.setStatus("Connecting to Snowflake…");
  try {
    const o = await post("/api/overview");
    store.set({ overview: o });
    commands.setStatus("");
    if (o.open) { await commands.applyView(o.open); store.set({ report: (o.sub_areas.find((a) => a.name === o.open.sub_area) || {}).reports?.[0] || "" }); ui.preview(); }
  } catch (e) {
    commands.setStatus("");
    app.append(h("div", { class: "boot-error", role: "alert" }, h("h3", {}, "Could not load the Designer"), h("p", {}, e.message),
      h("button", { class: "btn primary", onclick: start }, "Try again")));
  }
}
start();
