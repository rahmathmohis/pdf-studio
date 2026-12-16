// Finished report: page strip, large page, download and open in a new tab.
import { h, fill } from "../ui/dom.js";
import { icon } from "../ui/icons.js";
import { seconds, plural, tin as fmtTin } from "../core/format.js";
import { pdfUrl, pageUrl } from "./gen-model.js";

export function viewer(job, { title, provider }) {
  let at = 0, fit = true;
  const root = h("section", { class: "card viewer", "aria-label": "Report preview" });
  const big = h("img", { class: "vpage", alt: "" }), strip = h("div", { class: "vstrip", role: "listbox", "aria-label": "Pages" }), cur = h("span", { class: "num" });
  const frame = h("div", { class: "vframe", tabindex: 0, "aria-label": "Page preview. Left and right arrows change page.", onkeydown: (e) => { if (e.key === "ArrowRight") go(at + 1); else if (e.key === "ArrowLeft") go(at - 1); else return; e.preventDefault(); } }, big);
  const fitBtn = h("button", { class: "btn small ghost", onclick: () => { fit = !fit; paint(); } });
  const thumbs = job.pages.map((p, i) => h("button", { class: "vthumb", role: "option", "aria-label": `Page ${p.n}`, onclick: () => go(i) }, h("img", { src: pageUrl(job, p), alt: "", loading: "lazy", draggable: false }), h("span", { class: "num" }, String(p.n))));
  strip.append(...thumbs);
  function go(i) { at = Math.max(0, Math.min(job.pages.length - 1, i)); paint(); thumbs[at].scrollIntoView({ block: "nearest" }); }
  function paint() {
    const p = job.pages[at]; big.src = p ? pageUrl(job, p) : ""; big.alt = `Page ${p ? p.n : ""} of ${job.pages.length}`;
    frame.classList.toggle("fit", fit); fill(fitBtn, icon(fit ? "plus" : "minus", 14), fit ? "Actual size" : "Fit to width");
    thumbs.forEach((t, i) => { t.classList.toggle("on", i === at); t.setAttribute("aria-selected", String(i === at)); });
    cur.textContent = `Page ${p ? p.n : 0} of ${job.pages.length}`;
  }
  root.append(
    h("div", { class: "viewer-head" }, h("div", { class: "grow" }, h("h2", {}, title), h("div", { class: "muted small" }, `${provider || "Provider"}, TIN ${fmtTin(job.tin)}. ${plural(job.pages.length, "page")}, ${plural(job.queries, "query", "queries")}, ${seconds(job.seconds)}`)),
      h("a", { class: "btn", href: pdfUrl(job), target: "_blank", rel: "noopener" }, icon("external", 16), "Open in new tab"), h("a", { class: "btn primary", href: pdfUrl(job, true) }, icon("download", 16), "Download PDF")),
    h("div", { class: "viewer-body" }, strip, h("div", { class: "vmain" }, h("div", { class: "vbar" }, h("button", { class: "btn ghost icon small", "aria-label": "Previous page", onclick: () => go(at - 1) }, icon("chevron-left", 16)), cur,
      h("button", { class: "btn ghost icon small", "aria-label": "Next page", onclick: () => go(at + 1) }, icon("chevron-right", 16)), h("span", { class: "grow" }), fitBtn), frame)));
  paint();
  return root;
}
