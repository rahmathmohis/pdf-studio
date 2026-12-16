// One state object. Panels subscribe to it; nothing reads the DOM to learn state.
export const initialState = {
  overview: null,        // {database, sub_areas[], schema}
  view: null,            // the open draft: {sub_area, code, revision, unsaved, can_undo, can_redo, rows[], problems[]}
  row: null,             // full field values of the primary selected row (for the inspector)
  selection: [],         // selected row ids; the last one is the primary
  part: null,            // the clicked piece inside the primary row: {row: id, key, hover?} (a table cell or a chart element)
  preview: { pages: [], rects: [], loading: false, stale: false, error: "", at: 0 },
  report: "", tin: "352528741", params: {}, filterDefs: [], autoPreview: true, zoom: 1.35,
  panels: { left: true, right: true, problems: false, drawer: null },   // drawer: null | "assistant" | "publish"
  busy: 0, status: { text: "", kind: "" }, proposal: null, ask: "",
  review: { against: "live", changes: null, queries: null, error: "" },   // publish drawer: draft compared with live or previous; null = needs loading
};

export function createStore(state = initialState) {
  const subscribers = new Set();
  return {
    get: () => state,
    set(patch) {
      const before = state;
      state = { ...state, ...(typeof patch === "function" ? patch(state) : patch) };
      for (const fn of subscribers) fn(state, before);
    },
    subscribe(fn) { subscribers.add(fn); return () => subscribers.delete(fn); },
  };
}

export const primary = (s) => s.selection[s.selection.length - 1] || null;
export const rowById = (s, id) => (s.view ? s.view.rows.find((r) => r.id === id) : null) || null;
export const layoutRows = (s) => (s.view ? s.view.rows.filter((r) => r.table === "layout") : []);
