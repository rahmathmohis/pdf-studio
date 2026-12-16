import { h } from "../dom.js";
export function virtualList({ items, rowHeight = 32, height = 480, renderRow, labelledBy }) {
  const host = h("div", { class: "virtual-list", role: "presentation", style: `height:${height}px;position:relative;overflow:auto` });
  const spacer = h("div", { style: `height:${items.length * rowHeight}px;position:relative` });
  host.append(spacer);
  let queued = false;
  function draw() {
    queued = false;
    const start = Math.max(0, Math.floor(host.scrollTop / rowHeight) - 4);
    const end = Math.min(items.length, Math.ceil((host.scrollTop + host.clientHeight) / rowHeight) + 4);
    spacer.replaceChildren(...items.slice(start, end).map((item, offset) => {
      const index = start + offset;
      const row = renderRow(item, index);
      row.style.position = "absolute";
      row.style.top = `${index * rowHeight}px`;
      row.style.left = row.style.right = "0";
      row.style.minHeight = `${rowHeight}px`;
      return row;
    }));
    host.setAttribute("aria-rowcount", String(items.length));
  }
  host.addEventListener("scroll", () => {
    if (!queued) { queued = true; requestAnimationFrame(draw); }
  }, { passive: true });
  if (labelledBy) host.setAttribute("aria-labelledby", labelledBy);
  host.refresh = next => { items = next; spacer.style.height = `${items.length * rowHeight}px`; draw(); };
  draw();
  return host;
}
