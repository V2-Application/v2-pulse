// DRILL PATH TABS (29-Dec-2026): the pure helpers of stmj-explorer.js - ptSame, ptUndrill, ptRead, ptSave. Pulled out of the
// page file by name and run here. Run from the repo root: node tests/modules/drill-path-tabs/check_drill_path_tabs.js
const fs = require("fs"), assert = require("assert");
const src = fs.readFileSync("pulse/mis_ui/pages/stmj-explorer.js", "utf8");
function grab(name) {
  const i = src.indexOf("function " + name + "(");
  assert(i >= 0, name + " not found in stmj-explorer.js");
  let d = 0;
  for (let k = src.indexOf("{", i); k < src.length; k++) { if (src[k] === "{") d++; else if (src[k] === "}" && --d === 0) return src.slice(i, k + 1); }
  throw new Error("unbalanced " + name);
}
const N = ["ptSame", "ptUndrill", "ptLevel", "ptRead", "ptSave"];
const h = new Function(N.map(grab).join("\n") + "\nreturn {" + N.join(",") + "};")();

// the same slicers in another order are the same; an empty one does not count
assert.strictEqual(h.ptSame({ SEG: ["APP"], DIV: ["MENS"] }), h.ptSame({ DIV: ["MENS"], SEG: ["APP"], ST: [] }));
assert.notStrictEqual(h.ptSame({ SEG: ["APP"] }), h.ptSame({ SEG: ["GM"] }));

// not drilled: the slicers as they are (a copy)
const f0 = { SEG: ["APP"] };
assert.deepStrictEqual(h.ptUndrill(f0, [], ["SEG"]), f0);
assert.notStrictEqual(h.ptUndrill(f0, [], ["SEG"]), f0);
// drilled SEG APP > DIV MENS: the drill's picks go, the slicer set before (REG) and the one set while drilled (ST_TYP) stay
const trail = [{ filters: { REG: ["N"] }, dgk: ["SEG"] }, { filters: { REG: ["N"], SEG: ["APP"] }, dgk: ["SEG", "DIV"] }];
assert.deepStrictEqual(h.ptUndrill({ REG: ["N"], SEG: ["APP"], DIV: ["MENS"], ST_TYP: ["OLD"] }, trail, ["SEG", "DIV", "MAJ_CAT"]), { REG: ["N"], ST_TYP: ["OLD"] });
// a path level sliced to several values before the drill gets them back
assert.deepStrictEqual(h.ptUndrill({ SEG: ["APP"] }, [{ filters: { SEG: ["APP", "GM"] }, dgk: ["SEG"] }], ["SEG"]), { SEG: ["APP", "GM"] });
// drilled through the Group by pickers (no path rows)
assert.deepStrictEqual(h.ptUndrill({ ZONE: ["EAST"] }, [{ filters: {}, gbs: "ZONE,REG", dgk: null }], ["MAJ_CAT"]), {});

// reading saved tabs: unknown levels go, a tab left empty goes, the one in view is followed; one tab = none
const has = k => ["SEG", "DIV", "ST"].includes(k);
let r = h.ptRead([{ n: "gone", lv: ["X"] }, { n: "A", lv: ["SEG", "X", "ST"] }, { n: "", lv: ["ST"], po: 1 }], 2, has);
assert.deepStrictEqual(r.tabs.map(t => [t.n, t.lv, t.po]), [["A", ["SEG", "ST"], 0], ["Tab 2", ["ST"], 1]]);
assert.strictEqual(r.at, 1);
for (const bad of [undefined, null, "x", [], [null], [{ n: "A", lv: ["SEG"] }]]) assert.deepStrictEqual(h.ptRead(bad, 0, has), { tabs: [], at: 0 });
// a saved preset never carries another tab's drill-down
assert.deepStrictEqual(h.ptSave([{ n: "A", lv: ["SEG"], r: null, po: 1, hd: ["_d_ZONE"], at: { filters: { SEG: ["APP"] } } }]), [{ n: "A", lv: ["SEG"], r: null, po: 1, hd: ["_d_ZONE"] }]);
assert(/"ptabs", "ptab"\]/.test(src), "the tabs must be saved with a preset (PRESET_KEYS)");
// a click on a level. Drilled S1 > JUN, rows at SEG; ST_TYP was picked meanwhile
const path = ["S", "M", "SEG", "DIV"], F = { S: ["S1"], M: ["JUN"], ST_TYP: ["OLD"] };
const D = [{ filters: {}, dgk: ["S"] }, { filters: { S: ["S1"] }, dgk: ["S", "M"] }];
assert.deepStrictEqual(h.ptLevel(F, D, path, 1, 2), { dgk: ["S", "M"], filters: { S: ["S1"], ST_TYP: ["OLD"] }, dstack: D.slice(0, 1) });   // up: the months of S1
assert.deepStrictEqual(h.ptLevel(F, D, path, 0, 2), { dgk: ["S"], filters: { ST_TYP: ["OLD"] }, dstack: [] });                               // up to the top
assert.deepStrictEqual(h.ptLevel(F, D, path, 3, 2), { dgk: path, filters: F, dstack: D });                                                    // down: inside what was drilled
assert.deepStrictEqual(h.ptLevel({}, [], path, 2, 0), { dgk: ["S", "M", "SEG"], filters: {}, dstack: [] });                                   // nothing drilled yet
assert.deepStrictEqual(h.ptLevel({ S: ["S1"], M: ["JUN"] }, [{ filters: {}, dgk: ["S", "M"] }], path, 0, 2), { dgk: ["S"], filters: {}, dstack: [] });   // one step fixed both
console.log("drill path tabs: ok");
