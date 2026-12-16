import test from "node:test";
import assert from "node:assert/strict";
import { matchOptions, optionText } from "../../src/pdfreport/designer/static/js/ui/combobox.js";

const opts = [{ value: "2025-01-01", label: "01/01/2025 - 12/31/2025 (report date)" }, { value: "2024-01-01", label: "01/01/2024 - 12/31/2024" }, { value: "x", label: "x" }];

test("typing narrows by label or value, every word must match, any case", () => {
  assert.equal(matchOptions(opts, "").length, 3);
  assert.deepEqual(matchOptions(opts, "2024").map((o) => o.value), ["2024-01-01"]);
  assert.deepEqual(matchOptions(opts, "REPORT date").map((o) => o.value), ["2025-01-01"]);
  assert.deepEqual(matchOptions(opts, "2025 nothing"), []);
});
test("a choice shows its label and value, once when they are the same", () => {
  assert.equal(optionText(opts[1]), "01/01/2024 - 12/31/2024 (2024-01-01)");
  assert.equal(optionText(opts[2]), "x");
});
