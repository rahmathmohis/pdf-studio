// Assets: the images and fonts on the Snowflake stage.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { toast } from "../ui/toast.js";
import { showMenu } from "../ui/menu.js";
import { confirmDialog } from "../ui/dialog.js";
import { skel, errorState, emptyState, spinner } from "../ui/kit.js";
import { post } from "../core/api.js";
import { bytes, timeAgo, dateTime, plural } from "../core/format.js";
import { classify, filterAssets, assetUrl, toBase64 } from "./assets-model.js";

export function mount(el, ctx) {
  ctx.setCrumbs([{ label: "Assets" }]);
  let data = null, tab = "all", q = "", gone = false, loadedFonts = new Set(), uploads = [];
  const body = h("div", { class: "asset-body" }), tools = h("div", { class: "asset-tools" }), upl = h("ul", { class: "uploads", "aria-live": "polite" });
  const picker = h("input", { type: "file", multiple: true, accept: ".png,.jpg,.jpeg,.gif,.svg,.ttf", class: "sr-only", tabindex: -1, "aria-label": "Choose files to upload", onchange: (e) => { upload([...e.target.files]); e.target.value = ""; } });
  const drop = h("div", { class: "dropzone", tabindex: 0, role: "button", "aria-label": "Upload images and fonts. Drop files here or press Enter to choose.", onclick: () => picker.click(), onkeydown: (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), picker.click()) },
    h("span", { class: "dz-ico" }, icon("upload", 22)), h("div", {}, h("b", {}, "Drop images or fonts here, or choose files"), h("div", { class: "muted small" }, "PNG, JPG, GIF, SVG and TrueType (.ttf) fonts, up to 8 MB each. Same name replaces the file.")),
    h("span", { class: "btn" }, icon("plus", 16), "Choose files"), picker);
  ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => upload([...e.dataTransfer.files]));
  el.append(h("div", { class: "screen view-enter" }, h("div", { class: "page-head" }, h("div", {}, h("h1", {}, "Assets"), h("p", {}, "Images and fonts that reports can use, stored on the Snowflake stage. Changes are live for the next report you generate.")),
    h("div", { class: "actions" }, h("button", { class: "btn primary", onclick: () => picker.click() }, icon("upload", 16), "Upload"))), drop, upl, tools, body));

  async function load() {
    fill(body, h("div", { class: "img-grid" }, ...Array.from({ length: 8 }, () => skel("100%", 168, { borderRadius: 12 }))));
    try { data = await post("/api/assets"); } catch (e) { return fill(body, errorState(e, load, "Could not list the assets")); }
    if (!gone) draw();
  }
  function draw() {
    const all = data.files.filter((f) => f.kind === "Images" || f.kind === "Fonts"), imgs = all.filter((f) => f.kind === "Images"), fonts = all.filter((f) => f.kind === "Fonts");
    const list = filterAssets(all, { tab, q });
    const tabBtn = (k, label, n) => h("button", { role: "tab", "aria-selected": String(tab === k), class: tab === k ? "on" : "", onclick: () => { tab = k; draw(); } }, label, h("span", { class: "tab-n" }, String(n)));
    fill(tools, h("div", { class: "seg", role: "tablist", "aria-label": "Asset type" }, tabBtn("all", "All", all.length), tabBtn("images", "Images", imgs.length), tabBtn("fonts", "Fonts", fonts.length)),
      h("div", { class: "input-icon", style: { width: "280px" } }, icon("search", 16), h("input", { type: "search", placeholder: "Search by file name", value: q, "aria-label": "Search assets", autocomplete: "off", oninput: (e) => { q = e.target.value; const p = e.target.selectionStart; draw(); const n = tools.querySelector("input"); n.focus(); n.setSelectionRange(p, p); } })),
      h("span", { class: "grow" }), h("span", { class: "muted small mono trunc", title: data.stage }, data.stage));
    body.replaceChildren();
    if (!list.length) return body.append(emptyState({ ico: "assets", title: all.length ? "No files match" : "No assets yet", body: all.length ? "Try another name, or switch the type." : "Upload a logo or a font and it will be available to every template." }));
    const im = list.filter((f) => f.kind === "Images"), fo = list.filter((f) => f.kind === "Fonts");
    if (im.length) body.append(h("section", {}, h("h2", { class: "asset-h" }, "Images", h("span", { class: "tab-n" }, String(im.length))), h("div", { class: "img-grid" }, ...im.map(tile))));
    if (fo.length) body.append(h("section", {}, h("h2", { class: "asset-h" }, "Fonts", h("span", { class: "tab-n" }, String(fo.length))), h("div", { class: "card font-list" }, ...fo.map(fontRow))));
  }
  const menu = (f) => [{ label: "Copy file name", icon: "copy", onclick: () => navigator.clipboard.writeText(f.name).then(() => toast("Copied " + f.name)).catch(() => toast("Copy is not allowed here.", "error")) },
    { label: "Open in new tab", icon: "external", onclick: () => window.open(assetUrl(f), "_blank", "noopener") }, { sep: true }, { label: "Remove", icon: "trash", danger: true, onclick: () => remove(f) }];
  const more = (f) => h("button", { class: "btn ghost icon small", "aria-label": `Actions for ${f.name}`, "aria-haspopup": "menu", onclick: (e) => showMenu(e.currentTarget, menu(f)) }, icon("more", 18));
  const tile = (f) => h("figure", { class: "atile" }, h("div", { class: "atile-img" }, h("img", { src: assetUrl(f), alt: f.name, loading: "lazy", draggable: false })),
    h("figcaption", {}, h("div", { class: "grow", style: { minWidth: 0 } }, h("div", { class: "atile-name trunc", title: f.name }, f.name), h("div", { class: "muted small", title: dateTime(f.modified) }, `${bytes(f.size)}, ${timeAgo(f.modified)}`)), more(f)));
  function fontRow(f) {
    const fam = "asset-" + f.name.replace(/\W/g, "_"), row = h("div", { class: "frow" }, h("div", { class: "frow-meta" }, h("div", { class: "mono trunc", title: f.name }, f.name), h("div", { class: "muted small" }, `${bytes(f.size)}, ${timeAgo(f.modified)}`)),
      h("div", { class: "frow-sample", style: { fontFamily: `"${fam}", var(--font)` }, "aria-label": "Sample text" }, "The quick brown fox jumps over the lazy dog 0123456789"), more(f));
    const io = new IntersectionObserver((es) => { if (!es.some((e) => e.isIntersecting)) return; io.disconnect(); if (loadedFonts.has(fam)) return; loadedFonts.add(fam);
      new FontFace(fam, `url("${assetUrl(f)}")`).load().then((ff) => document.fonts.add(ff)).catch(() => row.classList.add("nofont")); }, { rootMargin: "100px" });
    io.observe(row); return row;
  }
  async function remove(f) {
    if (!(await confirmDialog({ title: `Remove ${f.name}?`, danger: true, ok: "Remove", ico: "trash", body: "Templates that use this file will fail to render until you upload it again." }))) return;
    try { data = await post("/api/assets/remove", { kind: f.kind, name: f.name }); toast(`Removed ${f.name}.`); draw(); } catch (e) { toast(e.message, "error"); }
  }
  async function upload(files) {
    for (const file of files) {
      const c = classify(file.name, file.size), item = { name: file.name, state: c.error ? "error" : "busy", msg: c.error || "Uploading" };
      uploads.unshift(item); drawUploads();
      if (c.error) continue;
      if (data && data.files.some((x) => x.kind === c.kind && x.name === file.name) && !(await confirmDialog({ title: `Replace ${file.name}?`, ok: "Replace", body: "A file with this name is already on the stage. Reports will use the new one." }))) { item.state = "error"; item.msg = "Skipped"; drawUploads(); continue; }
      try { data = await post("/api/assets/upload", { kind: c.kind, name: file.name, data: await toBase64(file) }); item.state = "ok"; item.msg = "Uploaded"; if (!gone) draw(); toast(`Uploaded ${file.name}.`); }
      catch (e) { item.state = "error"; item.msg = e.message; toast(e.message, "error"); }
      drawUploads();
    }
    setTimeout(() => { uploads = uploads.filter((u) => u.state === "busy" || u.state === "error"); drawUploads(); }, 4000);
  }
  function drawUploads() { if (gone) return; fill(upl, ...uploads.slice(0, 6).map((u) => h("li", { class: "up " + u.state }, u.state === "busy" ? spinner() : icon(u.state === "ok" ? "check" : "alert", 16), h("span", { class: "mono trunc" }, u.name), h("span", { class: "up-msg" }, u.msg)))); }
  load();
  return { unmount() { gone = true; } };
}
