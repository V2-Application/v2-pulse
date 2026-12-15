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
  return new Function("location", grab("bandNo") + "\n" + grab("prpoHref") + "\n" + grab("prpoJumpOf") + "\n" + grab("nodeVals") + "\n" + grab("delMonthNo") + "\n" + grab("applyPrpoJump") + "\n" + grab("monLabel") + "\n" + grab("prpoLinks") + "\nreturn { monLabel, bandNo, prpoHref, prpoJumpOf, nodeVals, delMonthNo, applyPrpoJump, prpoLinks };")(location);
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
// 15-Dec-2026 (user): TRF OUT right after PURCHASE, then AUTO PR - on the button strip and in the MAJ_CAT menu
assert(/\["pln-pur-init", "PURCHASE"\], \["pln-trf-out", "TRF OUT"\], \["pln-auto-pr", "AUTO PR"\]/.test(src), "TRF OUT is the button after PURCHASE, then AUTO PR");
assert.strictEqual((src.match(/\["pln-trf-out", "TRF OUT"\]/g) || []).length, 2, "TRF OUT on the button strip and in the MAJ_CAT menu");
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

// 12-Dec-2026 (user: "when i hover maj_cat so give two option trf in or purchase"): the MAJ_CAT menu - TRF IN and PURCHASE,
// both filtered to the maj-cat and on the row's month
// AUTO PR keeps month as a row level (MONTH = "JAN-2027"), so its link filters MONTH too
const now2 = new Date(), MN = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
const mon = (k) => { const d = new Date(now2.getFullYear(), now2.getMonth() + k, 1); return MN[d.getMonth()] + "-" + d.getFullYear(); };
assert.strictEqual(h.monLabel(0), mon(0)); assert.strictEqual(h.monLabel(3), mon(3)); assert.strictEqual(h.monLabel(null), null);
let L = h.prpoLinks({ mc: "A&B C/D", n: 3 });
assert.deepStrictEqual(L.map((x) => x.t), ["TRF IN", "PURCHASE", "TRF OUT", "AUTO PR"]);
// 12-Dec-2026 (user: "TRF IN AND AUTO PR ALSO OPEN ALL MONTH WHEN OPEN VIA MAJ_CAT"): all three filter only the maj-cat
assert.deepStrictEqual(JSON.parse(new URL(L[2].href, "http://x").searchParams.get("xj")), { MAJ_CAT: "A&B C/D" });
// TRF IN filters MAJ_CAT + MONTH; PURCHASE only the maj-cat - all its months (12-Dec-2026, user: "when i click maj_cat open in
// purchase so open that maj_cat all month")
L.slice(0, 2).forEach((x, i) => {
  const q = new URL(x.href, "http://x").searchParams;
  assert.strictEqual(q.get("rpt"), ["pln-trf-in-req", "pln-pur-init"][i]);
  assert.deepStrictEqual(JSON.parse(q.get("xj")), { MAJ_CAT: "A&B C/D" });
  assert.strictEqual(q.get("xm"), null);   // all months: no month offset
  assert.ok(/A&B C\/D/.test(x.label) && /all months/.test(x.label), x.label);
});
assert.strictEqual(new URL(L[2].href, "http://x").searchParams.get("rpt"), "pln-trf-out");   // 15-Dec-2026: TRF OUT
assert.strictEqual(new URL(L[3].href, "http://x").searchParams.get("rpt"), "pln-auto-pr");
assert.deepStrictEqual(JSON.parse(new URL(L[3].href, "http://x").searchParams.get("xj")), { MAJ_CAT: "A&B C/D" });
L = h.prpoLinks({ mc: "M_JEANS", n: null });
assert.deepStrictEqual(JSON.parse(new URL(L[2].href, "http://x").searchParams.get("xj")), { MAJ_CAT: "M_JEANS" });
assert.strictEqual(new URL(L[1].href, "http://x").searchParams.get("xm"), null);
assert.ok(!/CM/.test(L[0].label), L[0].label);
console.log("ok: bandNo + prpoHref + prpoJumpOf + nodeVals + delMonthNo + applyPrpoJump + prpoLinks + monLabel");
