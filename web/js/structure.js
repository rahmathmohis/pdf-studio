// Left-rail resource browser: Structure, Fields, Assets and reusable Design Kits.
import { h, debounce, toast } from "./dom.js";
import { api } from "./api.js";
import { S } from "./state.js";
import { insertLibraryBody, insertPattern } from "./patterns.js";
import { icon } from "./icons.js";
import { fieldKind } from "./fieldpicker.js";
import { command, send } from "./commands.js";
import { openDesign } from "./designkit.js";

const store = { tab: "pages", dataset: "", assets: null, patterns: null, cache: new Map() };
const badges = { Money: "$", Number: "#", Text: "Aa", Date: "◷" };

function makeFilter(host) {
  const input = h("input", { class: "structure-search", type: "search", placeholder: "Filter…", "aria-label": "Filter resources" });
  const filter = debounce(() => {
    const query = input.value.trim().toLowerCase();
    [...host.children].forEach(row => { row.hidden = query && !row.dataset.search.includes(query); });
  }, 150);
  input.oninput = filter;
  return input;
}
function empty(text) { return h("div", { class: "empty" }, text); }
function resourceRow(className, label, detail, name) {
  const row = h("button", { class: className, type: "button", title: name },
    h("span", { class: "structure-field-copy" }, h("b", {}, label), h("small", {}, detail));
  row.dataset.search = `${label} ${detail} ${name}`.toLowerCase();
  return row;
}

function fieldPicker(host) {
  const aliases = S.draft.definition.datasets || [];
  const select = h("select", { class: "structure-dataset", "aria-label": "Field dataset" },
    aliases.map(binding => h("option", { value: binding.dataset_id }, binding.alias));
  if (!store.dataset || !aliases.some(item => item.dataset_id === store.dataset)) store.dataset = aliases[0]?.dataset_id || "";
  select.value = store.dataset;
  select.onchange = () => { store.dataset = select.value; fieldPicker(host); };
  const list = h("div", { class: "structure-list" });
  host.append(select, makeFilter(list), list);
  if (!store.dataset) return list.append(empty("Bind a dataset to browse fields."));
  list.append(h("div", { class: "skeleton" }, "Loading fields…"));
  const datasetId = store.dataset;
  if (!store.cache.has(datasetId)) store.cache.set(datasetId, api.datasetFields(datasetId).catch(() => ({ fields: [] })));
  store.cache.get(datasetId).then(response => {
    list.replaceChildren();
    const rows = response.fields || [];
    if (!rows.length) return list.append(empty("No fields in this dataset."));
    rows.forEach(field => {
      const type = fieldKind(field);
      const row = resourceRow("structure-field", field.label, field.name, `${field.name} · ${type}`);
      row.prepend(h("span", { class: "structure-type" }, badges[type]));
      row.draggable = true;
      row.ondragstart = event => event.dataTransfer.setData("application/x-pdf-field", JSON.stringify({ ...field, dataset_id: datasetId }));
      row.onclick = async () => {
        const binding = aliases.find(item => item.dataset_id === datasetId);
        if (!binding) return toast("Bind this dataset before inserting the field", "warn");
        try {
          await insertLibraryBody({ type: "text", props: { text: `{{ ds.${binding.alias}.first.${field.name} }}` },
            { getTarget: () => ({ pageId: S.selPage }) }, () => {});
        } catch (error) { toast(error.message, "err"); }
      };
      list.append(row);
    });
  });
}

async function assetPicker(host) {
  const list = h("div", { class: "structure-assets" });
  host.append(makeFilter(list), list);
  list.append(h("div", { class: "skeleton" }, "Loading assets…"));
  store.assets ||= api.assets().catch(() => ({ assets: [] }));
  const data = await store.assets;
  list.replaceChildren();
  const images = (data.assets || []).filter(asset => String(asset.mime).startsWith("image/"));
  if (!images.length) return list.append(empty("No image assets yet.");
  for (const asset of images) {
    const id = asset.asset_id || asset.id, name = asset.name || id;
    const row = h("button", { class: "structure-asset", type: "button", title: `${name} · ${asset.mime}` },
      h("img", { src: `/api/assets/${encodeURIComponent(id)}`, alt: name, loading: "lazy" }), h("span", {}, name));
    row.dataset.search = `${name} ${asset.mime}`.toLowerCase();
    row.onclick = async () => {
      try {
        const assets = S.draft.definition.assets || [];
        if (!assets.some(existing => (existing.id || existing) === id)) {
          await send(command("SetProperty", { path: "/assets", value: [...assets,
            { id, name, mime: asset.mime, sha256: asset.sha256 }] }));
        }
        await insertLibraryBody({ type: "image", props: { asset_id: id } },
          { getTarget: () => ({ pageId: S.selPage }) }, () => {});
      } catch (error) { toast(error.message, "err"); }
    };
    list.append(row);
  }
}

async function kitPicker(host) {
  const list = h("div", { class: "structure-list" });
  host.append(makeFilter(list), list);
  list.append(h("div", { class: "skeleton" }, "Loading design kits…"));
  store.patterns ||= Promise.all([api.get("/api/library"), api.get("/api/patterns")]);
  const [library, saved] = await store.patterns;
  list.replaceChildren();
  for (const [preset, label] of [["status", "Status pill"], ["tab", "Numbered tab"], ["labelvalue", "Label + value"]]) {
    const row = resourceRow("structure-pattern", label, "Design kit", `Design kit · ${label}`);
    row.prepend(icon("design"));
    row.onclick = () => openDesign({ preset, options: { getTarget: () => ({ pageId: S.selPage }) }, onChange: () => {} });
    list.append(row);
  }
  for (const item of saved.patterns || []) {
    const row = resourceRow("structure-pattern", item.name, item.lifecycle || "Pattern", item.description || item.name);
    row.prepend(icon("shape"));
    row.onclick = () => Promise.resolve(insertPattern(item, { getTarget: () => ({ pageId: S.selPage }) }, () => {}))
      .catch(error => toast(error.message, "err"));
    list.append(row);
  }
  for (const item of (library.components || []).filter(component => component.group === "Report" || component.group === "Data") {
    const row = resourceRow("structure-pattern", item.name, item.lifecycle || item.group || "Pattern", item.description || item.name);
    row.prepend(icon("shape"));
    row.onclick = () => Promise.resolve(insertPattern(item, { getTarget: () => ({ pageId: S.selPage }) }, () => {}))
      .catch(error => toast(error.message, "err"));
    list.append(row);
  }
}

export function structurePanel() {
  const content = h("div", { class: "structure-content", hidden: store.tab === "pages" });
  const tabButtons = [];
  const tabs = h("nav", { class: "structure-tabs", "aria-label": "Authoring resources" });
  for (const [id, label, glyph] of [["pages", "Structure", "pagebreak"], ["fields", "Fields", "data"], ["assets", "Assets", "image"], ["kits", "Kits", "design"]]) {
    const button = h("button", { class: "structure-tab" + (store.tab === id ? " on" : ""), type: "button",
      "aria-pressed": String(store.tab === id), title: `${label} picker` }, icon(glyph), h("span", {}, label));
    button.onclick = () => {
      store.tab = id;
      tabButtons.forEach(([key, element]) => {
        element.classList.toggle("on", key === id);
        element.setAttribute("aria-pressed", String(key === id));
      });
      content.hidden = id === "pages";
      content.replaceChildren();
      if (id === "fields") fieldPicker(content);
      if (id === "assets") assetPicker(content);
      if (id === "kits") kitPicker(content);
    };
    tabButtons.push([id, button]);
    tabs.append(button);
  }
  return h("section", { class: "structure-panel" }, tabs, content);
}
