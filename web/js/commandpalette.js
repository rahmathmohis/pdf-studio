// Ctrl/Cmd+K: navigate to every studio object and action.
import { h } from "./dom.js";
import { api } from "./api.js";
import { S, allComponents, humanField } from "./state.js";
import { undo, redo } from "./commands.js";

let shared;
function score(text, query) {
  const hay = String(text || "").toLowerCase();
  if (hay === query) return 100;
  if (!query.split(/\s+/).filter(Boolean).every(term => hay.includes(term))) return 0;
  return hay.startsWith(query) ? 80 : 50;
}
const route = (hash, label, kind = "Navigate", detail = "") => ({ label, kind, detail, run: () => { location.hash = hash; } });

async function entries() {
  const [templates, datasets, recipes, components] = await Promise.all([
    api.templates().catch(() => ({ templates: [] })), api.datasets().catch(() => ({ datasets: [] })),
    api.recipes().catch(() => []), api.components().catch(() => ({})),
  ]);
  const out = [route("#/templates", "Template library", "Workspace"), route("#/assets", "Assets", "Workspace"),
    route("#/knowledge", "Knowledge", "Workspace"), route("#/bulk", "Bulk PDFs", "Workspace")];
  const tid = S.template?.template_id;
  for (const item of templates.templates || []) out.push(route(`#/t/${item.template_id}/design`, item.name || item.template_id, "Template", item.category || ""));
  for (const item of datasets.datasets || []) {
    const hash = `#/datasets/${encodeURIComponent(item.id)}`;
    out.push(route(hash, item.title || item.id, "Data source", item.kind || ""));
    for (const field of item.fields || []) out.push(route(hash, humanField(field), "Field", `${item.id} · ${field}`));
  }
  if (tid) {
    for (const tab of ["design", "data", "preview", "versions"]) out.push(route(`#/t/${tid}/${tab}`, `${tab} current template`, "Template"));
    for (const page of S.draft.definition.pages || []) out.push({ label: page.name || page.id, kind: "Page", detail: "Current template page",
      run: async () => { location.hash = `#/t/${tid}/design`; (await import("./canvas.js")).showPage(page.id); } });
    for (const found of allComponents()) {
      const name = found.comp.name || found.comp.props?.title || found.comp.props?.text || found.comp.id;
      out.push({ label: String(name).replace(/\{\{[^}]+\}\}/g, "").trim() || found.comp.id, kind: "Element", detail: found.comp.type || found.comp.kind,
        run: () => {
          if (location.hash !== `#/t/${tid}/design`) location.hash = `#/t/${tid}/design`;
          setTimeout(() => window.dispatchEvent(new CustomEvent("pdfstudio-select", { detail: found.comp.id })), 80);
        } });
    }
    out.push({ label: "Open AI panel", kind: "Action", run: () => S.openAiPanel?.() },
      { label: "Undo", kind: "Action", detail: S.commandHistory?.undo_label || "", run: () => undo() },
      { label: "Redo", kind: "Action", detail: S.commandHistory?.redo_label || "", run: () => redo() });
  }
  for (const recipe of Array.isArray(recipes) ? recipes : recipes.recipes || []) out.push({ label: `Insert ${recipe.label}`, kind: "Insert", detail: recipe.description,
    run: () => S.openCatalog?.({ recipeId: recipe.id }) });
  for (const type of Object.keys(components || {})) out.push({ label: `Insert ${type.replaceAll("_", " ")}`, kind: "Insert",
    run: () => S.openCatalog?.({ componentType: type }) });
  return out;
}

export function installCommandPalette() {
  if (shared) return shared;
  const input = h("input", { class: "command-input", placeholder: "Go to a page, element, field, dataset, or action…", role: "combobox", "aria-expanded": "true" });
  const results = h("div", { class: "command-results", role: "listbox" });
  const modal = h("dialog", { class: "command-dialog", "aria-label": "Command palette" },
    h("div", { class: "command-brand" }, h("span", { class: "command-mark" }, "⌘K"), h("b", {}, "PDF & Report Studio")), input, results,
    h("div", { class: "command-note" }, "Type to search · ↑↓ navigate · Enter open · Esc close"));
  let items = [], filtered = [], active = 0, loaded = null;
  function paint() {
    const query = input.value.trim().toLowerCase();
    const candidates = query ? items.filter(item => score(`${item.label} ${item.kind} ${item.detail}`, query)) : [...items];
    candidates.sort((a, b) => score(b.label, query) - score(a.label, query));
    filtered = candidates.slice(0, 60);
    active = Math.min(active, Math.max(0, filtered.length - 1));
    const rows = filtered.map((item, index) => {
      const row = h("button", { type: "button", role: "option", class: "command-row" + (index === active ? " active" : ""),
        "aria-selected": String(index === active),
        onmousemove: () => { active = index; paint(); }, onclick: () => choose(item) });
      const copy = h("span", { class: "command-copy" });
      copy.append(h("span", { class: "command-label" }, item.label), h("span", { class: "command-detail" }, item.detail || ""));
      row.append(h("span", { class: "command-kind" }, item.kind), copy);
      return row;
    });
    if (!rows.length) rows.push(h("div", { class: "empty" }, query ? "No matching results" : "Loading studio index…"));
    results.replaceChildren(...rows);
  }
  function choose(item) { if (modal.open) modal.close(); Promise.resolve(item.run()).catch(() => {}); }
  function open() {
    if (!modal.open) modal.showModal();
    input.value = ""; active = 0; input.focus();
    if (!loaded) loaded = entries().then(value => { items = value; paint(); });
    paint();
  }
  function close() { if (modal.open) modal.close(); }
  input.oninput = () => { active = 0; paint(); };
  input.onkeydown = event => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      active = Math.max(0, Math.min(filtered.length - 1, active + (event.key === "ArrowDown" ? 1 : -1)));
      paint();
    } else if (event.key === "Enter" && filtered[active]) { event.preventDefault(); choose(filtered[active]); }
    else if (event.key === "Escape") { event.preventDefault(); close(); }
  };
  modal.addEventListener("click", event => { if (event.target === modal) close(); });
  document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault(); event.stopPropagation(); open();
    }
  }, true);
  document.body.append(modal);
  shared = { open, close };
  return shared;
}
