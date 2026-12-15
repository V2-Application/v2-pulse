// review C1 (12-Dec-2026): the allocation block's xj hand-over must not run on the Planning page - it used to take the PR-PO
// click's ?xj= (writing a MAJ_CAT filter into an allocation report's saved state and dropping xj from the address) before the
// Planning block could read it. Runs the allocation IIFE out of stmj-explorer.js with stubs, on both pages.
// Run: node tests/modules/pln-prpo-tabs/check_alc_xj_guard.js
const fs = require("fs"), assert = require("assert");
const src = fs.readFileSync("pulse/mis_ui/pages/stmj-explorer.js", "utf8");
const start = src.indexOf("// xj (25-Nov-2026, click-through below)");
assert(start > 0, "allocation xj hand-over not found");
const iife = src.lastIndexOf("(function () {", start), end = src.indexOf("})();", start) + 5;
const code = src.slice(iife, end);
function run(pathname) {
  const qs = { xj: JSON.stringify({ MAJ_CAT: "M_JEANS" }), rpt: "pln-trf-in" }, store = {}, replaced = [];
  const M = { qs: (k) => (k in qs ? qs[k] : null), store: { get: (k, d) => (k in store ? store[k] : d), set: (k, v) => { store[k] = v; } } };
  const location = { pathname, href: "http://x" + pathname + "?rpt=pln-trf-in&xj=1" };
  const history = { state: null, replaceState: (a, b, u) => replaced.push(u) };
  new Function("M", "location", "history", "URL", "rk", code)(M, location, history, URL, () => "alc-gap-cm10-latest");
  return { store, replaced };
}
let r = run("/mis/pln-explorer");
assert.deepStrictEqual(r.store, {}, "allocation handler wrote state on the Planning page");
assert.strictEqual(r.replaced.length, 0, "allocation handler dropped xj on the Planning page");
r = run("/mis/alc-explorer");
assert.ok(r.store["alcx.state.alc-gap-cm10-latest"], "allocation handler must still work on its own page");
console.log("ok: allocation xj hand-over stays on /mis/alc-explorer");
