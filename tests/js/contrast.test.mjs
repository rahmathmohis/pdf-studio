// Text colours must reach WCAG AA (4.5:1) on the surfaces they are used on.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const css = readFileSync(new URL("../../src/pdfreport/designer/static/css/tokens.css", import.meta.url), "utf8");
const tok = (n) => css.match(new RegExp(`--${n}:\\s*(#[0-9a-fA-F]{6})`))[1];
const lum = (hex) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const ratio = (a, b) => { const [x, y] = [lum(tok(a)), lum(tok(b))].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

const PAIRS = [["ink", "surface-1"], ["ink-2", "surface-1"], ["ink-3", "surface-1"], ["ink-3", "surface-2"], ["ink-2", "surface-0"], ["ink-3", "surface-0"],
  ["ok", "ok-bg"], ["warn", "warn-bg"], ["bad", "bad-bg"], ["info", "info-bg"], ["accent-ink", "accent-bg"], ["accent-ink", "surface-1"], ["accent", "surface-1"], ["ink", "accent-bg"], ["ink-2", "surface-2"], ["nav-ink", "nav-bg"], ["nav-dim", "nav-bg"], ["warn", "surface-1"], ["bad", "surface-1"], ["ok", "surface-1"]];
for (const [fg, bg] of PAIRS) test(`${fg} on ${bg} is at least 4.5:1`, () => assert.ok(ratio(fg, bg) >= 4.5, ratio(fg, bg).toFixed(2)));
test("white on the accent button is at least 4.5:1", () => assert.ok(ratio("surface-1", "accent") >= 4.5));
