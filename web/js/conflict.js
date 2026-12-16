import { h, toast } from "./dom.js";
import { on, conflictActions } from "./state.js";

export function installConflictDialog() {
  let dialog = null;
  on("save:conflict", conflict => {
    if (!conflict) { dialog?.remove(); dialog = null; return; }
    if (dialog) return;
    const actions = conflictActions();
    const modal = h("dialog", { class: "studio-modal conflict-dialog", "aria-label": "Draft conflict" });
    modal.append(
      h("h2", {}, "This draft changed elsewhere"),
      h("p", {}, "Your edit was not applied. Review the latest server draft, then retry it explicitly or decide what to keep—nothing is discarded automatically."),
      h("div", { class: "modal-actions" },
        h("button", { class: "btn ghost", onclick: () => actions.dismiss() }, "Keep editing offline"),
        h("button", { class: "btn ghost", onclick: () => actions.reload() }, "Discard pending edit"),
        h("button", { class: "btn primary", onclick: async event => {
          event.currentTarget.disabled = true;
          try { await actions.retry(); toast("Pending edit applied to the latest draft."); }
          catch { event.currentTarget.disabled = false; }
        } }, "Review latest & retry"));
    document.body.append(modal);
    modal.addEventListener("close", () => { dialog = null; modal.remove(); });
    dialog = modal;
    modal.showModal();
  });
}
