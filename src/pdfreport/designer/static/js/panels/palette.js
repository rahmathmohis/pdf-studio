// Add-row palette: ready-to-edit starting points. Each recipe passes the same validator as any other row.
import { h } from "../ui/dom.js";
import { orderBetween } from "../canvas/interact.js";

export const RECIPES = [
  ["Spacer", "Empty vertical space", { CMPNT_TYPE: "empty_space", SPC_HGHT: 12 }],
  ["Text", "One line from a query", { CMPNT_TYPE: "text", QRY_TXT: "SELECT 'New text' AS TXT", FNT_NM: "Helvetica", FNT_SIZE: 10 }],
  ["Table", "Rows and columns from a query", { CMPNT_TYPE: "table", QRY_TXT: "SELECT 'A' AS C1, 'B' AS C2", HDR_LST: ["Column 1", "Column 2"], FNT_NM: "Helvetica", FNT_SIZE: 9 }],
];

/** Where a new row goes: right after the selected row in its frame (or at the end of the first frame). */
export function insertionPoint(rows, selectedId) {
  const layout = rows.filter((r) => r.table === "layout");
  const at = layout.find((r) => r.id === selectedId) || layout[layout.length - 1];
  const frame = layout.filter((r) => r.page === at.page && r.frame === at.frame).sort((a, b) => a.order - b.order);
  const next = frame[frame.findIndex((r) => r.id === at.id) + 1];
  const between = orderBetween(at.order, next ? next.order : null);   // null when the gap is too small: go to the end of the frame
  return { PAGE_NMBR: at.page, FRM_NUM: at.frame, ROW_ORDR: between ?? Math.floor(frame[frame.length - 1].order) + 1 };
}

export function palette(state, commands, close) {
  const where = insertionPoint(state.view.rows, state.selection[state.selection.length - 1]);
  return h("div", { class: "palette", role: "menu" },
    h("div", { class: "hint" }, "Added after the selected row."),
    ...RECIPES.map(([name, hint, data]) => h("button", { class: "btn", role: "menuitem", style: { justifyContent: "flex-start" },
      onclick: () => { close(); commands.addRow("layout", { ...data, ...where }).catch(() => {}); } }, name, h("span", { class: "hint" }, hint))));
}
