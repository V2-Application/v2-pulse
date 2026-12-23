"""PR-PO | TRF IN | PURCHASE buttons (12-Dec-2026): the PURCHASE report pln-trf-req-out exists with its levels and default
columns, and the page's hand-pasted RPT literal (stmj-explorer.js, Planning block) matches page_spec() for the three reports.
--live: every column the report reads exists in V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT.
Run with the settings of env.bat loaded:  python tests/modules/pln-prpo-tabs/check_reports.py [--live]"""
import json
import os
import re
import sys

sys.path.insert(0, os.getcwd())
from pulse.modules import mis_pln_explorers as px  # noqa: E402

CODE = "pln-trf-req-out"
assert CODE in px.REPORTS and CODE in px.EXPLORERS, f"{CODE} is not a planning report"
r = px.REPORTS[CODE]
assert r[0] == "trf-req-out" and r[1] == "TRF IN REQ vs TRF OUT · RDC-MJ", r[:2]
assert r[4] == ["RDC", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "SSN"], r[4]
# 12-Dec-2026 (user: "in purchase also i want only cm trf out"): PURCHASE opens with only CM TRF-OUT-Q (rest in Columns)
assert r[5] == ["CM_TRF_OUT"], r[5]
assert px.VIEWS["trf-req-out"]["tile"][0] == "CM_TRF_OUT", px.VIEWS["trf-req-out"]["tile"]

# 12-Dec-2026 (user: "why show all column i need only trf in req column"): the TRF IN button's own report - the TRF IN plan with
# only TRF IN REQ by default (the menu's pln-trf-in keeps all its columns)
q = px.REPORTS["pln-trf-in-req"]
assert q[0] == "trf-req" and q[5] == ["TRF_IN_Q", "OP_STK", "CM_SALE", "ST_MBQ", "CL_STK"], q   # 15-Dec-2026: + OP STK, CM SALE, ST MBQ, BGT CL STK
assert q[4] == ["ST_NM", "MAJ_CAT", "MONTH"], q[4]   # 15-Dec-2026 (user): ST-NM only - no ST-CD / SEG / DIV / SUB DIV in TRF IN
lab = {m[0]: m[1] for m in px.VIEWS["trf-req"]["meas"]}
assert lab["TRF_IN_Q"] == "TRF IN REQ-Q", lab["TRF_IN_Q"]
assert {m[0]: m[1] for m in px.VIEWS["trf"]["meas"]}["TRF_IN_Q"] == "TRF-IN-Q", "the menu TRF IN keeps its heading"

js = open("pulse/mis_ui/pages/stmj-explorer.js", encoding="utf-8").read()
m = re.search(r'^\s*var RPT = (\{"pln-.*\});\s*$', js, re.M)
assert m, "Planning RPT literal not found in stmj-explorer.js"
rpt, spec = json.loads(m.group(1)), px.page_spec()
# 12-Dec-2026 (user: "bgt init pur show in purchase not cm trf out"): the PURCHASE button's report - the approved DFS purchase plan
# (V_PLN_PP: BGT_PUR_Q = DFS's BGT_PURCHASE_INITIAL x 1000) by RDC, opening with only BGT INIT PUR-Q
u = px.REPORTS["pln-pur-init"]
assert u[0] == "pp-init" and u[5] == ["PUR_Q", "DC_MBQ", "DC_OP", "GRT_CONS"], u   # 15-Dec-2026: + DC-MBQ, DC-OP-STK, GRT CONSIDERATION QTY
# 12-Dec-2026 (user: "in purchase no need to show rdc cd rdc nm" / "seg div also"): no RDC / SEG / DIV - rows total over RDCs
assert u[4] == ["MAJ_CAT", "MONTH"], u[4]   # + "sub division also no need" / "ssn also no need in purchase"
assert {m[0]: m[1] for m in px.VIEWS["pp-init"]["meas"]}["PUR_Q"] == "BGT INIT PUR-Q"
_pl = {m[0]: m[1] for m in px.VIEWS["pp-init"]["meas"]}
assert (_pl["DC_MBQ"], _pl["DC_OP"], _pl["GRT_CONS"]) == ("DC-MBQ", "DC-OP-STK", "GRT CONSIDERATION QTY"), _pl
assert "RDC" not in px._levels(px.VIEWS["pp-init"]), "PURCHASE shows no RDC"
assert {m[0]: m[1] for m in px.VIEWS["pp"]["meas"]}["PUR_Q"] == "PUR-Q", "the menu's purchase plan keeps its heading"
# 12-Dec-2026 (user: "VW_AUTO_PR_MAJ_LIVE show button after purchase ... when hover maj_cat show third option also auto pr"):
# AUTO PR - DFS's auto PR by maj-cat (thousands -> pieces), month as a row level like PR-PO
a = px.REPORTS["pln-auto-pr"]
# 16-Dec-2026 (user): DFS Auto Sale Live (Ajay) > Purchase, + TTL TRF OUT / DC CL MBQ / DC CL STOCK, no SEG / DIV / SUB DIV / RDC
assert a[0] == "auto-pr" and a[5] == ["AUTO_PR_Q", "TRF_OUT", "DC_CL_MBQ", "DC_CL_STK"], a
assert a[4] == ["MAJ_CAT", "MONTH"], a[4]   # 16-Dec-2026 (user): "season also remove"
v = px.VIEWS["auto-pr"]
assert v["view"] == "V2RETAIL.AKS_GOLD.AUTO_SALE_AJAY_PURCHASE" and v["month"] is False, v["view"]
assert "AUTO_SALE_AJAY_APPROVAL" in v["from"] and v["from"] in px.VIEWS["var-po-pr-po-mj"]["from"], "PR-PO AUTO-PR-Q reads the same approved plan"
assert "BGT_PUR_Q_INIT * 1000 AS PUR_INIT_Q" in v["from"] and "PUR_INIT_Q" in px._sql({m[0]: m for m in v["meas"]}["AUTO_PR_Q"], lambda c: c)
assert px._levels(v)["MONTH"][1] == "MONTH_YEAR"
# 12-Dec-2026 (user: "verticle month column ... month year"): TRF IN and PURCHASE have MONTH ('JAN-2027') as a row level, as AUTO PR
for vk, code, view in (("trf-req", "pln-trf-in-req", "V_PLN_TRF_IN_MY"), ("pp-init", "pln-pur-init", "V_PLN_PP_MY")):
    vv = px.VIEWS[vk]
    assert vv["view"] == "V2RETAIL.PULSE." + view and vv["month"] is False, (vk, vv["view"], vv["month"])
    assert px._levels(vv)["MONTH"][1] == "MONTH_YEAR", vk
    path = px.REPORTS[code][4]
    assert path[path.index("MAJ_CAT") + 1] == "MONTH", (code, path)
assert px.VIEWS["trf"]["month"] is True and px.VIEWS["pp"]["month"] is True, "the menu reports keep their M1 / M2 months"
# 12-Dec-2026 (user: "how to sort month year trf and purchase"): MONTH sorts by date, not A-Z - sort_as is keyed by the COLUMN
# (MONTH_YEAR, the engine's heading sort / value list) and level_order by the LEVEL (Tree / slicer order)
for vk in ("trf-req", "pp-init", "auto-pr"):
    vv = px.VIEWS[vk]
    assert "TO_DATE" in vv.get("sort_as", {}).get("MONTH_YEAR", ""), (vk, vv.get("sort_as"))
    assert "TO_DATE(K" in vv.get("level_order", {}).get("MONTH", ""), (vk, vv.get("level_order"))
# 15-Dec-2026 (user: "right side of purchase one more button trf out, same as purchase data but extra column trf out"; then
# "why you add trf in here"): TRF OUT - PURCHASE's plan and columns + TRF OUT-Q, and no TRF IN column
o = px.REPORTS["pln-trf-out"]
assert o[0] == "pp-trf" and o[4] == ["MAJ_CAT", "MONTH"], o
assert o[5] == ["PUR_Q", "TRF_OUT", "DC_OP", "DC_MBQ", "GRT_CONS"], o[5]
vt = px.VIEWS["pp-trf"]
_tl = {m[0]: m[1] for m in vt["meas"]}
assert (_tl["TRF_OUT"], _tl["PUR_Q"]) == ("TRF OUT-Q", "BGT INIT PUR-Q"), _tl
assert not any("TRF_IN" in m[0] for m in vt["meas"]) and "from" not in vt, "TRF OUT has no TRF IN column"
assert {m[0]: m[1] for m in px.VIEWS["pp-init"]["meas"]}.get("TRF_OUT") == "TRF-OUT-Q", "PURCHASE keeps its own headings"
assert re.search(r'\["pln-pur-init", "PURCHASE"\], \["pln-trf-out", "TRF OUT"\], \["pln-auto-pr", "AUTO PR"\]', js), "TRF OUT button after PURCHASE"
# 15-Dec-2026 (user: "in prpo tab in place of band need month column, month year, sorting according to month year")
w = px.VIEWS["var-po-pr-po-mj"]
assert px.REPORTS["pln-var-po-pr-po-mj"][4] == ["SEG", "DIV", "SUB_DIV", "MAJ_CAT", "MONTH"], px.REPORTS["pln-var-po-pr-po-mj"][4]
assert px._levels(w)["MONTH"][1] == "MONTH_YEAR" and "MONTH_YEAR" in w["add_cols"] and "AS MONTH_YEAR" in w["from"]
assert "TO_DATE" in w["sort_as"]["MONTH_YEAR"] and "TO_DATE(K" in w["level_order"]["MONTH"], (w["sort_as"], w["level_order"])
# 16-Dec-2026 (user): OPT-CNT from AKS_GOLD.VW_OPT_PR_MAJCAT, MIN GRC = MIN(INT-PR-Q, MAX(GRC-MTD-QTY, 0)), GRC ACH% = MIN GRC / INT-PR-Q
_wd = px.REPORTS["pln-var-po-pr-po-mj"][5]
assert _wd[_wd.index("GRC_MTD_VAL") + 1:][:2] == ["MIN_GRC_Q", "GRC_ACH"] and "OPT_CNT" in _wd, _wd
assert "VW_OPT_PR_MAJCAT" in w["from"] and "LEAST(COALESCE(t.INT_PR_Q, 0), GREATEST(COALESCE(t.GRC_MTD_QTY, 0), 0)) AS MIN_GRC_Q" in w["from"]
class _Ex:   # a list saved before the new columns gets them after GRC-MTD-VAL; one saved later is left alone
    def __init__(self, at): self.config = lambda refresh=False: {"cols": ["G__GRC_MTD_VAL", "G__OTB_Q"], "updated_at": at}
for _at, _want in (("2026-12-16T08:50:22", ["G__GRC_MTD_VAL", "G__MIN_GRC_Q", "G__GRC_ACH", "G__OTB_Q"]), ("2026-12-20T09:00:00", ["G__GRC_MTD_VAL", "G__OTB_Q"])):
    _e = _Ex(_at); px._with_new_cols(_e, *px.CFG_NEW["pln-var-po-pr-po-mj"]); assert _e.config()["cols"] == _want, _e.config()
# 16-Dec-2026 (user): MAJ_CAT OP PR / SEG OP PR after AUTO PR; PR-PO's AUTO-OPT-CNT is now OTB OPT CNT = the summary's OPT_TAGGED
for code, vk, sfx, path in (("pln-oppr-mj", "oppr-mj", "MAJCAT", ["MAJ_CAT", "MONTH"]), ("pln-oppr-seg", "oppr-seg", "SEG", ["MAJ_CAT", "RNG_SEG", "MONTH"])):
    assert px.REPORTS[code][0] == vk and px.REPORTS[code][4] == path and "OPT_TAGGED" in px.REPORTS[code][5], px.REPORTS[code]
    assert px.VIEWS[vk]["view"] == "V2RETAIL.AKS_GOLD.VW_OPT_PRPO_SUMMARY_" + sfx, px.VIEWS[vk]["view"]
assert re.search(r'\["pln-auto-pr", "AUTO PR"\],\s*\["pln-oppr-mj", "MAJ_CAT OP PR"\], \["pln-oppr-seg", "SEG OP PR"\],', js), "option buttons after AUTO PR"
# 17-Dec-2026 (user: "add all grid tab ... after SEG OP PR tab"): ALL GRID = PR-PO by maj-cat x grid x month (the ALL-GRID Excel)
assert re.search(r'\["pln-oppr-seg", "SEG OP PR"\],\s*\["pln-var-po-grid", "ALL GRID"\]\];', js), "ALL GRID button last, after SEG OP PR"
g = px.REPORTS["pln-var-po-grid"]
assert g[0] == "var-po-grid" and g[4] == ["SEG", "MAJ_CAT", "GRID_TYPE", "GRID", "MONTH"], g
assert g[5] == ["INT_PR_Q", "DEL_PEND_PO_QTY", "GRC_MTD_QTY", "OTB_Q", "POS_OTB_Q", "NEG_OTB_Q"], g[5]
gv = px.VIEWS["var-po-grid"]
assert gv["view"] == "V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_GRID" and gv["asof"] == "LOADED_AT", gv["view"]
assert {m[0]: m[1] for m in gv["meas"]}["OTB_Q"] == "PO TO BE RAISED" and "GREATEST(g.OTB_Q, 0) AS POS_OTB_Q" in gv["from"]
assert px._levels(gv)["MONTH"][1] == "MONTH_YEAR" and "TRY_TO_DATE(K" in gv["level_order"]["MONTH"]
assert px.VIEWS["opt-pr-seg"]["view"] == "V2RETAIL.PULSE.V_PLN_OPT_PR_SEG" and px.REPORTS["pln-opt-pr-seg"][1].startswith("OPT PR LIVE (SEG)"), "the menu's OPT PR LIVE (SEG) is its own report"
_top = []   # the literal's report codes as written (json.loads would silently keep only the last of two)
json.loads(m.group(1), object_pairs_hook=lambda p: (_top.append([k for k, _v in p]), dict(p))[1])
assert len(_top[-1]) == len(set(_top[-1])), "a report code is twice in RPT"
assert {m[0]: m[1] for m in w["meas"]}["AUTO_OPT_CNT"] == "OTB OPT CNT" and "AUTO_OPT_CNT" in _wd
assert "SUM(OPT_TAGGED) AS TG_N FROM V2RETAIL.AKS_GOLD.VW_OPT_PRPO_SUMMARY_MAJCAT" in w["from"]
assert spec["pln-var-po-pr-po-mj"].get("sv") and spec["pln-trf-in-req"].get("sv"), "new default levels need a new saved-screen key"
for code in ("pln-var-po-pr-po-mj", "pln-trf-in", "pln-trf-in-req", "pln-pur-init", "pln-trf-out", "pln-auto-pr", "pln-oppr-mj", "pln-oppr-seg", "pln-var-po-grid", "pln-opt-pr-seg", CODE):
    assert rpt.get(code) == spec[code], f"RPT[{code!r}] in stmj-explorer.js differs from page_spec()"
print("ok: report", CODE, "and the RPT entries of the 3 button reports")

if "--live" in sys.argv:
    # 12-Dec-2026 (user: "AUTO PR HAVE NO DATA"): the engine's view read must find the columns of a view outside PULSE (AKS_GOLD)
    for vk in ("auto-pr", "pp-init", "trf-req", "oppr-mj", "oppr-seg", "opt-pr-seg", "var-po-grid"):
        m = px._vmeta(vk, refresh=True)
        assert m["cols"] and m["n"] > 0, f"{vk}: no columns / rows read from {px.VIEWS[vk]['view']}"
        assert "MAJ_CAT" in m["cols"], (vk, m["cols"][:5])
    print("ok live: auto-pr / pp-init / trf-req views read (", px._vmeta("auto-pr")["n"], "AUTO PR rows )")
    v = px.VIEWS["trf-req-out"]
    cols = sorted({a for mm in v["meas"] for a in mm[4] if isinstance(a, str)} |
                  {lv[1] for lv in px._levels(v).values()} | {lv[2] for lv in px._levels(v).values() if lv[2]} | {"MONTH_ID"})
    n, _rows = px._read(f"SELECT {', '.join(cols)} FROM {v['view']} LIMIT 1")
    print("ok live:", len(cols), "columns readable from", v["view"])
