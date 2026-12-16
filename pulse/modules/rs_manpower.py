"""HIERARCHY TRACKER - MANPOWER PLAN in the Retail Operations report design (15-Dec-2026, user: "why not re-design this report" -
Retail Support reports in the Retail Ops design and hierarchy): the page /hr-manpower-plan, the same page as HR Dashboard One Liner
(sopchk.Pack + /sop-checklist/app.js: Dashboard / Table views, sheet tabs, Excel-coloured grouped headers, Excel-style column filters,
SUB TOTAL, export), with one tab per level of the Retail Ops hierarchy: TERRITORY WISE, ZONE WISE, CLUSTER WISE, STORE WISE, and
STORE STATUS SUMMARY (one row per OPENING STATUS / OLD-NEW, 16-Dec-2026 V64150: "add a new tab containing store status summary").

DATA: the MIS explorer's own source, read live - V2RETAIL.PULSE.V_HR_HIER_MANPOWER_PLAN (one row per store, refreshed 10:45 and
16:45 IST) with territory / zone / cluster and their heads from the Retail Ops store hierarchy (rs_hier). Only stores that hierarchy
has: a store it does not have (rs_hier's NOT IN HIERARCHY) is left out of every tab and total (16-Dec-2026 V64150: "remove the NOT IN
HIERARCHY section, keep the stores which are having the correct hierarchy, show them only"). Columns and sums as the explorer (mis_hr_manpower_explorer.MEASURES): PSF = MIN SALE & TGT x 1,00,000
/ AREA of the group, ACT / NEW BGT % = TTL ACT / NEW BGT, ASP = the stores' average - recomputed, never summed, in TOTAL and SUB TOTAL.
No Snowflake object of its own. The old explorer /mis/hr-manpower-plan stays as it is.

ACCESS: HR, EXEC and PLATFORM only (app.py includes the router with hr_only), as the explorer."""
from . import mis_hr_manpower_explorer as mp
from .rs_live import LivePack, nat

TREE = "custom:retailsupport"
PAGE = "/hr-manpower-plan"
API = "/api/v1/hr-manpower-plan"
REPORT_CODE = "hr-manpower-plan-tree"   # Retail Support > ... > 01-HIERARCHY, Report · Detailed (deploy/add_hr_manpower_tree.sql)
TAG = "Hierarchy Tracker - Manpower Plan"
NOT_IN = "NOT IN HIERARCHY"
SRC = "(SELECT * FROM %s WHERE TERRITORY <> '%s') rsm" % (mp.RS_SRC, NOT_IN)   # stores in the Retail Ops hierarchy only

# header fills per block, in the Excel's colours (as HR Dashboard One Liner)
_DIM_BG = "#FFF2CC"
_BAND_BG = {"STORE": "#DDEBF7", "SALE (Rs L)": "#E2EFDA", "GRAND TOTAL": "#FFFF00", "FORMULA INPUTS": "#EDEDED"}
_ROLE_BG = ("#FCE4D6", "#D9E1F2")
_RED = [["lt", 0, "bad"]]   # EXCESS / DIFF below 0: short of budget


def _measure_cols():
    """(spec columns, SQL select list) of the measures, in the Excel's blocks and order."""
    cols, sel, role = [], [], 0
    last = None
    for m in mp.MEASURES:
        band, cid = m["band"], m["id"].upper()
        if band != last:
            if band not in _BAND_BG:
                role += 1
            last = band
        bg = _BAND_BG.get(band) or _ROLE_BG[role % 2]
        c = {"col": cid, "groups": [band], "name": m["label"], "fmt": "num", "bg": bg, "gbg": [bg]}
        if m["id"] == "m_area_sqft":
            c["dp"] = 0
        if m["fmt"] == "x":   # the Excel's formula figures (sale in lakhs, budgets): fixed decimals, as the explorer
            c["dp"] = 2 if band == "SALE (Rs L)" else 1
        if m["id"] == "m_psf":   # SUM(MIN SALE & TGT) x 1,00,000 / SUM(AREA): recomputed from two hidden sums
            c["ratio"] = ["PSF_NUM", "M_AREA_SQFT"]
            c["dp"] = 2
            sql = m["sql"]
        elif m["id"] == "m_fill_pct":   # a fraction, shown as % by the page
            c.update(fmt="pct", ratio=["M_TTL_ACT", "M_NEW_BGT"])
            sql = "SUM(TTL_ACT) / NULLIF(SUM(NEW_BGT), 0)"
        elif m["id"] == "m_asp":   # the stores' average ASP
            c.update(ratio=["ASP_SUM", "ASP_N"], dp=0)
            sql = m["sql"]
        else:
            sql = m["sql"]
        if m["label"] in ("EXCESS", "DIFF", "SH/EX", "SEAT BGT - NEW BGT"):
            c["rules"] = _RED
        cols.append(c)
        sel.append("%s AS %s" % (sql, cid))
    for cid, sql in (("PSF_NUM", "SUM(MIN_SALE_TGT_L) * 100000"), ("ASP_SUM", "SUM(ASP)"), ("ASP_N", "COUNT(ASP)")):
        cols.append({"col": cid, "groups": ["FORMULA INPUTS"], "name": cid, "fmt": "num", "omit": True})
        sel.append("%s AS %s" % (sql, cid))
    return cols, sel


MCOLS, MSEL = _measure_cols()


def _dim(col, name):
    return {"col": col, "groups": [], "name": name, "fmt": "text", "bg": _DIM_BG}


# sheet key -> (tab, group-by columns, flat columns [(SQL, alias, heading)])
_T = ("TERRITORY", "TERRITORY", "TERRITORY")
_TH = ("MAX(TERRITORY_HEAD)", "T_NM", "T_NM")
_Z = ("ZONE", "ZONE", "ZONE")
_ZH = ("MAX(ZM_NM)", "ZM_NM", "ZM_NM")
_C = ("CLUSTER", "CLUSTER", "CLUSTER")
_CH = ("MAX(CM_NM)", "CM_NM", "CM_NM")
LEVEL_SHEETS = [
    ("TERRITORY", "TERRITORY WISE", ["TERRITORY"], [_T, _TH]),
    ("ZONE", "ZONE WISE", ["TERRITORY", "ZONE"], [_T, _Z, _ZH]),
    ("CLUSTER", "CLUSTER WISE", ["TERRITORY", "ZONE", "CLUSTER"], [_T, _Z, _C, _CH]),
    ("STORE", "STORE WISE", ["ST_CD"], [("ST_CD", "ST_CD", "ST-CD"), ("MAX(ST_NM)", "ST_NM", "ST-NAME"), ("MAX(TERRITORY)", "TERRITORY", "TERRITORY"),
                                         ("MAX(TERRITORY_HEAD)", "T_NM", "T_NM"), ("MAX(ZONE)", "ZONE", "ZONE"), ("MAX(ZM_NM)", "ZM_NM", "ZM_NM"),
                                         ("MAX(CLUSTER)", "CLUSTER", "CLUSTER"), ("MAX(CM_NM)", "CM_NM", "CM_NM"),
                                         ("MAX(DISP_TYPE)", "DISP_TYPE", "ST DISP TYPE"), ("MAX(ST_STATUS)", "ST_STATUS", "OPENING STATUS"),
                                         ("TO_VARCHAR(MAX(MOU_DT), 'YYYY-MM-DD')", "MOU_DT", "ST-MOU DATE"),
                                         ("TO_VARCHAR(MAX(ST_OP_DT), 'YYYY-MM-DD')", "ST_OP_DT", "ST-OP DATE"),
                                         ("MAX(STATE)", "STATE", "STATE"), ("MAX(CITY)", "CITY", "CITY"), ("MAX(OLD_NEW)", "OLD_NEW", "OLD / NEW")]),
    ("STATUS", "STORE STATUS SUMMARY", ["ST_STATUS", "OLD_NEW"], [("ST_STATUS", "ST_STATUS", "OPENING STATUS"), ("OLD_NEW", "OLD_NEW", "OLD / NEW")]),
]


def _spec():
    sheets = []
    for key, tab, _grp, flat in LEVEL_SHEETS:
        dims = [_dim(a, h) for _s, a, h in flat]
        for d in dims:
            if d["col"] in ("MOU_DT", "ST_OP_DT"):
                d["fmt"] = "date"
        sheets.append({"key": key, "sheet": tab, "kind": "one", "title": "%s - %s" % (TAG, tab.title()), "depth": 2,
                       "store_col": "ST_CD" if key == "STORE" else None, "rows": 700, "export": True, "columns": dims + MCOLS})
    return {"source": "HRMS active staff + seat master + sale (PULSE.V_HR_HIER_MANPOWER_PLAN), Retail Ops store hierarchy; refreshed 10:45 and 16:45 IST. "
                      "BGT by the Excel sheet's formulas, EXCESS = ACT - BGT, sale in Rs lakhs",
            "loaded_at": "", "xlsx": True, "sheets": sheets}


def _sql(key):
    _k, _tab, grp, flat = next(x for x in LEVEL_SHEETS if x[0] == key)
    dims = [(s, a) for s, a, _h in flat]
    first = dims[0][1]
    tot = ["0 AS ROW_NO"] + ["%s AS %s" % ("'TOTAL'" if a == first else "NULL", a) for _s, a in dims] + MSEL
    order = ", ".join(nat(g) for g in grp)   # natural order: T1-Z6-C4 before T1-Z6-C12
    if key == "STORE":   # stores in hierarchy order (territory > zone > cluster)
        order = ", ".join(nat(e) for e in ("MAX(TERRITORY)", "MAX(ZONE)", "MAX(CLUSTER)")) + ", ST_CD"
    body = ["ROW_NUMBER() OVER (ORDER BY %s) AS ROW_NO" % order] + ["%s AS %s" % (s, a) for s, a in dims] + MSEL
    return ("WITH b AS (SELECT * FROM %s) SELECT %s FROM b UNION ALL SELECT %s FROM b GROUP BY %s ORDER BY ROW_NO"
            % (SRC, ", ".join(tot), ", ".join(body), ", ".join(grp)))


# the explorer's MIS reader (PULSE_MIS_ROLE: the hierarchy join reads GOLD.DIM_ORG_STORE_HIERARCHY); ~500 stores, one read per sheet
PACK = LivePack("hrmp", API, PAGE, _spec(), TAG, lambda sql, p=None: mp._read(sql, p),
                {k: (lambda k=k: _sql(k)) for k, _t, _g, _f in LEVEL_SHEETS},
                "SELECT TO_VARCHAR(MAX(LAST_REFRESHED)) FROM %s" % mp.T_DATA, tree=TREE)
router = PACK.router
hr_only = mp.hr_only


def seed(cur, rid=None):
    """The Retail Support report opens this page instead of the MIS tree (only while it still points at the old explorer)."""
    cur.execute("update rpt.report set url = %s where code = %s and url in ('/mis/hr-manpower-plan', 'https://v2pulse.v2retail.com/mis/hr-manpower-plan')",
                (PAGE, REPORT_CODE))
