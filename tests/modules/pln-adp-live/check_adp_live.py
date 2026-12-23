"""AUTO DISPLAY LIVE PLAN (pln-adp-live, 17-Dec-2026): names, totals and the page entry. No database needed.
Run:  python tests/modules/pln-adp-live/check_adp_live.py"""
import json
import os
import re
import sys

sys.path.insert(0, os.getcwd())
from pulse.modules import mis_adp_live as a, mis_pln_explorers as px  # noqa: E402

CODE = "pln-adp-live"
js = open("pulse/mis_ui/pages/stmj-explorer.js", encoding="utf-8").read()
rpt = json.loads(re.search(r'^\s*var RPT = (\{"pln-.*\});\s*$', js, re.M).group(1))
assert rpt[CODE] == json.loads(json.dumps(px.page_spec()[CODE])), "stmj-explorer.js RPT differs from page_spec()"

# two DFS columns that read the same get a name each
cols = ["ST_CD", "BOOK_FOLD_DENSITY", "BOOK-FOLD DENSITY", "ST-FLR BAL", "ST FLR BAL", "ST_AREA", "BGT STK-Q", "ACP", "REF-1 GM V%",
        "REF-1 GM V (avg)", "REF-1 Sale V (avg)", "REF-1 Sale Cont%", "MAX_FIX"]
types = {c: "FLOAT" for c in cols} | {"ST_CD": "TEXT", "BOOK-FOLD DENSITY": "TEXT"}
n = a.names(cols, types)
assert len(set(n.values())) == len(n) and "BOOK-FOLD DENSITY" not in n, n
assert all("%" not in v for v in n.values())
have = {c.upper(): n[c] for c in n}
sql = {c: a.measure(c, have)[0] for c in cols if c in n and c != "ST_CD"}
assert "FLR_K" in sql["ST FLR BAL"] and "STR_K" in sql["ST_AREA"]          # once per floor / store
assert "SUM(REF_1_GM_V_AVG) / NULLIF(SUM(REF_1_SALE_V_AVG), 0)" in sql["REF-1 GM V%"]
assert "PSUM(REF_1_SALE_V_AVG)" in sql["REF-1 Sale Cont%"] and "BGT_STK_Q" in sql["ACP"] and "9999" in sql["MAX_FIX"]
assert "add_auto_display_live_plan.sql" in open("pulse/seed.py", encoding="utf-8").read()
# a saved layout gets the columns DFS adds later (REF-3), not the ones an admin took off (still in the saved order)
m = {"heads": [{"name": "REF-1 X", "cols": ["G__REF_1_FIX", "G__REF_1_GP_PSF"]}, {"name": "REF-3 Y", "cols": ["G__REF_3_FIX", "G__REF_3_GP_PSF"]}],
     "outline": {"G__REF_1_GP_PSF": 1, "G__REF_3_GP_PSF": 1}}
was = {"order": ["G__REF_1_FIX", "G__REF_1_GP_PSF"], "groups": [{"name": "REF-1 X", "cols": ["G__REF_1_FIX", "G__REF_1_GP_PSF"]}], "widths": {"G__REF_1_FIX": 40}}
o = a.with_new({"cols": ["G__REF_1_FIX"], "layout": was}, was, m)
assert o["cols"] == ["G__REF_1_FIX", "G__REF_3_FIX", "G__REF_3_GP_PSF"], o["cols"]
assert o["layout"]["groups"][-1] == {"name": "REF-3 Y", "cols": ["G__REF_3_FIX", "G__REF_3_GP_PSF"]} and o["layout"]["outline"] == {"G__REF_3_GP_PSF": 1}
assert o["layout"]["widths"] == {"G__REF_1_FIX": 40} and a.with_new(o, o["layout"], m) is o
# 21-Dec-2026: DFS replaced GAP VS STORE BGT FIX (8, 4 of them dropped) by GAPS (2 new + the 4 QTY gaps), after FINAL AUTO DISP:
# a layout saved before follows DFS; an admin's own heading (DFS still has all its columns) is kept
G = lambda *x: ["G__" + i for i in x]  # noqa: E731
old = G("NM_VS_FIX", "NM_VS_FIX_PCT", "FA_VS_FIX", "FA_VS_FIX_PCT", "NM_Q", "NM_Q_PCT", "FA_Q", "FA_Q_PCT")
gaps = G("NM_VS_FA", "NM_VS_FA_PCT") + old[4:]
m = {"heads": [{"name": "PART_A ST-HIRY", "cols": ["_d_ST_NM"]}, {"name": "FINAL AUTO BGT", "cols": G("BGT")},
               {"name": "STORE BGT FIX", "cols": G("SBF")}, {"name": "FINAL AUTO DISP", "cols": G("FAD")}, {"name": "GAPS", "cols": gaps}], "outline": {}}
was = {"order": ["_d_ST_NM"] + G("BGT") + old + G("SBF", "FAD"),
       "groups": [{"name": "PART_A ST-HIRY", "cols": ["_d_ST_NM"]}, {"name": "FINAL AUTO BGT", "cols": G("BGT")},
                  {"name": "GAP VS STORE BGT FIX", "cols": old}, {"name": "STORE BGT FIX", "cols": G("SBF")}, {"name": "FINAL AUTO DISP", "cols": G("FAD")}]}
o = a.with_new({"cols": G("BGT") + old[:5] + old[6:] + G("SBF", "FAD"), "layout": was}, was, m)   # NM_Q_PCT taken off by an admin
assert [g["name"] for g in o["layout"]["groups"]] == ["PART_A ST-HIRY", "FINAL AUTO BGT", "STORE BGT FIX", "FINAL AUTO DISP", "GAPS"], o["layout"]["groups"]
assert o["layout"]["groups"][-1]["cols"] == gaps
assert o["cols"] == G("BGT") + old[:4] + G("SBF", "FAD", "NM_VS_FA", "NM_VS_FA_PCT", "NM_Q", "FA_Q", "FA_Q_PCT"), o["cols"]
assert o["layout"]["order"][-len(gaps):] == gaps
w2 = {"order": G("A", "B"), "groups": [{"name": "MY NAT", "cols": G("A", "B")}]}
assert a.with_new({"cols": G("A", "B"), "layout": w2}, w2, {"heads": [{"name": "NAT MODEL", "cols": G("A", "B")}], "outline": {}})["layout"]["groups"] == w2["groups"]
print("OK")
