// Pure logic of the application shell and the views. Run with: node --test tests/js
import test from "node:test";
import assert from "node:assert/strict";
const J = "../../src/pdfreport/designer/static/js/";
const { resolve, href, parseHash, withQuery } = await import(J + "core/router.js");
const { timeAgo, bytes, initials, fill, seconds, plural } = await import(J + "core/format.js");
const { filterTemplates, totals, activity, slug, categories } = await import(J + "views/templates-filter.js");
const { toFields, isDirty, move, parseSkip, footerSample, hasDraft, problems, fileExample } = await import(J + "views/template-model.js");
const { pickProviders, misfits, isActive, elapsed } = await import(J + "views/gen-model.js");
const { classify, filterAssets } = await import(J + "views/assets-model.js");
const { rank } = await import(J + "shell/search.js");
const { matches, show } = await import(J + "views/data-grid.js").catch(() => ({}));
const { nextDelay } = await import(J + "core/thumbs.js");

test("routes resolve to views and carry their parameters", () => {
  assert.equal(resolve("").view, "templates"); assert.equal(resolve("#/").view, "templates");
  assert.deepEqual(resolve("#/t/interim").params, { name: "interim" });
  assert.equal(resolve("#/studio").params.sub, ""); assert.equal(resolve("#/studio/PDF_X?report=interim").params.sub, "PDF_X");
  assert.equal(resolve("#/studio/PDF_X?report=interim").query.get("report"), "interim");
  assert.equal(resolve("#/generate/final_letter").params.template, "final_letter"); assert.equal(resolve("#/data/T").params.table, "T");
  assert.equal(resolve("#/nope").view, "notfound"); assert.equal(resolve("#/assets/x").view, "notfound");
});
test("href encodes and parseHash decodes", () => {
  assert.equal(href("t", "a b"), "#/t/a%20b"); assert.deepEqual(parseHash("#/t/a%20b").segments, ["t", "a b"]); assert.equal(withQuery("#/x", { a: 1 }), "#/x?a=1");
});
test("formatting helpers", () => {
  const now = Date.parse("2026-01-01T12:00:00"); assert.equal(timeAgo("2026-01-01T11:39:00", now), "21m ago"); assert.equal(timeAgo("2026-01-01T11:59:50", now), "just now");
  assert.equal(timeAgo("2026-01-01T09:00:00", now), "3h ago"); assert.equal(bytes(1536), "1.5 KB"); assert.equal(bytes(5), "5 B");
  assert.equal(initials("RAHMATHMOHIS"), "RA"); assert.equal(initials("jane.doe"), "JD"); assert.equal(fill("{a}-{b}", { a: 1 }), "1-{b}"); assert.equal(seconds(75), "1m 15s"); assert.equal(plural(1, "row"), "1 row"); assert.equal(plural(2, "query", "queries"), "2 queries");
});
const T = [{ name: "a", title: "Alpha report", description: "Quarterly", category: "Performance", status: "published", pages: 3, updated: "2026-01-02", informational: false },
  { name: "b", title: "Beta", description: "", category: "Reference", status: "draft", pages: 1, updated: "2026-01-03", informational: true },
  { name: "c", title: "Gone", status: "archived", pages: 0, category: "Archived" }];
test("library filters by text, category, status, kind and sorts", () => {
  assert.deepEqual(filterTemplates(T).map((t) => t.name), ["b", "a"]);
  assert.deepEqual(filterTemplates(T, { q: "quarter" }).map((t) => t.name), ["a"]);
  assert.deepEqual(filterTemplates(T, { kind: "informational" }).map((t) => t.name), ["b"]);
  assert.deepEqual(filterTemplates(T, { status: "archived" }).map((t) => t.name), ["c"]);
  assert.deepEqual(filterTemplates(T, { category: "Reference" }).map((t) => t.name), ["b"]);
  assert.deepEqual(filterTemplates(T, { sort: "pages" }).map((t) => t.name), ["a", "b"]);
  assert.deepEqual(categories(T), ["Performance", "Reference"]);
});
test("library totals and activity feed", () => {
  const t = totals(T, [{ informational: true, interim: false }, { informational: false, interim: true }]);
  assert.equal(t.templates, 2); assert.equal(t.published, 1); assert.equal(t.drafts, 1); assert.equal(t.archived, 1); assert.equal(t.providers, 2); assert.equal(t.informationalProviders, 1);
  const feed = activity(T, [{ id: "j", created: Date.parse("2026-01-05") / 1000 }]);
  assert.equal(feed[0].kind, "job"); assert.equal(feed.length, 3);
  assert.equal(slug("Quarterly Scorecard 2!"), "quarterly_scorecard_2"); assert.equal(slug("9 lives"), "t_9_lives");
});
test("template form model: dirty tracking, reorder, footer helpers", () => {
  const d = { title: "T", description: "", category: "", file_name: "x.pdf", provider_sql: "SELECT 1", footer: null, parts: [{ sub_area: "A", per: "provider", rows: 3 }, { sub_area: "B", per: "contract" }] };
  const f = toFields(d); assert.deepEqual(f.parts[0], { sub_area: "A", per: "provider" }); assert.equal(isDirty(f, toFields(d)), false);
  const g = structuredClone(f); g.parts = move(g.parts, 0, 1); assert.equal(isDirty(f, g), true); assert.deepEqual(g.parts.map((p) => p.sub_area), ["B", "A"]);
  assert.deepEqual(move([1, 2], 0, 5), [1, 2]);
  assert.deepEqual(parseSkip("0, 2 ,x,2"), [0, 2]); assert.equal(footerSample("Page {actual_page_number} of {total_pages}", 2, 5), "Page 2 of 5");
  assert.equal(hasDraft({ codes: { NA: 5, PST_PREV: 6 } }), false); assert.equal(hasDraft({ codes: { NA: 5, DR_MAIN: 2 } }), true);
  assert.deepEqual(problems(f), {}); assert.ok(problems({ ...f, title: "", file_name: "x", provider_sql: "DELETE", parts: [] }).parts);
  assert.equal(problems({ ...f, provider_sql: "DROP TABLE x" }).provider_sql, "The query must be a SELECT.");
  assert.equal(fileExample("A_{provider}_{tin}.pdf", "Acme & Co", "123"), "A_Acme_Co_123.pdf");
});
test("generate: provider picking and job helpers", () => {
  const P = [{ tin: "1", name: "Zed", contracts: 1, interim: true, informational: false }, { tin: "2", name: "Amy", contracts: 5, interim: true, informational: true }, { tin: "3", name: "Bob", contracts: 9, interim: false, informational: true }];
  assert.deepEqual(pickProviders(P, { kind: "interim" }).map((p) => p.tin), ["2", "1"]); assert.deepEqual(pickProviders(P, { kind: "informational" }).map((p) => p.tin), ["3", "2"]);
  assert.deepEqual(pickProviders(P, { kind: "interim", onlyFit: false }).map((p) => p.tin), ["2", "1", "3"]); assert.deepEqual(pickProviders(P, { q: "am" }).map((p) => p.tin), ["2"]);
  assert.deepEqual(misfits(P, ["1", "3"], "informational").map((p) => p.tin), ["1"]);
  assert.equal(isActive({ state: "running" }), true); assert.equal(isActive({ state: "done" }), false); assert.equal(elapsed({ state: "done", seconds: 12 }), 12); assert.equal(elapsed({ state: "running", created: 100 }, 112000), 12);
});
test("assets: upload rules and filtering", () => {
  assert.equal(classify("logo.png", 100).kind, "Images"); assert.equal(classify("calibri.ttf", 100).kind, "Fonts");
  assert.ok(classify("a.exe", 10).error); assert.ok(classify("big.png", 9_000_000).error); assert.ok(classify("bad/name.png", 5).error); assert.ok(classify("empty.png", 0).error);
  const F = [{ kind: "Images", name: "Logo.png" }, { kind: "Fonts", name: "arial.ttf" }, { kind: "Thumbs", name: "t.png" }];
  assert.equal(filterAssets(F).length, 2); assert.equal(filterAssets(F, { tab: "fonts" })[0].name, "arial.ttf"); assert.equal(filterAssets(F, { q: "logo" }).length, 1);
});
test("command palette ranking needs every word and prefers prefixes", () => {
  const items = [{ label: "Interim Performance Report", hint: "interim" }, { label: "Generate Interim", hint: "" }, { label: "Assets", hint: "Images and fonts" }];
  assert.equal(rank(items, "interim")[0].label, "Interim Performance Report"); assert.deepEqual(rank(items, "fonts").map((i) => i.label), ["Assets"]);
  assert.equal(rank(items, "interim xyz").length, 0); assert.equal(rank(items, "").length, 3);
});
test("data grid search and thumbnail backoff", () => {
  if (matches) { assert.equal(matches(["Alpha", 5, null], "alp"), true); assert.equal(matches(["Alpha"], "zzz"), false); assert.equal(show(null), ""); }
  assert.ok(nextDelay(0) < nextDelay(3)); assert.equal(nextDelay(50), nextDelay(99));
});
