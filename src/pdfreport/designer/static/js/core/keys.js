// All keyboard shortcuts in one table. Typing in a field never triggers them (except Escape and Ctrl+S).
export const SHORTCUTS = [
  ["Ctrl+Z / Ctrl+Y", "Undo / redo"], ["Ctrl+S", "Save draft"], ["Ctrl+D", "Duplicate selected row"], ["Delete", "Delete selected rows"],
  ["Up / Down", "Make a spacer or picture taller or shorter (Shift = 10 pt); otherwise select the previous or next row"],
  ["Left / Right", "Make a picture narrower or wider"], ["Alt+Up / Alt+Down", "Move the row earlier or later"],
  ["Escape", "Clear the selection or close the drawer"], ["[   ]   \\", "Toggle outline, inspector, problems"], ["+  -  0", "Zoom in, out, reset"], ["?", "Show this list"],
];

export function installKeys(handlers) {
  const onKeydown = (e) => {
    if (document.querySelector(".dialog-back, .cmdk-back, .menu-pop")) return;       // an open dialog, palette or menu owns the keyboard
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
    const mod = e.ctrlKey || e.metaKey;
    const k = e.key;
    const call = (name, ...a) => { if (handlers[name]) { e.preventDefault(); handlers[name](...a); } };
    if (mod && k.toLowerCase() === "s") return call("save");
    if (k === "Escape") return handlers.escape && handlers.escape();
    if (typing) return;
    if (mod && k.toLowerCase() === "z") return call(e.shiftKey ? "redo" : "undo");
    if (mod && k.toLowerCase() === "y") return call("redo");
    if (mod && k.toLowerCase() === "d") return call("duplicate");
    if (k === "Delete" || k === "Backspace") return call("remove");
    if (k === "ArrowUp" || k === "ArrowDown" || k === "ArrowLeft" || k === "ArrowRight") {
      const dir = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] }[k];
      return call(e.altKey ? "reorder" : "nudge", dir, e.shiftKey ? 10 : 1);
    }
    if (k === "[") return call("toggle", "left");
    if (k === "]") return call("toggle", "right");
    if (k === "\\") return call("toggle", "problems");
    if (k === "+" || k === "=") return call("zoom", 1.1);
    if (k === "-") return call("zoom", 1 / 1.1);
    if (k === "0") return call("zoom", 0);
    if (k === "?") return call("help");
  };
  document.addEventListener("keydown", onKeydown);
  return () => document.removeEventListener("keydown", onKeydown);      // the Studio is one view of the app: leave no handlers behind
}
