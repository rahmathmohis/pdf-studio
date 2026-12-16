// Command palette ranking: every word of the query must appear; earlier and word-start matches rank higher. Pure, so it is unit tested.
export function score(item, words) {
  const label = item.label.toLowerCase(), hay = (item.label + " " + (item.hint || "") + " " + (item.keywords || "")).toLowerCase();
  let total = 0;
  for (const w of words) {
    const at = hay.indexOf(w);
    if (at < 0) return -1;
    const inLabel = label.indexOf(w);
    total += inLabel === 0 ? 100 : inLabel > 0 ? (/[\s_-]/.test(label[inLabel - 1]) ? 80 : 50) : 20 - Math.min(at, 19) / 2;
  }
  return total - label.length / 100;
}
export function rank(items, query, limit = 50) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return items.slice(0, limit);
  return items.map((it) => [score(it, words), it]).filter(([s]) => s >= 0).sort((a, b) => b[0] - a[0]).slice(0, limit).map(([, it]) => it);
}
export function highlight(text, query) {
  const w = query.toLowerCase().split(/\s+/).filter(Boolean)[0];
  const i = w ? text.toLowerCase().indexOf(w) : -1;
  return i < 0 ? [text] : [text.slice(0, i), { mark: text.slice(i, i + w.length) }, text.slice(i + w.length)];
}
