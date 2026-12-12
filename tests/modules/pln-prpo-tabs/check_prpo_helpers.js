// PR-PO | TRF IN | PURCHASE (12-Dec-2026): the pure helpers of the Planning block in stmj-explorer.js - bandNo (BAND -> month
// offset) and prpoHref (button / click-through address). Pulled out of the page file by name and run here.
// Run: node tests/modules/pln-prpo-tabs/check_prpo_helpers.js
const fs = require("fs"), assert = require("assert");
const src = fs.readFileSync("pulse/mis_ui/pages/stmj-explorer.js", "utf8");
function grab(name) {
  const i = src.indexOf("function " + name + "(");
  assert(i >= 0, name + " not found in stmj-explorer.js");
  let d = 0, j = src.indexOf("{", i);
  for (let k = j; k < src.length; k++) { if (src[k] === "{") d++; else if (src[k] === "}" && --d === 0) return src.slice(i, k + 1); }
  throw new Error("unbalanced " + name);
}
function load(search) {
  const location = { origin: "http://localhost:8881", search: search || "" };
  return new Function("location", grab("bandNo") + "\n" + grab("prpoHref") + "\n" + grab("prpoJumpOf") + "\n" + grab("nodeVals") + "\n" + grab("delMonthNo") + "\n" + grab("applyPrpoJump") + "\nreturn { bandNo, prpoHref, prpoJumpOf, nodeVals, delMonthNo, applyPrpoJump };")(location);
}

let h = load("?rpt=pln-var-po-pr-po-mj");
assert.strictEqual(h.bandNo("CM"), 0);
assert.strictEqual(h.bandNo("CM+3"), 3);
assert.strictEqual(h.bandNo("CM+11"), 11);
assert.strictEqual(h.bandNo(""), null);
assert.strictEqual(h.bandNo(null), null);
assert.strictEqual(h.bandNo("CM-1"), null);

let u = new URL(h.prpoHref("pln-trf-req-out"), "http://x");
assert.strictEqual(u.pathname, "/mis/pln-explorer");
assert.strictEqual(u.searchParams.get("rpt"), "pln-trf-req-out");
assert.strictEqual(u.searchParams.get("from"), "prpo");
assert.strictEqual(u.searchParams.get("xj"), null);
assert.strictEqual(u.searchParams.get("embed"), null);

// a maj-cat with &, space and / survives the address round trip; xm carries the month offset
// the TRF IN button / click opens the TRF IN REQ report (only the TRF IN REQ column)
assert(/\["pln-trf-in-req", "TRF IN"\]/.test(src), "the TRF IN button must open pln-trf-in-req");
assert(/prpoHref\("pln-trf-in-req", \{ xj:/.test(src), "the MAJ_CAT click must open pln-trf-in-req");
u = new URL(h.prpoHref("pln-trf-in", { xj: { MAJ_CAT: "A&B C/D" }, xm: 2 }), "http://x");
assert.deepStrictEqual(JSON.parse(u.searchParams.get("xj")), { MAJ_CAT: "A&B C/D" });
assert.strictEqual(u.searchParams.get("xm"), "2");
// no month -> no xm (TRF IN then opens on CM)
u = new URL(h.prpoHref("pln-trf-in", { xj: { MAJ_CAT: "M_JEANS" }, xm: null }), "http://x");
assert.strictEqual(u.searchParams.get("xm"), null);

// inside the V2Pulse frame, embed=1 is kept
h = load("?rpt=pln-var-po-pr-po-mj&embed=1");
assert.strictEqual(new URL(h.prpoHref("pln-trf-in"), "http://x").searchParams.get("embed"), "1");

// MAJ_CAT click (Detail): only on the PR-PO report, only the MAJ_CAT column, month from the row's BAND
const PR = "pln-var-po-pr-po-mj";
assert.deepStrictEqual(h.prpoJumpOf(PR, "MAJ_CAT", { MAJ_CAT: "M_JEANS", BAND: "CM+3" }), { mc: "M_JEANS", n: 3 });
assert.deepStrictEqual(h.prpoJumpOf(PR, "MAJ_CAT", { MAJ_CAT: "M_JEANS" }), { mc: "M_JEANS", n: null });
assert.strictEqual(h.prpoJumpOf(PR, "MAJ_CAT", { MAJ_CAT: "" }), null);
assert.strictEqual(h.prpoJumpOf(PR, "SEG", { SEG: "APP", MAJ_CAT: "M_JEANS" }), null);
assert.strictEqual(h.prpoJumpOf("pln-trf-in", "MAJ_CAT", { MAJ_CAT: "M_JEANS" }), null);

// Tree node: its own level + its ancestors
assert.deepStrictEqual(h.nodeVals({ level: "BAND", value: "CM+2", path: [{ level: "SEG", value: "APP" }, { level: "MAJ_CAT", value: "M_JEANS" }] }),
  { SEG: "APP", MAJ_CAT: "M_JEANS", BAND: "CM+2" });
assert.deepStrictEqual(h.nodeVals({ level: "MAJ_CAT", value: "M_JEANS" }), { MAJ_CAT: "M_JEANS" });

// review I2: a DEL MONTH row (no BAND) carries its own month - offset from this month
const now = new Date(), ym = (k) => { const d = new Date(now.getFullYear(), now.getMonth() + k, 1); return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2); };
assert.strictEqual(h.delMonthNo(ym(0)), 0);
assert.strictEqual(h.delMonthNo(ym(4)), 4);
assert.strictEqual(h.delMonthNo(ym(-1)), null);
assert.strictEqual(h.delMonthNo("bad"), null);
assert.deepStrictEqual(h.prpoJumpOf(PR, "MAJ_CAT", { MAJ_CAT: "M_JEANS", DEL_MONTH: ym(2) }), { mc: "M_JEANS", n: 2 });
assert.deepStrictEqual(h.prpoJumpOf(PR, "MAJ_CAT", { MAJ_CAT: "M_JEANS", DEL_MONTH: ym(2), BAND: "CM+5" }), { mc: "M_JEANS", n: 5 });

// review I1: the jump is applied onto whatever state the sign-in / default-preset steps left
const sv = h.applyPrpoJump({ filters: { ST: ["HD22"] }, mA: "r:7", mB: "r:8", view: "tree", page: 4, cols: ["X"] }, { MAJ_CAT: "M_JEANS" }, "3");
assert.deepStrictEqual(sv.filters, { MAJ_CAT: ["M_JEANS"] });
assert.strictEqual(sv.mA, "r:3"); assert.strictEqual(sv.mB, "r:4");
assert.strictEqual(sv.view, "detail"); assert.strictEqual(sv.page, 1); assert.strictEqual(sv.fopen, true);
assert.deepStrictEqual(sv.cols, ["X"]);
assert.strictEqual(h.applyPrpoJump({ mA: "r:7" }, { MAJ_CAT: "M_JEANS" }, null).mA, "r:0");   // no month -> CM
assert.strictEqual(h.applyPrpoJump({}, { MAJ_CAT: "M_JEANS" }, "99").mA, "r:0");             // out of range -> CM
console.log("ok: bandNo + prpoHref + prpoJumpOf + nodeVals + delMonthNo + applyPrpoJump");
