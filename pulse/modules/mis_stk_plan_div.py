"""CURRENT MRST DISPLAY GAP - ST DIV tab in the user's Excel format (09-Dec-2026, V65022 / Mohit Kumar, user: "update the
report only for ST DIV, replicate the Excel format (FORMAT FOR GAP.xlsx, sheet DIV) and analyse its formulas").

09-Dec-2026 (user: "I want the same format for the rest of the tabs - ST FL DIV gets an ST FL DIV column and the data
follows it, the rest the same, similarly for all tabs"): all five tabs now use this engine (/api/v1/mis/stk-plan-div), each
grouped at its own grain - ST DIV store x division, ST FL DIV store x floor x division, ST FL SUBDIV store x floor x
sub-division, ST-SSN store x season, ST_MAJCAT store x maj-cat. Same columns, headings and formulas on every tab (every
column is an aggregate, so it is right at any grain); PRODUCT HIREARCHY shows the tab's own fields (FL, SUB-DIV, SSN, MAJ CAT).
The store-level columns (ST-FLR INST GND, INST VS BGT FIX, ST-GP-PSF, CONT% / CONTB% shares of the store) stay per store on
every tab: the installed-fixture feed has one value per store, not per floor. mis_stk_plan_explorer.py (the ST-MJ columns)
is no longer used by the page.

DATA: nothing new is built or scheduled. Rows = V2RETAIL.PULSE.STMJ_EXP (the ST-MJ Explorer's table, one row per store x
maj-cat, = the MRST "06-ST-MJ" sheet the Excel's SUMIFS read), the Detail view grouped by store x division. Added at query
time (same FROM as the STK PLAN explorer, plus):
    SDH_LYSP_FIX / SDH_LYSP_MBQ  LYSP fixtures / MBQ of the report month from PULSE.V_RPT_DISPLAY_GAP (the Display GAP
                                 reports' source); split evenly over a store x maj-cat's rows (81 keys have 2 rows)
    SDH_MODEL_MBQ                model fixtures x the budget density (BGT MBQ / BGT fix) of the row - there is no model MBQ feed
    SDH_ST_*, SDH_ST_N           the store's totals and row count (window over all its maj-cats) - for CONT%, the store-level
                                 columns (ST-FLR INST GND, INST VS BGT FIX, ST-GP-PSF) and ST-ACH%
Every column is an aggregate over those rows, so ratios are recomputed on each row's (or group's) totals.

Excel columns -> source (current month cm = the table's as-of month, e.g. 202612; headings follow it):
    ST-FLR INST GND        Z_NOW__FLR_INSTALLED_FIX (one value per store - shown once, never added across divisions)
    ST MDL GND             D_<cm>__MODEL_FIX              BGT GND TTL BGT FIX-MTH  D_<cm>__CURR_FIX (DFS store BGT fix)
    FRESH / C_ART / BS_FIX blank - no source yet (user, 09-Dec: "go with your suggestions, we will update it later")
    ALC GND                L_<cm>__GANDOLA                AUTO-GND TD / L-7D / L-4WK  L_<cm>__AUTO_FIX_MTD / _L7D / _L30D
    LYSP-GND BGT           SDH_LYSP_FIX                   LYSP-GND AUTO, ACT GND (4 columns)  blank - no source yet
    BGT VS MODEL-FIX = BGT - MODEL; G/D% = BGT / MODEL - 1 (0 when MODEL is 0); same pair against AUTO L-7D
    INST GONDOLA VS BGT FIX = store installed fixtures - the store's total BGT fix (Excel: G - SUMIF(A:A, A, J:J))
    QTY GAP = BGT MBQ / MODEL | AUTO | LYSP MBQ - 1 (the Excel's E/D-1 divided two text cells); GAP = beyond +/-20%
    STK QTY: MODEL MBQ (see above), <MON> BGT MBQ = L_<cm>__DISPLAY, AUTO L(7D) = D_<cm>__AUTO_DISP_Q,
             TTL STK = K_0001..K_0006 + K_0017 stock Q, 0001 / 0006 / 0017 stock Q
    CONT% = the row's share of its store's total: BGT sale V, MTD sale V, BGT disp Q, 0001 stock Q, AUTO stock (disp) Q, LYSP MBQ
    CONTB% GAP = 0001 stock share / BGT sale share - 1 and / MTD sale share - 1 (the Excel's BA/AY-1 gave #DIV/0); GAP beyond +/-20%
    BGT SALE-V: MTH BGT = MTH TGT = L_<cm>__SALE_BGT_V, PD SALE TGT = MTH BGT / days of the month
    SALE-V ACT: S_TD / S_MTD / S_LAST_7DAYS (AVG and total) / S_LAST_4WEEK (AVG and total) / S_QTR / S_LYSP_SSN /
                S_LYSP_MONTH __SALE_V; SSN TILL-LM blank; PD SALE ACH% = TD / PD SALE TGT (Excel 1488 / 1734 = 0.858)
    1+6-STR: W_TD / W_L7D / W_L30D __STR, a group = sale-weighted (the Excel's formula pointed at absent columns)
    PD-AVG-GP-PSF: GP PSF = W_<w>__AVG_GM_V / W_<w>__AVG_AREA; BGT-GP AVG-PSF blank; ST-GP-PSF = the store's;
                ST-ACH% = row GP PSF / store GP PSF (Excel 9.367 / 9.163 = 1.022)
COLUMNS / HEADINGS: until a MIS admin saves this tab's own set (PULSE.STKPLN_DIV_CONFIG, made on the first save) the
page shows the Excel's columns, headings and heading blocks. Remove this file, its include in mis.py and the tab's api
switch in pages/stmj-explorer.js to undo.
"""
import calendar
import collections
import time

from . import mis_stk_plan_explorer as stk
from . import mis_stmj_explorer as stmj
from .mis_explorer_engine import Explorer

SCH = stmj.SCH
T_CFG = f"{SCH}.STKPLN_DIV_CONFIG"
DGAP_VIEW = f"{SCH}.V_RPT_DISPLAY_GAP"
SP_VIEW = f"{SCH}.V_PLN_LAYOUT"          # DFS SP Live (accepted space plan), store x floor x maj-cat per month
_MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def _cm(ready):
    """The report month (yyyymm) - the table's as-of month; today's month before the first build."""
    a = str((ready or {}).get("as_of") or "")
    if len(a) >= 7 and a[:4].isdigit() and a[5:7].isdigit():
        return a[:4] + a[5:7]
    return time.strftime("%Y%m")


def _source(ready, keys=None):
    """`keys`: the column ids the query shows (None = not known: everything). 22-Dec-2026 (Nikhil: "why is it taking so
    long when I filter - it used to be smooth"): the LYSP join (V_RPT_DISPLAY_GAP, ~3 GB scanned and ~3 s to compile)
    was ~5 of every query's 6 s, also for reports with no LYSP column. It is joined only when a LYSP column is shown;
    otherwise SDH_LYSP_* are empty (same names, so the rest of the SQL is unchanged)."""
    cm = _cm(ready)
    lysp = keys is None or any("LYSP" in str(k).upper() for k in keys)
    t_ = stmj.T_DATA
    st = "PARTITION BY u.ST_CD"
    sf = "PARTITION BY u.ST_CD, u.STK_FLR"
    # inner: the rows + season, floor, LYSP (split over a key's rows) and model MBQ; outer: the store's totals (Snowflake
    # cannot nest one window function inside another)
    inner = (
        "SELECT t.*, NULLIF(TRIM(sp.SP_FL), '') AS STK_FLR, sp.SP_INST AS SDH_FL_INST, NULLIF(TRIM(pm.SSN), '') AS STK_SSN,"
        + (" lg.FIX_LYSP / COUNT(*) OVER (PARTITION BY t.ST_CD, t.MAJ_CAT) AS SDH_LYSP_FIX,"
           " lg.MBQ_LYSP / COUNT(*) OVER (PARTITION BY t.ST_CD, t.MAJ_CAT) AS SDH_LYSP_MBQ," if lysp else
           " NULL::FLOAT AS SDH_LYSP_FIX, NULL::FLOAT AS SDH_LYSP_MBQ,") +
        f" IFF(t.D_{cm}__CURR_FIX > 0, t.D_{cm}__MODEL_FIX * t.L_{cm}__DISPLAY / t.D_{cm}__CURR_FIX, NULL) AS SDH_MODEL_MBQ"
        f" FROM {t_} t"
        f" LEFT JOIN (SELECT UPPER(TRIM(MAJ_CAT)) AS PM_MC, SSN FROM {stk.PRODUCT_DIM}"
        " QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(MAJ_CAT)) ORDER BY UPDATED_AT DESC NULLS LAST) = 1) pm"
        " ON pm.PM_MC = UPPER(TRIM(t.MAJ_CAT))"
        + (f" LEFT JOIN (SELECT ST_CD, MAJ_CAT, SUM(FIX_LYSP) AS FIX_LYSP, SUM(MBQ_LYSP) AS MBQ_LYSP FROM {DGAP_VIEW}"
           f" WHERE MONTH_ID = {int(cm)} GROUP BY 1, 2) lg ON lg.ST_CD = t.ST_CD AND lg.MAJ_CAT = t.MAJ_CAT" if lysp else "") +
        # 10-Dec-2026 (user: "ST FL DIV - the column should only be FLOOR and the line items should increase by floor, floor is
        # the priority"): the floor of each store x maj-cat is DFS's accepted space plan (SP Live) of the report month - one
        # floor per store x maj-cat (0, 1, 2, -1 ...), with that floor's installed fixtures (the same on every maj-cat of it)
        f" LEFT JOIN (SELECT TRIM(ST_CD) AS SP_ST, TRIM(MAJ_CAT) AS SP_MC, MAX(TRIM(FL)) AS SP_FL, MAX(INSTALLED_FIX) AS SP_INST"
        f" FROM {SP_VIEW} WHERE MONTH_ID = {int(cm)} GROUP BY 1, 2) sp ON sp.SP_ST = TRIM(t.ST_CD) AND sp.SP_MC = TRIM(t.MAJ_CAT)")
    return (
        "(SELECT u.*,"
        f" COUNT(*) OVER ({st}) AS SDH_ST_N,"
        f" MAX(u.Z_NOW__FLR_INSTALLED_FIX) OVER ({st}) AS SDH_ST_INST,"
        f" SUM(u.D_{cm}__CURR_FIX) OVER ({st}) AS SDH_ST_BGT_FIX,"
        f" SUM(u.L_{cm}__SALE_BGT_V) OVER ({st}) AS SDH_ST_BGT_V,"
        f" SUM(u.S_MTD__SALE_V) OVER ({st}) AS SDH_ST_MTD_V,"
        f" SUM(u.L_{cm}__DISPLAY) OVER ({st}) AS SDH_ST_BGT_DISP,"
        f" SUM(u.K_0001__STOCK_Q) OVER ({st}) AS SDH_ST_0001_Q,"
        f" SUM(u.D_{cm}__AUTO_DISP_Q) OVER ({st}) AS SDH_ST_AUTO_Q,"
        f" SUM(u.SDH_LYSP_MBQ) OVER ({st}) AS SDH_ST_LYSP_Q,"
        # the store x floor's row count, installed fixtures and BGT fix (floor tabs: ST-FLR INST GND, INST VS BGT FIX)
        f" COUNT(*) OVER ({sf}) AS SDH_SF_N, MAX(u.SDH_FL_INST) OVER ({sf}) AS SDH_SF_INST,"
        f" SUM(u.D_{cm}__CURR_FIX) OVER ({sf}) AS SDH_SF_BGT_FIX"
        + "".join(f", SUM(u.W_{w}__AVG_GM_V) OVER ({st}) AS SDH_ST_{w}_GM, SUM(u.W_{w}__AVG_AREA) OVER ({st}) AS SDH_ST_{w}_AREA"
                  for w in ("TD", "L7D", "L30D"))
        + f" FROM ({inner}) u)")


def _s(c):
    return f"SUM({c})"


def _st(c):
    """A store-level helper (same value on every row of a store): one store shows it as is; several stores add it once each."""
    return f"IFF(COUNT(DISTINCT ST_CD) = 1, MAX({c}), SUM({c} / NULLIF(SDH_ST_N, 0)))"


def _sf(c):
    """A store x floor helper (same value on every row of a store's floor): one store x floor shows it as is; a group of
    several adds it once per store x floor."""
    return f"IFF(COUNT(DISTINCT ST_CD) = 1 AND COUNT(DISTINCT STK_FLR) <= 1, MAX({c}), SUM({c} / NULLIF(SDH_SF_N, 0)))"


def _pct(num, den):
    """(num / den - 1) x 100, 0 when den is 0 (the Excel's IFERROR(.., 0))."""
    return f"IFF(NVL({den}, 0) = 0, 0, ({num}) / ({den}) * 100 - 100)"


def _flag(p):
    return f"IFF(ABS({p}) > 20, 'GAP', '')"


def _share(c, tot):
    return f"{_s(c)} / NULLIF({_st(tot)}, 0) * 100"


NULLN = "CAST(NULL AS NUMBER)"


def _cols(cm, floor=False):
    """[(band, id, label, fmt, sql)] in the Excel's order. floor=True (ST FL DIV / ST FL SUBDIV): ST-FLR INST GND and INST
    GONDOLA VS BGT FIX are the store x FLOOR's (installed fixtures of the floor, BGT fix of the floor), not the store's. fmt: x decimal, q quantity, v value, p percent (x100), t text."""
    mon = _MON[int(cm[4:]) - 1]
    inst, inst_bgt = ((_sf("SDH_SF_INST"), _sf("SDH_SF_BGT_FIX")) if floor else (_st("SDH_ST_INST"), _st("SDH_ST_BGT_FIX")))
    days = calendar.monthrange(int(cm[:4]), int(cm[4:]))[1]
    bgt, mdl, l7d = _s(f"D_{cm}__CURR_FIX"), _s(f"D_{cm}__MODEL_FIX"), _s(f"L_{cm}__AUTO_FIX_L7D")
    bmbq, mmbq, ambq, lmbq = _s(f"L_{cm}__DISPLAY"), _s("SDH_MODEL_MBQ"), _s(f"D_{cm}__AUTO_DISP_Q"), _s("SDH_LYSP_MBQ")
    sh_bgt, sh_mtd, sh_0001 = (_share(f"L_{cm}__SALE_BGT_V", "SDH_ST_BGT_V"), _share("S_MTD__SALE_V", "SDH_ST_MTD_V"),
                               _share("K_0001__STOCK_Q", "SDH_ST_0001_Q"))
    pd_tgt = f"{_s(f'L_{cm}__SALE_BGT_V')} / {days}"
    ttl_stk = " + ".join(f"NVL(K_{s}__STOCK_Q, 0)" for s in ("0001", "0002", "0003", "0004", "0005", "0006", "0017"))

    def gp(w):
        return f"{_s(f'W_{w}__AVG_GM_V')} / NULLIF({_s(f'W_{w}__AVG_AREA')}, 0)"

    def st_gp(w):
        return f"{_st(f'SDH_ST_{w}_GM')} / NULLIF({_st(f'SDH_ST_{w}_AREA')}, 0)"

    def strw(w):
        return (f"SUM(W_{w}__STR * W_{w}__AVG_SALE_Q) / NULLIF(SUM(IFF(W_{w}__STR IS NULL, 0, W_{w}__AVG_SALE_Q)), 0)")

    F, FB, FA, FL, FC = ("FIXTURE(GONDOLA)", "FIXTURE(GONDOLA) / BGT GND", "FIXTURE(GONDOLA) / AUTO-GND",
                         "FIXTURE(GONDOLA) / LYSP-GND", "FIXTURE(GONDOLA) / ACT GND")
    G, Q, K, C, CB = "FIXTURE(GONDOLA )GAP", "QTY GAP", "STK QTY", "CONT%", "CONTB% GAP"
    B, S, R, P = "BGT SALE -V", "SALE-V-(REF-DATA)-ACT", "1+6-STR", "PD-AVG-GP-PSF"
    PG, PA = "PD-AVG-GP-PSF / ST-GP-PSF", "PD-AVG-GP-PSF / ST-ACH%"
    p_mdl, p_l7d = _pct(bgt, mdl), _pct(bgt, l7d)
    q_mdl, q_auto, q_lysp = _pct(bmbq, mmbq), _pct(bmbq, ambq), _pct(bmbq, lmbq)
    cb_bgt, cb_mtd = _pct(sh_0001, sh_bgt), _pct(sh_0001, sh_mtd)
    return [
        ("ST-FLR INST GND", "SD_FLR_INST", "ST-FLR\nINST\nGND", "x", inst),
        (F, "SD_MDL_GND", "ST\nMDL\nGND", "x", mdl),
        (FB, "SD_BGT_FIX", "TTL BGT\nFIX-MTH", "x", bgt),
        (FB, "SD_BGT_FRESH", "FRESH\nGND", "x", NULLN),
        (FB, "SD_BGT_CART", "C_ART\nGND", "x", NULLN),
        (FB, "SD_BGT_BSFIX", "BS_FIX\nGND", "x", NULLN),
        (F, "SD_ALC_GND", "ALC\nGND", "x", _s(f"L_{cm}__GANDOLA")),
        (FA, "SD_AUTO_TD", "TD", "x", _s(f"L_{cm}__AUTO_FIX_MTD")),
        (FA, "SD_AUTO_L7D", "L-7D", "x", l7d),
        (FA, "SD_AUTO_L4W", "L-4WK", "x", _s(f"L_{cm}__AUTO_FIX_L30D")),
        (FL, "SD_LYSP_BGT", "BGT", "x", _s("SDH_LYSP_FIX")),
        (FL, "SD_LYSP_AUTO", "AUTO", "x", NULLN),
        (FC, "SD_ACT_TTL", "TTL-ACT\nGONDOLA", "x", NULLN),
        (FC, "SD_ACT_FRESH", "FRESH\nGND", "x", NULLN),
        (FC, "SD_ACT_CART", "C_ART\nGND", "x", NULLN),
        (FC, "SD_ACT_BSFIX", "BS_FIX\nGND", "x", NULLN),
        (G, "SD_GAP_MDL", "BGT VS\nMODEL-FIX", "x", f"{bgt} - {mdl}"),
        (G, "SD_GAP_MDL_PCT", "BGT VS\nMODEL-G/D%", "p", p_mdl),
        (G, "SD_GAP_L7D", "BGT VS\nAUTO(L7D)-FIX", "x", f"{bgt} - {l7d}"),
        (G, "SD_GAP_L7D_PCT", "BGT VS\nAUTO(L7D)-G/D%", "p", p_l7d),
        (G, "SD_INST_VS_BGT", "INST GONDOLA\nVS BGT FIX", "x", f"{inst} - {inst_bgt}"),
        (Q, "SD_QG_MDL", "BGT VS MODEL\nQTY GAP", "p", q_mdl),
        (Q, "SD_QG_MDL_F", "GAP", "t", _flag(q_mdl)),
        (Q, "SD_QG_AUTO", "BGT VS AUTO\nQTY GAP", "p", q_auto),
        (Q, "SD_QG_AUTO_F", "GAP ", "t", _flag(q_auto)),
        (Q, "SD_QG_LYSP", "BGT VS LYSP\nQTY GAP", "p", q_lysp),
        (Q, "SD_QG_LYSP_F", "GAP  ", "t", _flag(q_lysp)),
        (K, "SD_MDL_MBQ", "MODEL\nMBQ", "q", mmbq),
        (K, "SD_BGT_MBQ", f"{mon} BGT\nMBQ", "q", bmbq),
        (K, "SD_AUTO_MBQ", "AUTO\nL(7D)", "q", ambq),
        (K, "SD_TTL_STK", "TTL STK\n(1 TO 06+17)", "q", f"SUM({ttl_stk})"),
        (K, "SD_STK_0001", "0001", "q", _s("K_0001__STOCK_Q")),
        (K, "SD_STK_0006", "0006", "q", _s("K_0006__STOCK_Q")),
        (K, "SD_STK_0017", "0017", "q", _s("K_0017__STOCK_Q")),
        (C, "SD_CT_BGT_V", "SALE\nBGT-V", "p", sh_bgt),
        (C, "SD_CT_MTD_V", "SALE\nMTD-V", "p", sh_mtd),
        (C, "SD_CT_BGT_DISP", "BGT\nDISP-Q", "p", _share(f"L_{cm}__DISPLAY", "SDH_ST_BGT_DISP")),
        (C, "SD_CT_0001_Q", "0001\nSTK-Q", "p", sh_0001),
        (C, "SD_CT_AUTO_Q", "AUTO\nSTK-Q", "p", _share(f"D_{cm}__AUTO_DISP_Q", "SDH_ST_AUTO_Q")),
        (C, "SD_CT_LYSP_Q", "LYSP\nSTK-Q", "p", _share("SDH_LYSP_MBQ", "SDH_ST_LYSP_Q")),
        (CB, "SD_CB_BGT", "BGT SALE VS ACT\nSTK CONTB%", "p", cb_bgt),
        (CB, "SD_CB_BGT_F", "BGT SALE VS ACT\nSTK CONTB%-GAP", "t", _flag(cb_bgt)),
        (CB, "SD_CB_MTD", "MTD SALE VS ACT\nSTK 0001 CONTB%", "p", cb_mtd),
        (CB, "SD_CB_MTD_F", "MTD SALE VS ACT\nSTK 0001 CONTB%-GAP", "t", _flag(cb_mtd)),
        (B, "SD_PD_TGT", "PD\nSALE\nTGT", "v", pd_tgt),
        (B, "SD_MTH_TGT", "MTH\nTGT", "v", _s(f"L_{cm}__SALE_BGT_V")),
        (B, "SD_MTH_BGT", "MTH\nBGT", "v", _s(f"L_{cm}__SALE_BGT_V")),
        (S, "SD_S_TD", "TD", "v", _s("S_TD__SALE_V")),
        (S, "SD_S_MTD", "MTD", "v", _s("S_MTD__SALE_V")),
        (S, "SD_S_AVG_L7D", "AVG\nL-7D", "v", _s("S_LAST_7DAYS__AVG_SALE_V")),
        (S, "SD_S_AVG_L4W", "AVG\nL-4WK", "v", _s("S_LAST_4WEEK__AVG_SALE_V")),
        (S, "SD_S_L7D", "L-7D", "v", _s("S_LAST_7DAYS__SALE_V")),
        (S, "SD_S_L4W", "L-4WK", "v", _s("S_LAST_4WEEK__SALE_V")),
        (S, "SD_S_QTR", "QTR\nTILL-DT", "v", _s("S_QTR__SALE_V")),
        (S, "SD_S_SSN_LM", "SSN\nTILL-LM", "v", NULLN),
        (S, "SD_S_LYSP_SSN", "LYSP\nSSN", "v", _s("S_LYSP_SSN__SALE_V")),
        (S, "SD_S_LYSP_MTH", "LYSP\nMTH", "v", _s("S_LYSP_MONTH__SALE_V")),
        (S, "SD_PD_ACH", "PD\nSALE\nACH%", "p", f"{_s('S_TD__SALE_V')} / NULLIF({pd_tgt}, 0) * 100"),
        (R, "SD_STR_TD", "TD\nSTR", "x", strw("TD")),
        (R, "SD_STR_L7D", "L-7D\nSTR", "x", strw("L7D")),
        (R, "SD_STR_L4W", "L-4WK\nSTR", "x", strw("L30D")),
        (P, "SD_GP_BGT", "BGT-GP\nAVG-PSF", "x", NULLN),
        (P, "SD_GP_TD", "TD\nGP\nPSF", "x", gp("TD")),
        (P, "SD_GP_L7D", "L-7D\nGP\nPSF", "x", gp("L7D")),
        (P, "SD_GP_L4W", "L-4WK\nGP\nPSF", "x", gp("L30D")),
        (PG, "SD_STGP_TD", "TD", "x", st_gp("TD")),
        (PG, "SD_STGP_L7D", "L-7D", "x", st_gp("L7D")),
        (PG, "SD_STGP_L4W", "L-4WK", "x", st_gp("L30D")),
        (PA, "SD_STACH_TD", "TD", "p", f"({gp('TD')}) / NULLIF({st_gp('TD')}, 0) * 100"),
        (PA, "SD_STACH_L7D", "L-7D", "p", f"({gp('L7D')}) / NULLIF({st_gp('L7D')}, 0) * 100"),
        (PA, "SD_STACH_L4W", "L-4WK", "p", f"({gp('L30D')}) / NULLIF({st_gp('L30D')}, 0) * 100"),
    ]


_CAT = {False: {"key": None, "val": None}, True: {"key": None, "val": None}}


def _catalogue(base, ready, floor=False):
    """The ST DIV columns (one group per Excel heading block) + the base table's columns (levels / filters read them)."""
    cm, cache = _cm(ready), _CAT[floor]
    if cache["key"] == (cm, id(base)):
        return cache["val"]
    # 09-Dec-2026 (user: "the placement of sections should be the same as in the Excel"): the groups follow the Excel
    # left to right - a heading that comes back later (FIXTURE(GONDOLA) after BGT GND) is a new group, never merged
    # into its earlier one, so the page (which lists columns group by group) keeps the Excel's order
    gl = []
    for band, cid, lab, fmt, sql in _cols(cm, floor):
        if not gl or gl[-1]["group"] != band:
            gl.append({"group": band, "cols": []})
        gl[-1]["cols"].append({"id": cid, "label": lab, "fmt": fmt, "sql": sql})
    phys = list(base["cols"]) + ["STK_FLR", "STK_SSN"]
    val = {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": phys}
    cache.update(key=(cm, id(base)), val=val)
    return val


def _meta_fn(floor):
    def _meta(refresh=False):
        m = stmj._meta(refresh)
        if not m.get("cat"):
            return m
        return dict(m, cat=_catalogue(m["cat"], m.get("ready"), floor))
    return _meta


def default_cols(cm=None):
    return [c[1] for c in _cols(cm or time.strftime("%Y%m"))]


# PRODUCT HIREARCHY (the Excel's A:E): store code / name = the ST level, ST STATUS + SEG = the ST level's extra columns
# (page P.levelExtras - shown, never added to the drill path), DIV = the DIV level. Keys = the page's "_d_<column>" ids.
# The other tabs' own fields (FL = floor, SUB-DIV, SSN = season, MAJ CAT) follow in the same group; a tab shows the ones it has.
DIM_LABELS = {"_d_ST_CD": "ST\nCD", "_d_ST_NM": "ST\nNM", "_d_OLD_NEW": "ST\nSTATUS", "_d_SEG": "SEG", "_d_STK_FLR": "FLOOR",
              "_d_DIV": "DIV", "_d_SUB_DIV": "SUB\nDIV", "_d_STK_SSN": "SSN", "_d_MAJ_CAT": "MAJ\nCAT"}


def default_layout(cm=None):
    """The Excel's heading blocks as the layout's column groups ("BLOCK / SUB-BLOCK" = two heading tiers)."""
    groups = [{"name": "PRODUCT HIREARCHY", "cols": list(DIM_LABELS)}]
    for band, cid, _l, _f, _s_ in _cols(cm or time.strftime("%Y%m")):
        if groups and groups[-1]["name"] == band:
            groups[-1]["cols"].append(cid)
        else:
            groups.append({"name": band, "cols": [cid]})
    # order = the Excel's column order (the page places listed columns by it, before any group logic)
    return {"order": [c[1] for c in _cols(cm or time.strftime("%Y%m"))], "frozen": {}, "widths": {}, "groups": groups, "outline": {}}


class _StkPlanDiv(Explorer):
    def config(self, refresh=False):
        """This tab's saved columns, or - until a MIS admin saves some - the Excel's columns and heading blocks."""
        own = super().config(refresh)
        if own.get("updated_by") is None and own.get("updated_at") is None:
            cm = _cm(stmj._meta(False).get("ready"))
            return dict(own, cols=default_cols(cm), layout=default_layout(cm), labels=dict(DIM_LABELS))
        # 10-Dec-2026: a set saved while only ST DIV had this format has no names for the other tabs' fields (FLOOR, SUB DIV,
        # SSN, MAJ CAT - the page then showed "STK-FLR"): add the missing names and place the fields in PRODUCT HIREARCHY
        # in DIM_LABELS order, never changing a name or place the admin set
        labels = dict(DIM_LABELS, **(own.get("labels") or {}))
        layout = dict(own.get("layout") or {})
        groups = [dict(g) for g in layout.get("groups") or []]
        ph = next((g for g in groups if str(g.get("name", "")).upper().startswith("PRODUCT")), None)
        if ph is not None:
            have, keys = list(ph.get("cols") or []), list(DIM_LABELS)
            for k in keys:
                if k not in have:
                    nxt = [x for x in keys[keys.index(k) + 1:] if x in have]
                    have.insert(have.index(nxt[0]) if nxt else len(have), k)
            ph["cols"] = have
            layout["groups"] = groups
        return dict(own, labels=labels, layout=layout)


ENGINE = _StkPlanDiv(
    key="stkdv", prefix="/api/v1/mis/stk-plan-div", name="CURRENT MRST DISPLAY GAP", read=stmj._read,
    connect=stmj._connect, meta=_meta_fn(False), source=_source, source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA})",
    levels=stk.LEVELS, presets=stk.PRESETS, cfg_table=T_CFG, default_cols=default_cols(), tile_sql=stmj.TILE_SQL,
    grain=["ST_CD", "MAJ_CAT"], first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat")],
    search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "FL", "SSN", "SEG", "REG"], rank_sql="SUM(S_MTD__SALE_V)", sort_re=r"^SD_S_MTD$",
    level_extras={"ST": [("OLD_NEW", "ST\nSTATUS"), ("SEG", "SEG")]},
    file_stem="CURRENT_MRST_DISPLAY_GAP", rebuild=None, link_source=False)
router = ENGINE.router

# 10-Dec-2026 (user: "floor is the priority" on ST FL DIV): the floor tabs (ST FL DIV, ST FL SUBDIV) - same columns, headings
# and saved column set, rows split by the space-plan floor, the two fixture columns at store x floor
ENGINE_FL = _StkPlanDiv(
    key="stkdvf", prefix="/api/v1/mis/stk-plan-div-fl", name="CURRENT MRST DISPLAY GAP (FLOOR)", read=stmj._read,
    connect=stmj._connect, meta=_meta_fn(True), source=_source, source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA}) + {SP_VIEW}",
    levels=stk.LEVELS, presets=stk.PRESETS, cfg_table=T_CFG, default_cols=default_cols(), tile_sql=stmj.TILE_SQL,
    grain=["ST_CD", "MAJ_CAT"], first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat")],
    search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "FL", "SSN", "SEG", "REG"], rank_sql="SUM(S_MTD__SALE_V)", sort_re=r"^SD_S_MTD$",
    level_extras=ENGINE.level_extras if hasattr(ENGINE, "level_extras") else {"ST": [("OLD_NEW", "ST STATUS"), ("SEG", "SEG")]},
    file_stem="CURRENT_MRST_DISPLAY_GAP", rebuild=None, link_source=False)
router_fl = ENGINE_FL.router


# ---------------------------------------------------------------------------------------------------------------------------
# CURRENT MRST 1 .. 8 (22-Dec-2026, V65022 / Mohit Kumar, user: "8 copies of the same report for now, numbered at the end -
# CURRENT MRST 1, 2 ..."; "separate reports with own layout, keep all 5 tabs"). Each copy = CURRENT MRST DISPLAY GAP as it is:
# same rows (STMJ_EXP + the same query-time columns), same formulas, same 6 tabs, so a data or formula change of CURRENT MRST
# reaches every copy. Each has its own pair of APIs (/api/v1/mis/stk-plan-div-c<n>, -c<n>-fl), its own admin column set /
# layout (PULSE.STKPLN_DIV_C<n>_CONFIG, made on the first save) and its own presets (..._CONFIG_VIEWS). Until a MIS admin saves
# a copy's own layout, it opens with CURRENT MRST's (saved or default) - a later change there then shows in the copy too.
# Pages /mis/stk-plan-mrst-gap-c<n> (pages/stmj-explorer.js), library cards deploy/add_current_mrst_copies.sql.
N_COPIES = 8
# 22-Dec-2026 (user): copies 1-4 renamed; the rest keep "CURRENT MRST <n>" (same list in pages/stmj-explorer.js)
COPY_NAMES = {1: "MRST - BGT VS AUTO", 2: "MRST - BGT VS MODEL", 3: "MRDC - BGT VS AUTO", 4: "MRDC - BGT VS MODEL"}


class _StkPlanCopy(_StkPlanDiv):
    def config(self, refresh=False):
        own = Explorer.config(self, refresh)
        if own.get("updated_by") is None and own.get("updated_at") is None:
            return ENGINE.config(refresh)
        return _StkPlanDiv.config(self, refresh)


def _copy(n, floor):
    sfx = f"c{n}" + ("-fl" if floor else "")
    return _StkPlanCopy(
        key=f"stkdvc{n}" + ("f" if floor else ""), prefix=f"/api/v1/mis/stk-plan-div-{sfx}",
        name=COPY_NAMES.get(n, f"CURRENT MRST {n}") + (" (FLOOR)" if floor else ""), read=stmj._read, connect=stmj._connect,
        meta=_meta_fn(floor), source=_source,
        source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA})" + (f" + {SP_VIEW}" if floor else ""),
        levels=stk.LEVELS, presets=stk.PRESETS, cfg_table=f"{SCH}.STKPLN_DIV_C{n}_CONFIG", default_cols=default_cols(),
        tile_sql=stmj.TILE_SQL, grain=["ST_CD", "MAJ_CAT"],
        first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat")],
        search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "FL", "SSN", "SEG", "REG"], rank_sql="SUM(S_MTD__SALE_V)", sort_re=r"^SD_S_MTD$",
        level_extras={"ST": [("OLD_NEW", "ST\nSTATUS"), ("SEG", "SEG")]},
        file_stem="".join(ch if ch.isalnum() else "_" for ch in COPY_NAMES.get(n, f"CURRENT MRST {n}")).replace("___", "_"), rebuild=None, link_source=False)


COPIES = {n: (_copy(n, False), _copy(n, True)) for n in range(1, N_COPIES + 1)}
routers_copies = [e.router for pair in COPIES.values() for e in pair]
