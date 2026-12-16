// Pure: the table designer's settings <-> the stored columns HDR_LST, CLM_WDTH and TBL_STYL. Unit tested.
const ALIGNS = ["LEFT", "CENTER", "RIGHT"];
const hex = (v) => (/^#[0-9a-f]{6}$/i.test(v || "") ? v.toLowerCase() : "");

export const boldOf = (font) => ({ calibri: "calibrib", Helvetica: "Helvetica-Bold", "Times-Roman": "Times-Bold", Courier: "Courier-Bold" })[font] || "Helvetica-Bold";

/** settings: { columns: [{label, width, align, bold}], header: {on, fill, text, bold}, zebra: "" | colour, lines: "none"|"rows"|"grid", lineColor, other: [rule text] } */
export function defaults(columns, labels = []) {
  return { columns: columns.map((name, i) => ({ label: labels[i] ?? name, width: "", align: "LEFT", bold: false })),
    header: { on: false, fill: "#e8eefc", text: "#111b2c", bold: true }, zebra: "", lines: "none", lineColor: "#d0d7e2", other: [] };
}

/** The stored width list: "380,*" or "". A blank or 0 width means "share what is left" (*). */
export const widthsOut = (cols) => (cols.every((c) => !c.width) ? "" : cols.map((c) => (Number(c.width) > 0 ? String(Number(c.width)) : "*")).join(","));
export const labelsOut = (cols, names) => cols.map((c, i) => (c.label || names[i] || "").trim() || names[i] || "");

/** Rules the designer writes; everything it does not manage stays in `other` and is kept as typed. */
export function rulesOut(s, font = "Helvetica") {
  const out = [], n = s.columns.length, last = n - 1;
  if (s.header.on) {
    if (hex(s.header.fill)) out.push(`BACKGROUND,0,0,-1,0,${hex(s.header.fill)}`);
    if (hex(s.header.text)) out.push(`TEXTCOLOR,0,0,-1,0,${hex(s.header.text)}`);
    if (s.header.bold) out.push(`FONTNAME,0,0,-1,0,${boldOf(font)}`);
  }
  if (hex(s.zebra)) out.push(`ROWBACKGROUNDS,0,${s.header.on ? 1 : 0},-1,-1,#ffffff,${hex(s.zebra)}`);
  if (s.lines === "grid") out.push(`GRID,0,0,-1,-1,0.5,${hex(s.lineColor) || "#d0d7e2"}`);
  if (s.lines === "rows") out.push(`LINEBELOW,0,0,-1,-1,0.5,${hex(s.lineColor) || "#d0d7e2"}`);
  s.columns.forEach((c, i) => {
    if (c.align !== "LEFT" && ALIGNS.includes(c.align)) out.push(`ALIGN,${i},0,${i},-1,${c.align}`);
    if (c.bold) out.push(`FONTNAME,${i},${s.header.on ? 1 : 0},${i},-1,${boldOf(font)}`);
  });
  void last;
  return [...out, ...s.other];
}

/** Read stored rules back into settings. A rule it does not recognise is kept, untouched, in `other`. */
export function rulesIn(rules, columns, labels = []) {
  const s = defaults(columns, labels), other = [];
  for (const raw of rules || []) {
    const p = String(raw).split(",").map((x) => x.trim());
    const [cmd, c0, r0, c1, r1] = p, v = p.slice(5);
    const whole = c0 === "0" && c1 === "-1";
    if (cmd === "BACKGROUND" && whole && r0 === "0" && r1 === "0" && hex(v[0])) { s.header.on = true; s.header.fill = hex(v[0]); }
    else if (cmd === "TEXTCOLOR" && whole && r0 === "0" && r1 === "0" && hex(v[0])) { s.header.on = true; s.header.text = hex(v[0]); }
    else if (cmd === "FONTNAME" && whole && r0 === "0" && r1 === "0" && /bold|b$/i.test(v[0] || "")) { s.header.on = true; s.header.bold = true; }
    else if (cmd === "ROWBACKGROUNDS" && whole && hex(v[1])) s.zebra = hex(v[1]);
    else if (cmd === "GRID" && whole && r0 === "0" && r1 === "-1") { s.lines = "grid"; s.lineColor = hex(v[1]) || s.lineColor; }
    else if (cmd === "LINEBELOW" && whole && r0 === "0" && r1 === "-1") { s.lines = "rows"; s.lineColor = hex(v[1]) || s.lineColor; }
    else if (cmd === "ALIGN" && c0 === c1 && r0 === "0" && r1 === "-1" && s.columns[Number(c0)] && ALIGNS.includes(v[0])) s.columns[Number(c0)].align = v[0];
    else if (cmd === "FONTNAME" && c0 === c1 && r1 === "-1" && s.columns[Number(c0)] && /bold|b$/i.test(v[0] || "")) s.columns[Number(c0)].bold = true;
    else other.push(raw);
  }
  s.other = other;
  return s;
}

/** Width list "190,70,*" -> per-column values ("190", "70", ""). */
export const widthsIn = (text, n) => { const w = String(text || "").split(",").map((x) => x.trim()); return Array.from({ length: n }, (_, i) => (/^\d+(\.\d+)?$/.test(w[i] || "") ? w[i] : "")); };
