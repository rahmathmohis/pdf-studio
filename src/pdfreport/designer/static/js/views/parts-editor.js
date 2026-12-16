// The ordered list of page sections in a template: drag to reorder, or use the arrow buttons.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { showMenu } from "../ui/menu.js";
import { href } from "../core/router.js";
import { timeAgo, plural } from "../core/format.js";
import { move, hasDraft } from "./template-model.js";
import { modal } from "../ui/dialog.js";
import { toast } from "../ui/toast.js";
import { post } from "../core/api.js";
import { slug } from "./templates-filter.js";

export function partsEditor({ parts, sections, templateName, onChange, error }) {
  const root = h("div", { class: "parts" });
  let dragFrom = -1;
  const byName = new Map(sections.map((s) => [s.name, s]));
  const set = (next) => { parts = next; onChange(next); paint(); };

  function item(p, i) {
    const s = byName.get(p.sub_area), missing = !s, draft = hasDraft(s);
    const li = h("li", { class: "part" + (missing ? " is-missing" : ""), draggable: "true", dataset: { i } },
      h("span", { class: "grip", "aria-hidden": "true", title: "Drag to reorder" }, icon("grip", 18)),
      h("span", { class: "part-n num" }, String(i + 1)),
      h("div", { class: "part-main" }, h("div", { class: "part-name mono trunc" }, p.sub_area),
        h("div", { class: "part-meta" }, missing ? h("span", { class: "badge bad" }, "Section not found") : [plural(s.rows, "row"), s.updated ? `, updated ${timeAgo(s.updated)}` : "",
          draft ? h("span", { class: "badge warn", title: "A draft of this page exists. Publish it in the Studio to include it." }, "Has a draft") : null])),
      h("select", { class: "per", "aria-label": `Draw ${p.sub_area}`, onchange: (e) => set(parts.map((x, k) => (k === i ? { ...x, per: e.target.value } : x))) },
        h("option", { value: "provider", selected: p.per === "provider" }, "Once per provider"), h("option", { value: "contract", selected: p.per === "contract" }, "Once per contract")),
      h("a", { class: "btn small", href: href("studio", p.sub_area) + "?report=" + encodeURIComponent(templateName), "aria-label": `Open ${p.sub_area} in the Studio`, title: "Open this page in the Studio" }, icon("studio", 14), "Studio"),
      h("div", { class: "part-btns" },
        h("button", { class: "btn ghost icon small", type: "button", "aria-label": `Move ${p.sub_area} up`, disabled: i === 0, onclick: () => set(move(parts, i, i - 1)) }, icon("arrow-up", 16)),
        h("button", { class: "btn ghost icon small", type: "button", "aria-label": `Move ${p.sub_area} down`, disabled: i === parts.length - 1, onclick: () => set(move(parts, i, i + 1)) }, icon("arrow-down", 16)),
        h("button", { class: "btn ghost icon small danger", type: "button", "aria-label": `Remove ${p.sub_area}`, onclick: () => set(parts.filter((_, k) => k !== i)) }, icon("trash", 16))));
    li.addEventListener("dragstart", (e) => { dragFrom = i; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(i)); setTimeout(() => li.classList.add("dragging"), 0); });
    li.addEventListener("dragend", () => { dragFrom = -1; li.classList.remove("dragging"); root.querySelectorAll(".drop-above,.drop-below").forEach((x) => x.classList.remove("drop-above", "drop-below")); });
    li.addEventListener("dragover", (e) => {
      if (dragFrom < 0) return; e.preventDefault();
      const r = li.getBoundingClientRect(), after = e.clientY > r.top + r.height / 2;
      root.querySelectorAll(".drop-above,.drop-below").forEach((x) => x.classList.remove("drop-above", "drop-below"));
      li.classList.add(after ? "drop-below" : "drop-above"); li.dataset.after = after ? "1" : "";
    });
    li.addEventListener("drop", (e) => {
      if (dragFrom < 0) return; e.preventDefault();
      let to = i + (li.dataset.after ? 1 : 0); if (dragFrom < to) to -= 1;
      const from = dragFrom; dragFrom = -1; set(move(parts, from, to));
    });
    return li;
  }

  /** Ask for a page name, create an empty page section and add it to the template. */
  function newPage(per) {
    const title = h("input", { type: "text", placeholder: "e.g. Quality metrics", autocomplete: "off" }), err = h("div", { class: "field-error", role: "alert" });
    modal((close) => {
      const create = h("button", { class: "btn primary", onclick: async () => {
        const t = title.value.trim(); if (!t) return (err.textContent = "Give the page a name.");
        const name = `PDF_${templateName}_${slug(t)}`.toUpperCase();
        create.disabled = true;
        try { await post("/api/section/create", { name, title: t }); sections.push({ name, rows: 3 }); byName.set(name, { name, rows: 3 }); close(name); set([...parts, { sub_area: name, per }]); toast(`Added the page ${t}.`); }
        catch (e) { err.textContent = e.message; create.disabled = false; }
      } }, "Create page");
      return { title: "New blank page", icon: "plus", focus: () => title, body: h("form", { onsubmit: (e) => { e.preventDefault(); create.click(); } }, h("label", { class: "field-label" }, "Page name"), title,
        h("div", { class: "field-help" }, per === "contract" ? "Drawn once for every contract of the provider." : "Drawn once per provider. You design it in the Studio."), err),
        actions: [h("button", { class: "btn", onclick: () => close() }, "Cancel"), create] };
    });
  }
  function addButton() {
    const btn = h("button", { class: "btn", type: "button", "aria-haspopup": "menu", onclick: () => {
      const avail = sections.filter((s) => !parts.some((p) => p.sub_area === s.name));
      showMenu(btn, [{ label: "New blank page", icon: "plus", onclick: () => newPage("provider") }, { label: "New blank page, once per contract", icon: "layers", onclick: () => newPage("contract") }, { sep: true }, ...(avail.length ? avail.map((s) => ({ label: s.name, hint: plural(s.rows, "row"), onclick: () => set([...parts, { sub_area: s.name, per: "provider" }]) })) : [{ heading: "Every existing page is already in this template" }])], { align: "left" });
    } }, icon("plus", 16), "Add page section", icon("chevron-down", 14));
    return btn;
  }
  function paint() {
    fill(root, parts.length ? h("ol", { class: "part-list" }, ...parts.map(item)) : h("div", { class: "part-empty" }, "No page sections yet. A template needs at least one."),
      h("div", { class: "part-foot" }, addButton(), h("span", { class: "hint" }, "Pages are drawn in this order, top to bottom.")), error ? h("div", { class: "field-error", role: "alert" }, error) : null);
  }
  paint();
  return { el: root, get: () => parts };
}
