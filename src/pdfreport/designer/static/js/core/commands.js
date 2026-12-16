// Every change goes through here: one queue, one place that updates the store from the server's answer.
import { ApiError, post } from "./api.js";
import { primary } from "./store.js";

export function createCommands(store, hooks = {}) {
  let chain = Promise.resolve();

  const setStatus = (text, kind = "") => store.set({ status: { text, kind } });
  const busy = (d) => store.set((s) => ({ busy: s.busy + d }));

  async function loadRow(id) {
    if (!id) return store.set({ row: null });
    try { store.set({ row: await post("/api/row", { id }) }); } catch (e) { store.set({ row: null }); }
  }

  async function applyView(view, extra = {}) {
    const s = store.get();
    const alive = new Set(view.rows.map((r) => r.id));
    const selection = s.selection.filter((id) => alive.has(id));
    store.set({ view, selection, part: s.part && alive.has(s.part.row) ? s.part : null, preview: { ...s.preview, stale: true }, review: { ...s.review, changes: null, queries: null, error: "" }, ...extra });
    const p = primary(store.get());
    await loadRow(p);
    hooks.onContentChange && hooks.onContentChange();
  }

  /** Run `fn` after every earlier command finished. Errors become a status message and a rejected promise. */
  function enqueue(fn) {
    const run = chain.then(async () => { busy(1); try { return await fn(); } finally { busy(-1); } });
    chain = run.catch(() => {});
    return run.catch((e) => { setStatus(e.message, "error"); throw e; });
  }

  const revision = () => (store.get().view ? store.get().view.revision : undefined);
  /** The draft etag from the last server answer: content-addressed, so a second tab on the same draft is caught. */
  const etag = () => (store.get().view ? store.get().view.etag : undefined);

  /** The draft changed in another tab: fetch the latest version so the page shows reality again. */
  async function reloadView() {
    const v = store.get().view;
    if (!v) return;
    const fresh = await post("/api/open", { sub_area: v.sub_area, fresh: false });
    await applyView(fresh, { selection: [] });
  }

  function send(op, args = {}, keepSelection) {
    return enqueue(async () => {
      let view;
      try {
        view = await post("/api/op", { op, args, revision: revision(), etag: etag() });
      } catch (e) {
        if (e instanceof ApiError && e.status === 409) {
          await reloadView().catch(() => {});
          setStatus("Another tab changed this draft; the page now shows the latest version.", "error");
        }
        throw e;
      }
      const extra = {};
      if (view.new_id) extra.selection = [view.new_id];
      if (keepSelection) extra.selection = keepSelection;
      await applyView(view, extra);
      setStatus("");
      return view;
    });
  }

  return {
    open(sub_area, fresh = false) {
      return enqueue(async () => {
        const v = await post("/api/open", { sub_area, fresh });
        store.set({ selection: [], part: null, row: null, proposal: null, preview: { pages: [], rects: [], loading: false, stale: false, error: "", at: 0 } });
        await applyView(v, { selection: [] });
        setStatus(v.from_draft ? "Opened your saved draft." : "Opened the published version as a new draft.", "ok");
        hooks.onOpen && hooks.onOpen(v);
      });
    },
    setField: (id, column, value) => send("set_field", { id, column, value }),
    moveRow: (id, page, frame, order) => send("move_row", { id, page, frame, order }),
    addRow: (table, data) => send("add_row", { table, data }),
    deleteRows: (ids) => (ids.length === 1 ? send("delete_row", { id: ids[0] }, []) : send("batch", { ops: ids.map((id) => ({ op: "delete_row", args: { id } })) }, [])),
    duplicateRow: (id) => send("duplicate_row", { id }),
    /** Several operations as ONE undo step; either all apply or none. */
    batch: (ops, keepSelection) => send("batch", { ops }, keepSelection),
    undo: () => send("undo"),
    redo: () => send("redo"),
    select(ids) { store.set((s) => ({ selection: ids, part: ids.length === 1 && s.part && s.part.row === ids[0] ? s.part : null })); return loadRow(ids[ids.length - 1] || null); },
    /** Select a row and one piece inside it (a table cell, a bar, a title ...). */
    selectPart(id, key) { store.set({ selection: [id], part: key ? { row: id, key } : null }); return loadRow(id); },
    save: () => enqueue(async () => { const v = await post("/api/save"); await applyView(v, { preview: { ...store.get().preview } }); setStatus("Draft saved.", "ok"); }),
    publish: () => enqueue(async () => { const v = await post("/api/publish"); await applyView(v, { selection: [] }); setStatus("Published. The previous version is kept for roll back.", "ok"); }),
    rollBack: () => enqueue(async () => { const v = await post("/api/rollback"); await applyView(v, { selection: [] }); setStatus("Rolled back to the previous version.", "ok"); }),
    discard: () => enqueue(async () => { const v = await post("/api/discard"); await applyView(v, { selection: [] }); setStatus("Draft discarded.", "ok"); }),
    applyView, setStatus, enqueue,
  };
}
