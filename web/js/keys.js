// One keyboard contract for the whole studio.
export const SHORTCUTS = [
  ["Ctrl/Cmd+K", "Command palette"], ["V / H / T / R", "Select / pan / text / box"],
  ["A", "Add catalog"], ["Ctrl/Cmd+Z · Shift+Z · Y", "Undo / redo"],
  ["Ctrl/Cmd+D", "Duplicate"], ["Ctrl/Cmd+G", "Group"], ["Ctrl/Cmd+C / V", "Copy / paste"],
  ["Delete / Backspace", "Delete unlocked selection"], ["Arrow / Shift+Arrow", "Nudge 1 pt / 10 pt"],
  ["Ctrl/Cmd+Shift+Arrow", "Move across valid parents"], ["[ / ]", "Layer backward / forward"],
  ["Ctrl/Cmd+S", "Flush edits"], ["Ctrl/Cmd+Enter", "Preview"], ["1 / 2 / 3", "Structure / inspector / AI"],
];

export function handleShortcut(event, actions, { readOnly = false } = {}) {
  const target = event.target;
  const typing = target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));
  const mod = event.ctrlKey || event.metaKey;
  const key = event.key.toLowerCase();
  const call = (name, ...args) => {
    if (!actions[name]) return false;
    event.preventDefault();
    actions[name](...args);
    return true;
  };
  if (mod && key === "k") return false;
  if (mod && key === "s") return call("save");
  if (mod && key === "enter") return call("preview");
  if (typing) return false;
  if (key === "escape") return call("escape");
  if (key === "?") return call("help");
  if (key === "1") return call("panel", "pages");
  if (key === "2") return call("panel", "properties");
  if (key === "3") return call("panel", "ai");
  if (readOnly) return false;
  if (mod && key === "z") return call(event.shiftKey ? "redo" : "undo");
  if (mod && key === "y") return call("redo");
  if (mod && key === "d") return call("duplicate");
  if (mod && key === "g") return call("group");
  if (mod && key === "c") return call("copy");
  if (mod && key === "v") return call("paste");
  if (key === "v" && !mod) return call("tool", "select");
  if (key === "h" && !mod) return call("tool", "pan");
  if (key === "t" && !mod) return call("insertText");
  if (key === "r" && !mod) return call("insertBox");
  if (key === "a" && !mod) return call("add");
  if (key === "[") return call("layer", -1);
  if (key === "]") return call("layer", 1);
  if (key === "delete" || key === "backspace") return call("remove");
  if (["arrowleft", "arrowright", "arrowup", "arrowdown"].includes(key)) {
    const arrow = key[0].toUpperCase() + key.slice(1);
    return call("nudge", arrow, mod && event.shiftKey, event.shiftKey ? 10 : 1);
  }
  return false;
}
