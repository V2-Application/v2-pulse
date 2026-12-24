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
    CONTB% GAP = BGT sale share / 0001 stock share - 1 and MTD sale share / 0001 stock share - 1; GAP beyond +/-30% (23-Dec-2026,
                 FORMAT FOR GAP (1).xlsx; was 0001 share / sale share - 1, +/-20%)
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
from .mis_explorer_engine import Explorer, psum_sql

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


def _st_inst():
    """The store's installed gondolas (ST-FLR INST GND): DFS MRST floor figure, else (23-Dec-2026 - DFS's floor view lost it on
    17-Dec) the store's ST_INSTALLED_FIX the ST-MJ build copies from DISP VS SALE, once the built table has that column."""
    try:
        have = "D__ST_INSTALLED_FIX" in ((stmj._meta(False).get("cat") or {}).get("cols") or [])
    except Exception:  # noqa: BLE001 - meta unreadable: the floor figure only
        have = False
    return "COALESCE(u.Z_NOW__FLR_INSTALLED_FIX, u.D__ST_INSTALLED_FIX)" if have else "u.Z_NOW__FLR_INSTALLED_FIX"


# 23-Dec-2026: LYSP columns read from the ST-MJ table itself (LYSP sale) - they never need the V_RPT_DISPLAY_GAP join
_NO_DGAP = {"SD_LYSP_SALE_Q", "SD_CT_LYSP_Q", "SD_S_LYSP_SSN", "SD_S_LYSP_MTH"}


def _source(ready, keys=None, excl_div=()):
    """`keys`: the column ids the query shows (None = not known: everything). 22-Dec-2026 (Nikhil: "why is it taking so
    long when I filter - it used to be smooth"): the LYSP join (V_RPT_DISPLAY_GAP, ~3 GB scanned and ~3 s to compile)
    was ~5 of every query's 6 s, also for reports with no LYSP column. It is joined only when a LYSP column is shown;
    otherwise SDH_LYSP_* are empty (same names, so the rest of the SQL is unchanged).
    `excl_div` (23-Dec-2026, a copy's own setting - COPY_EXCL_DIV): divisions left out before anything is added up, so they are
    also out of the store totals (CONT% / CONTB% shares, store-level columns)."""
    cm = _cm(ready)
    lysp = keys is None or any("LYSP" in str(k).upper() and str(k) not in _NO_DGAP for k in keys)
    t_ = stmj.T_DATA
    st = "PARTITION BY u.ST_CD"
    sf = "PARTITION BY u.ST_CD, u.STK_FLR"
    # inner: the rows + season, floor, LYSP (split over a key's rows) and model MBQ; outer: the store's totals (Snowflake
    # cannot nest one window function inside another)
    inner = (
        # 23-Dec-2026 (user: "fix empty floors"): a maj-cat missing from SP Live gets the floor its store's SUB-DIVISION mostly
        # sits on in SP Live, else its DIVISION's ("NA" floors are not copied); still nothing (division not in the space plan,
        # or a store with no SP Live) = 'NOT IN SP'. Dec-2026: plan alone 65% of rows, + fallback 91%, 1.8% of BGT fix left
        "SELECT t.*, COALESCE(NULLIF(TRIM(sp.SP_FL), ''),"
        " MODE(IFF(UPPER(TRIM(sp.SP_FL)) IN ('NA', ''), NULL, TRIM(sp.SP_FL))) OVER (PARTITION BY t.ST_CD, t.SUB_DIV),"
        " MODE(IFF(UPPER(TRIM(sp.SP_FL)) IN ('NA', ''), NULL, TRIM(sp.SP_FL))) OVER (PARTITION BY t.ST_CD, t.DIV),"
        " 'NOT IN SP') AS STK_FLR, sp.SP_INST AS SDH_FL_INST, NULLIF(TRIM(pm.SSN), '') AS STK_SSN,"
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
        f" FROM {SP_VIEW} WHERE MONTH_ID = {int(cm)} GROUP BY 1, 2) sp ON sp.SP_ST = TRIM(t.ST_CD) AND sp.SP_MC = TRIM(t.MAJ_CAT)"
        + (" WHERE NVL(UPPER(TRIM(t.DIV)), '') NOT IN (" + ", ".join("'" + str(d).upper().replace("'", "") + "'" for d in excl_div) + ")"
           if excl_div else ""))
    return (
        "(SELECT u.*,"
        f" COUNT(*) OVER ({st}) AS SDH_ST_N,"
        f" MAX({_st_inst()}) OVER ({st}) AS SDH_ST_INST,"
        f" SUM(u.D_{cm}__CURR_FIX) OVER ({st}) AS SDH_ST_BGT_FIX,"
        f" SUM(u.L_{cm}__SALE_BGT_V) OVER ({st}) AS SDH_ST_BGT_V,"
        f" SUM(u.S_MTD__SALE_V) OVER ({st}) AS SDH_ST_MTD_V,"
        f" SUM(u.L_{cm}__DISPLAY) OVER ({st}) AS SDH_ST_BGT_DISP,"
        f" SUM(u.K_0001__STOCK_Q) OVER ({st}) AS SDH_ST_0001_Q,"
        f" SUM(u.D_{cm}__AUTO_DISP_Q) OVER ({st}) AS SDH_ST_AUTO_Q,"
        f" SUM(u.SDH_LYSP_MBQ) OVER ({st}) AS SDH_ST_LYSP_Q,"
        f" SUM(u.S_LYSP_MONTH__SALE_Q) OVER ({st}) AS SDH_ST_LYSP_SQ,"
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


def _flag(p, lim=20, side=None):
    """GAP beyond +/-lim; side "lt" = only below -lim, "gt" = only above +lim ("both" / None = either side)."""
    if side == "lt":
        return f"IFF(({p}) < -{lim}, 'GAP', '')"
    if side == "gt":
        return f"IFF(({p}) > {lim}, 'GAP', '')"
    return f"IFF(ABS({p}) > {lim}, 'GAP', '')"


def _share(c, tot):
    return f"{_s(c)} / NULLIF({_st(tot)}, 0) * 100"


NULLN = "CAST(NULL AS NUMBER)"


def _cols(cm, floor=False, side=None):
    """[(band, id, label, fmt, sql)] in the Excel's order. floor=True (ST FL DIV / ST FL SUBDIV): ST-FLR INST GND and INST
    GONDOLA VS BGT FIX are the store x FLOOR's (installed fixtures of the floor, BGT fix of the floor), not the store's. fmt: x decimal, q quantity, v value, p percent (x100), t text.
    side "both" (the MRDC < 70% / > 130% reports, see GAP_COPIES): GAP = BGT below 70% or above 130% of the other figure
    (+/-30%; "lt" / "gt" = one side only), and the extra columns of _gap_extra. side "main" (MRDC - BGT VS AUTO, see
    MAIN_EXTRA_COPIES): the extra columns only, GAP stays +/-20%."""
    rows = _cols_base(cm, floor, _lim(side), side)
    if not side:
        return rows
    extra = _gap_extra(cm, side)
    out = []
    for r in rows:
        out += [e[2:] for e in extra if e[0] == r[1] and not e[1]]   # placed before r
        out.append(r)
        out += [e[2:] for e in extra if e[0] == r[1] and e[1]]       # placed after r
    return out


# 23-Dec-2026 (user, for the < 70% / > 130% reports): (anchor id, after?, band, id, label, fmt, sql)
#   FIXTURE(GONDOLA )GAP: a GAP column next to BGT VS MODEL-G/D% and BGT VS AUTO(L7D)-G/D%
#   QTY GAP:  BGT VS MODEL QTY = {mon} BGT MBQ - MODEL MBQ (quantity), before the BGT VS MODEL QTY GAP %
#   STK QTY:  FILL RATE % after TTL STK - the MRST Sales Gap report's FILL RATE % (mis_mrst_gap G__FILL, preset "MRST DIV SALE &
#             STOCK GAP"): (0001 stock + store/hub SIT qty) / {mon} BGT MBQ (= DISP MBQ, L_<cm>__DISPLAY) x 100
SIT_COL = '"V_PV__STORE-HUB-SIT-QTY"'


def _lim(side):
    """GAP limit in %: +/-20 for CURRENT MRST and its copies (also "main"), 30 for the < 70% / > 130% reports."""
    return 20 if side in (None, "main") else 30


def _gap_extra(cm, side=None):
    bgt, mdl, l7d = _s(f"D_{cm}__CURR_FIX"), _s(f"D_{cm}__MODEL_FIX"), _s(f"L_{cm}__AUTO_FIX_L7D")
    bmbq, mmbq, ambq = _s(f"L_{cm}__DISPLAY"), _s("SDH_MODEL_MBQ"), _s(f"D_{cm}__AUTO_DISP_Q")
    G, Q, K = "FIXTURE(GONDOLA )GAP", "QTY GAP", "STK QTY"
    fill = f"100 * (SUM(NVL(K_0001__STOCK_Q, 0)) + SUM(NVL({SIT_COL}, 0))) / NULLIF({bmbq}, 0)"
    return [
        ("SD_GAP_MDL_PCT", True, G, "SD_GAP_MDL_F", "BGT VS\nMODEL-GAP", "t", _flag(_pct(bgt, mdl), _lim(side), side)),
        ("SD_GAP_L7D_PCT", True, G, "SD_GAP_L7D_F", "BGT VS\nAUTO(L7D)-GAP", "t", _flag(_pct(bgt, l7d), _lim(side), side)),
        ("SD_QG_MDL", False, Q, "SD_QG_MDL_Q", "BGT VS MODEL\nQTY", "q", f"{bmbq} - {mmbq}"),
        # 23-Dec-2026 (V65022, MRST - BGT VS AUTO < 70% / > 130%): BGT VS AUTO QTY = BGT MBQ - AUTO L(7D) - only those reports
        # place it (_MRST_ONLY), the MRDC ones do not
        ("SD_QG_AUTO", False, Q, "SD_QG_AUTO_Q", "BGT VS AUTO\nQTY", "q", f"{bmbq} - {ambq}"),
        ("SD_TTL_STK", True, K, "SD_FILL", "FILL\nRATE %", "p", fill),
    ]


def _cols_base(cm, floor, lim, side=None):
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
    # 23-Dec-2026 (user, Excel "FORMAT FOR GAP (1)": CONTB% = CONT% SALE / CONT% 0001 STK, GAP beyond +/-30%; user chose ratio - 1):
    # sale share / 0001 stock share - 1 (was 0001 share / sale share - 1, GAP beyond +/-20%)
    cb_bgt, cb_mtd = _pct(sh_bgt, sh_0001), _pct(sh_mtd, sh_0001)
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
        (Q, "SD_QG_MDL_F", "GAP", "t", _flag(q_mdl, lim, side)),
        (Q, "SD_QG_AUTO", "BGT VS AUTO\nQTY GAP", "p", q_auto),
        (Q, "SD_QG_AUTO_F", "GAP ", "t", _flag(q_auto, lim, side)),
        (Q, "SD_QG_LYSP", "BGT VS LYSP\nQTY GAP", "p", q_lysp),
        (Q, "SD_QG_LYSP_F", "GAP  ", "t", _flag(q_lysp, lim, side)),
        (K, "SD_MDL_MBQ", "MODEL\nMBQ", "q", mmbq),
        (K, "SD_BGT_MBQ", f"{mon} BGT\nMBQ", "q", bmbq),
        (K, "SD_AUTO_MBQ", "AUTO\nL(7D)", "q", ambq),
        (K, "SD_TTL_STK", "TTL STK\n(1 TO 06+17)", "q", f"SUM({ttl_stk})"),
        (K, "SD_STK_0001", "0001", "q", _s("K_0001__STOCK_Q")),
        (K, "SD_STK_0006", "0006", "q", _s("K_0006__STOCK_Q")),
        (K, "SD_STK_0017", "0017", "q", _s("K_0017__STOCK_Q")),
        (K, "SD_LYSP_SALE_Q", "LYSP\nSALE-Q", "q", _s("S_LYSP_MONTH__SALE_Q")),   # 23-Dec-2026: Excel STK QTY > LYSP SALE-Q (for CONT% LYSP SALE-Q)
        (C, "SD_CT_BGT_V", "SALE\nBGT-V", "p", sh_bgt),
        (C, "SD_CT_MTD_V", "SALE\nMTD-V", "p", sh_mtd),
        (C, "SD_CT_BGT_DISP", "BGT\nDISP-Q", "p", _share(f"L_{cm}__DISPLAY", "SDH_ST_BGT_DISP")),
        (C, "SD_CT_0001_Q", "0001\nSTK-Q", "p", sh_0001),
        (C, "SD_CT_AUTO_Q", "AUTO\nSTK-Q", "p", _share(f"D_{cm}__AUTO_DISP_Q", "SDH_ST_AUTO_Q")),
        (C, "SD_CT_LYSP_Q", "LYSP\nSALE-Q", "p", _share("S_LYSP_MONTH__SALE_Q", "SDH_ST_LYSP_SQ")),   # 23-Dec-2026: was LYSP MBQ
        (CB, "SD_CB_BGT", "BGT SALE VS ACT\nSTK CONTB%", "p", cb_bgt),
        (CB, "SD_CB_BGT_F", "BGT SALE VS ACT\nSTK CONTB%-GAP", "t", _flag(cb_bgt, 30)),
        (CB, "SD_CB_MTD", "MTD SALE VS ACT\nSTK 0001 CONTB%", "p", cb_mtd),
        (CB, "SD_CB_MTD_F", "MTD SALE VS ACT\nSTK 0001 CONTB%-GAP", "t", _flag(cb_mtd, 30)),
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


# 23-Dec-2026 (user: "if I hover on any column or click, I can see the formula"): the formula of each column, shown on its
# heading (hover, or the heading's fx icon). {m} = the report month's field suffix (e.g. 202612), {mon} = its name (DEC).
_TIPS = {
    "SD_FLR_INST": "ST-FLR INST GND = installed gondolas of the store (one value per store, never added across its rows)\nsource: DFS MRST store installed fix (Disp vs Sale ST_INSTALLED_FIX); floor tabs: SP Live installed fix of the floor",
    "SD_MDL_GND": "ST MDL GND = SUM(model fixtures)\nsource: DFS Disp vs Sale MODEL_FIX (D_{m}__MODEL_FIX)",
    "SD_BGT_FIX": "TTL BGT FIX-MTH = SUM(store BGT fixtures of {mon})\nsource: DFS Disp vs Sale CURR_FIX (D_{m}__CURR_FIX)",
    "SD_BGT_FRESH": "FRESH GND - no source yet (blank)", "SD_BGT_CART": "C_ART GND - no source yet (blank)",
    "SD_BGT_BSFIX": "BS_FIX GND - no source yet (blank)",
    "SD_ALC_GND": "ALC GND = SUM(allocated gondolas)\nsource: DFS Plan Store Live GANDOLA (L_{m}__GANDOLA)",
    "SD_AUTO_TD": "AUTO-GND TD = SUM(auto fixtures, month to date)\nsource: L_{m}__AUTO_FIX_MTD",
    "SD_AUTO_L7D": "AUTO-GND L-7D = SUM(auto fixtures, last 7 days)\nsource: L_{m}__AUTO_FIX_L7D",
    "SD_AUTO_L4W": "AUTO-GND L-4WK = SUM(auto fixtures, last 30 days)\nsource: L_{m}__AUTO_FIX_L30D",
    "SD_LYSP_BGT": "LYSP-GND BGT = SUM(LYSP fixtures of {mon})\nsource: PULSE.V_RPT_DISPLAY_GAP FIX_LYSP",
    "SD_LYSP_AUTO": "LYSP-GND AUTO - no source yet (blank)",
    "SD_ACT_TTL": "TTL-ACT GONDOLA - no source yet (blank)", "SD_ACT_FRESH": "ACT FRESH GND - no source yet (blank)",
    "SD_ACT_CART": "ACT C_ART GND - no source yet (blank)", "SD_ACT_BSFIX": "ACT BS_FIX GND - no source yet (blank)",
    "SD_GAP_MDL": "BGT VS MODEL-FIX = TTL BGT FIX-MTH - ST MDL GND",
    "SD_GAP_MDL_PCT": "BGT VS MODEL-G/D% = TTL BGT FIX-MTH / ST MDL GND - 1 (0 when ST MDL GND is 0)",
    "SD_GAP_L7D": "BGT VS AUTO(L7D)-FIX = TTL BGT FIX-MTH - AUTO-GND L-7D",
    "SD_GAP_L7D_PCT": "BGT VS AUTO(L7D)-G/D% = TTL BGT FIX-MTH / AUTO-GND L-7D - 1 (0 when AUTO L-7D is 0)",
    "SD_INST_VS_BGT": "INST GONDOLA VS BGT FIX = ST-FLR INST GND - the store's total TTL BGT FIX-MTH (floor tabs: the floor's)",
    "SD_QG_MDL": "BGT VS MODEL QTY GAP = {mon} BGT MBQ / MODEL MBQ - 1 (0 when MODEL MBQ is 0)",
    "SD_QG_MDL_F": "GAP when BGT VS MODEL QTY GAP is above +20% or below -20%",
    "SD_QG_AUTO": "BGT VS AUTO QTY GAP = {mon} BGT MBQ / AUTO L(7D) - 1 (0 when AUTO L(7D) is 0)",
    "SD_QG_AUTO_F": "GAP when BGT VS AUTO QTY GAP is above +20% or below -20%",
    "SD_QG_LYSP": "BGT VS LYSP QTY GAP = {mon} BGT MBQ / LYSP MBQ - 1 (0 when LYSP MBQ is 0)",
    "SD_QG_LYSP_F": "GAP when BGT VS LYSP QTY GAP is above +20% or below -20%",
    "SD_MDL_MBQ": "MODEL MBQ = SUM(model fixtures x BGT MBQ / BGT fixtures) per store x maj-cat (no model MBQ feed)",
    "SD_BGT_MBQ": "{mon} BGT MBQ = SUM(budget display qty)\nsource: DFS Plan Store Live DISPLAY (L_{m}__DISPLAY)",
    "SD_AUTO_MBQ": "AUTO L(7D) = SUM(auto display qty)\nsource: DFS Disp vs Sale AUTO_DISP_Q (D_{m}__AUTO_DISP_Q)",
    "SD_TTL_STK": "TTL STK (1 TO 06+17) = SUM(stock Q of 0001 + 0002 + 0003 + 0004 + 0005 + 0006 + 0017)",
    "SD_STK_0001": "0001 = SUM(0001 stock Q)", "SD_STK_0006": "0006 = SUM(0006 stock Q)", "SD_STK_0017": "0017 = SUM(0017 stock Q)",
    "SD_LYSP_SALE_Q": "LYSP SALE-Q = SUM(sale Q of the same month last year)\nsource: ST-MJ S_LYSP_MONTH__SALE_Q",
    "SD_CT_BGT_V": "CONT% SALE BGT-V = MTH BGT of the row / MTH BGT of the whole store\n(Excel: =IFERROR([MTH BGT] / SUMIFS([MTH BGT], [ST CD], this [ST CD]), 0))",
    "SD_CT_MTD_V": "CONT% SALE MTD-V = MTD sale V of the row / MTD sale V of the whole store\n(Excel: =IFERROR([MTD] / SUMIFS([MTD], [ST CD], this [ST CD]), 0))",
    "SD_CT_BGT_DISP": "CONT% BGT DISP-Q = {mon} BGT MBQ of the row / {mon} BGT MBQ of the whole store\n(Excel: =IFERROR([{mon} BGT MBQ] / SUMIFS([{mon} BGT MBQ], [ST CD], this [ST CD]), 0))",
    "SD_CT_0001_Q": "CONT% 0001 STK-Q = 0001 stock Q of the row / 0001 stock Q of the whole store\n(Excel: =IFERROR([0001 STK] / SUMIFS([0001 STK], [ST CD], this [ST CD]), 0))",
    "SD_CT_AUTO_Q": "CONT% AUTO STK-Q = AUTO L(7D) of the row / AUTO L(7D) of the whole store\n(Excel: =IFERROR([AUTO L(7D)] / SUMIFS([AUTO L(7D)], [ST CD], this [ST CD]), 0))",
    "SD_CT_LYSP_Q": "CONT% LYSP SALE-Q = LYSP SALE-Q of the row / LYSP SALE-Q of the whole store\n(Excel: =IFERROR([LYSP SALE-Q] / SUMIFS([LYSP SALE-Q], [ST CD], this [ST CD]), 0))",
    "SD_CB_BGT": "BGT SALE VS ACT STK CONTB% = CONT% SALE BGT-V / CONT% 0001 STK-Q - 1 (0 when CONT% 0001 STK-Q is 0)\n(Excel: =IFERROR([CONT% SALE BGT-V] / [CONT% 0001 STK-Q], 0), shown as ratio - 1)",
    "SD_CB_BGT_F": "GAP when BGT SALE VS ACT STK CONTB% is above +30% or below -30%",
    "SD_CB_MTD": "MTD SALE VS ACT STK 0001 CONTB% = CONT% SALE MTD-V / CONT% 0001 STK-Q - 1 (0 when CONT% 0001 STK-Q is 0)\n(Excel: =IFERROR([CONT% SALE MTD-V] / [CONT% 0001 STK-Q], 0), shown as ratio - 1)",
    "SD_CB_MTD_F": "GAP when MTD SALE VS ACT STK 0001 CONTB% is above +30% or below -30%",
    "SD_PD_TGT": "PD SALE TGT = MTH BGT / days in {mon}",
    "SD_MTH_TGT": "MTH TGT = SUM(sale BGT V of {mon})\nsource: DFS Plan Store Live SALE_BGT_V (L_{m}__SALE_BGT_V)",
    "SD_MTH_BGT": "MTH BGT = SUM(sale BGT V of {mon})\nsource: DFS Plan Store Live SALE_BGT_V (L_{m}__SALE_BGT_V)",
    "SD_S_TD": "TD = SUM(sale V of the as-of day)", "SD_S_MTD": "MTD = SUM(sale V month to date)",
    "SD_S_AVG_L7D": "AVG L-7D = SUM(average daily sale V of the last 7 days)",
    "SD_S_AVG_L4W": "AVG L-4WK = SUM(average daily sale V of the last 4 weeks)",
    "SD_S_L7D": "L-7D = SUM(sale V of the last 7 days)", "SD_S_L4W": "L-4WK = SUM(sale V of the last 4 weeks)",
    "SD_S_QTR": "QTR TILL-DT = SUM(sale V quarter to date)", "SD_S_SSN_LM": "SSN TILL-LM - no source yet (blank)",
    "SD_S_LYSP_SSN": "LYSP SSN = SUM(sale V of the same season last year)",
    "SD_S_LYSP_MTH": "LYSP MTH = SUM(sale V of the same month last year)",
    "SD_PD_ACH": "PD SALE ACH% = TD sale V / PD SALE TGT",
    "SD_STR_TD": "TD STR = 1+6 sell-through of the day; a group = sale-weighted average of its rows' STR\nsource: DFS day trend VW_DT_ST_MJ_TR (TD 0001-AVG-STR)",
    "SD_STR_L7D": "L-7D STR = 1+6 sell-through, last 7 days; a group = sale-weighted average\nsource: DFS day trend VW_DT_ST_MJ_TR (L7D)",
    "SD_STR_L4W": "L-4WK STR = 1+6 sell-through, last 30 days; a group = sale-weighted average\nsource: DFS day trend VW_DT_ST_MJ_TR (L30D)",
    "SD_GP_BGT": "BGT-GP AVG-PSF - no source yet (blank)",
    "SD_GP_TD": "TD GP PSF = SUM(GM V) / SUM(area in sq ft), as-of day\nsource: DFS day trend VW_DT_ST_MJ_TR",
    "SD_GP_L7D": "L-7D GP PSF = SUM(average GM V) / SUM(area), last 7 days",
    "SD_GP_L4W": "L-4WK GP PSF = SUM(average GM V) / SUM(area), last 30 days",
    "SD_STGP_TD": "ST-GP-PSF TD = the whole store's GM V / the whole store's area (as-of day)",
    "SD_STGP_L7D": "ST-GP-PSF L-7D = the whole store's GM V / area, last 7 days",
    "SD_STGP_L4W": "ST-GP-PSF L-4WK = the whole store's GM V / area, last 30 days",
    "SD_STACH_TD": "ST-ACH% TD = TD GP PSF / ST-GP-PSF TD", "SD_STACH_L7D": "ST-ACH% L-7D = L-7D GP PSF / ST-GP-PSF L-7D",
    "SD_STACH_L4W": "ST-ACH% L-4WK = L-4WK GP PSF / ST-GP-PSF L-4WK",
}


_TIPS_GAP = {
    "SD_GAP_MDL_F": "GAP when BGT VS MODEL-G/D% is above +20% or below -20%",
    "SD_GAP_L7D_F": "GAP when BGT VS AUTO(L7D)-G/D% is above +20% or below -20%",
    "SD_QG_MDL_Q": "BGT VS MODEL QTY = {mon} BGT MBQ - MODEL MBQ",
    "SD_QG_AUTO_Q": "BGT VS AUTO QTY = {mon} BGT MBQ - AUTO L(7D)",
    "SD_FILL": "FILL RATE % = (0001 stock Q + store/hub SIT Q) / {mon} BGT MBQ x 100 (blank when BGT MBQ is 0)\n"
               "same formula as FILL RATE % of the MRST Sales Gap report (DIV level MRST)\nsource: K_0001__STOCK_Q, V_PV__STORE-HUB-SIT-QTY, L_{m}__DISPLAY",
}
_GAP20 = "above +20% or below -20%"
_GAP_SIDE = {"both": "below 70% or above 130% of the other figure (below -30% or above +30%)", "lt": "below -30% (BGT below 70% of the other figure)", "gt": "above +30% (BGT above 130% of the other figure)"}


def tip_of(cid, cm, side=None):
    t = (_TIPS_GAP.get(cid) if side else None) or _TIPS.get(cid)
    if t and side in _GAP_SIDE:
        t = t.replace(_GAP20, _GAP_SIDE[side])
    return t.format(m=cm, mon=_MON[int(cm[4:]) - 1]) if t else None


_CAT = {(f, x): {"key": None, "val": None} for f in (False, True) for x in (None, "main", "both", "lt", "gt")}


def _catalogue(base, ready, floor=False, side=None):
    """The ST DIV columns (one group per Excel heading block) + the base table's columns (levels / filters read them)."""
    cm, cache = _cm(ready), _CAT[(floor, side)]
    if cache["key"] == (cm, id(base)):
        return cache["val"]
    # 09-Dec-2026 (user: "the placement of sections should be the same as in the Excel"): the groups follow the Excel
    # left to right - a heading that comes back later (FIXTURE(GONDOLA) after BGT GND) is a new group, never merged
    # into its earlier one, so the page (which lists columns group by group) keeps the Excel's order
    gl = []
    for band, cid, lab, fmt, sql in _cols(cm, floor, side):
        if not gl or gl[-1]["group"] != band:
            gl.append({"group": band, "cols": []})
        gl[-1]["cols"].append({"id": cid, "label": lab, "fmt": fmt, "sql": sql, "tip": tip_of(cid, cm, side)})
    phys = list(base["cols"]) + ["STK_FLR", "STK_SSN"]
    val = {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": phys}
    cache.update(key=(cm, id(base)), val=val)
    return val


def _meta_fn(floor, side=None):
    def _meta(refresh=False):
        m = stmj._meta(refresh)
        if not m.get("cat"):
            return m
        return dict(m, cat=_catalogue(m["cat"], m.get("ready"), floor, side))
    return _meta


def default_cols(cm=None, side=None):
    return [c[1] for c in _cols(cm or time.strftime("%Y%m"), False, side)]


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
        # 23-Dec-2026: LYSP SALE-Q (STK QTY, Excel AW) is new - a set saved before it existed gets it after 0017 (column list,
        # order and heading block); a set saved later keeps whatever the admin chose
        cols = list(own.get("cols") or [])
        if str(own.get("updated_at") or "") < "2026-12-24" and "SD_LYSP_SALE_Q" not in cols and "SD_STK_0017" in cols:
            cols.insert(cols.index("SD_STK_0017") + 1, "SD_LYSP_SALE_Q")
            order = list(layout.get("order") or [])
            if "SD_STK_0017" in order and "SD_LYSP_SALE_Q" not in order:
                order.insert(order.index("SD_STK_0017") + 1, "SD_LYSP_SALE_Q")
                layout["order"] = order
            groups = [dict(g) for g in layout.get("groups") or []]
            for g in groups:
                gc = list(g.get("cols") or [])
                if "SD_STK_0017" in gc and "SD_LYSP_SALE_Q" not in gc:
                    gc.insert(gc.index("SD_STK_0017") + 1, "SD_LYSP_SALE_Q")
                    g["cols"] = gc
            layout["groups"] = groups
        return dict(own, cols=cols, labels=labels, layout=layout)


# 23-Dec-2026 (user, after checking it on MRST - BGT VS AUTO: "remove CO from all the reports"): division CO is left out
# of CURRENT MRST DISPLAY GAP (all tabs) and its 8 copies - out of the rows and of the store totals (CONT% / CONTB% shares,
# store-level columns). FA_CO stays. The MRST GAP hierarchy reports (mis_mrst_gap_hier.py) call _source directly: unchanged.
EXCL_DIV = ("CO",)
_SRC_LBL_X = f" - without division {', '.join(EXCL_DIV)}"


def _source_x(ready, keys=None):
    return _source(ready, keys, EXCL_DIV)


ENGINE = _StkPlanDiv(
    key="stkdv", prefix="/api/v1/mis/stk-plan-div", name="CURRENT MRST DISPLAY GAP", read=stmj._read,
    connect=stmj._connect, meta=_meta_fn(False), source=_source_x, source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA})" + _SRC_LBL_X,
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
    connect=stmj._connect, meta=_meta_fn(True), source=_source_x, source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA}) + {SP_VIEW}" + _SRC_LBL_X,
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
N_COPIES = 22
# copy numbers served: 1 .. 14, 21, 22 - 9, 10, 13, 14 = MRDC < 70% / > 130% (GAP_COPIES, Pinku); 11, 12, 21, 22 = MRST - BGT VS
# MODEL / AUTO < 70% / > 130% (COPY_PICK, V65022)
COPY_NS = list(range(1, 15)) + [21, 22]
# 22-Dec-2026 (user): copies 1-4 renamed; the rest keep "CURRENT MRST <n>" (same list in pages/stmj-explorer.js)
# 23-Dec-2026: divisions left out of the rows and store totals - EXCL_DIV (CURRENT MRST and every copy), see above
COPY_EXCL_DIV = {n: EXCL_DIV for n in COPY_NS}
COPY_NAMES = {1: "MRST - BGT VS AUTO", 2: "MRST - BGT VS MODEL", 3: "MRDC - BGT VS AUTO", 4: "MRDC - BGT VS MODEL",
              9: "MRDC - BGT VS AUTO < 70%", 10: "MRDC - BGT VS AUTO > 130%",
              13: "MRDC - BGT VS MODEL < 70%", 14: "MRDC - BGT VS MODEL > 130%",
              11: "MRST - BGT VS MODEL < 70%", 12: "MRST - BGT VS MODEL > 130%",
              21: "MRST - BGT VS AUTO < 70%", 22: "MRST - BGT VS AUTO > 130%"}
# 23-Dec-2026 (V65022, user: "keep MRST - BGT VS AUTO as it is - add 2 new reports MRST BGT VS AUTO < 70% and > 130%, same for
# MODEL, with all the new changes"; rows picked by the QTY gap): the MRST < 70% / > 130% reports show only the rows (at the
# tab's grain) whose BGT VS AUTO / MODEL QTY GAP (BGT MBQ / AUTO L(7D) | MODEL MBQ - 1) is below -30% (ratio < 70%) or above
# +30% (ratio > 130%) - a column filter every request carries (engine Explorer.force_cf); a row whose AUTO / MODEL is 0 is in
# neither. GAP flags on both sides at +/-30% (side "both"). (the report it starts from, QTY GAP column, op, value)
COPY_PICK = {21: (1, "SD_QG_AUTO", "lt", -30), 22: (1, "SD_QG_AUTO", "gt", 30),
             11: (2, "SD_QG_MDL", "lt", -30), 12: (2, "SD_QG_MDL", "gt", 30)}
# columns they add to the layout they start from - (column, placed after; "<x" = before x)
_X_AUTO = [("SD_FILL", "SD_TTL_STK"), ("SD_GAP_L7D_F", "SD_GAP_L7D_PCT"), ("SD_QG_AUTO_Q", "<SD_QG_AUTO")]
_X_MDL = [("SD_FILL", "SD_TTL_STK"), ("SD_GAP_MDL_F", "SD_GAP_MDL_PCT"), ("SD_QG_MDL_Q", "<SD_QG_MDL")]
COPY_EXTRA = {21: _X_AUTO, 22: _X_AUTO, 11: _X_MDL, 12: _X_MDL}
# 24-Dec-2026 (user: "update the same changes in MRST - BGT VS AUTO, MRST - BGT VS MODEL but keep the gap ... 30%"): copies 1 / 2
# get the same GAP at +/-30% on both sides (side "both") and the same extra columns as their < 70% / > 130% reports, on top of
# their saved layout - but all rows (no COPY_PICK filter)
COPY_SIDE = {1: "both", 2: "both"}
COPY_EXTRA.update({1: _X_AUTO, 2: _X_MDL})


def _add_cols(cfg, extra):
    """cfg with each (column, anchor) of `extra` placed in its column list, order and heading block - right after the
    anchor ("<x": just before x), when it is not there yet; an anchor that is not there: end of the column list only."""
    cfg = dict(cfg)
    cols = list(cfg.get("cols") or [])
    layout = dict(cfg.get("layout") or {})
    order = list(layout.get("order") or [])
    groups = [dict(g, cols=list(g.get("cols") or [])) for g in layout.get("groups") or []]
    for cid, after in extra:
        before, a = after.startswith("<"), after.lstrip("<")

        def put(lst):
            if cid in lst or a not in lst:
                return False
            lst.insert(lst.index(a) + (0 if before else 1), cid)
            return True
        put(cols) or (cid in cols) or cols.append(cid)
        put(order)
        for g in groups:
            if put(g["cols"]):
                break
    layout.update(order=order, groups=groups)
    return dict(cfg, cols=cols, layout=layout)


# 23-Dec-2026 (user: "add new report <70 and >130 ... does not change previous report, other links"; links: library reports
# pln-current-mrst-copy-9 / -10; then "I want 4 reports - MRDC - BGT VS AUTO < 70%, > 130%, MRDC - BGT VS MODEL < 70%, > 130%"):
# copies 9 / 10 = MRDC - BGT VS AUTO < 70% / > 130%, copies 13 / 14 = MRDC - BGT VS MODEL < 70% / > 130% - GAP only when BGT is
# below 70% (lt) / above 130% (gt) of the other figure, with the extra columns of _gap_extra. Copies 3 / 4 (MRDC - BGT VS AUTO /
# MODEL) unchanged. Until a MIS admin saves their own layout they open with copy 3's (AUTO) / 4's (MODEL) layout plus those
# columns. (layout copy, side): side "lt" / "gt" = one side only, "both" = either side.
GAP_COPIES = {9: (3, "lt"), 10: (3, "gt"), 13: (4, "lt"), 14: (4, "gt")}
# 24-Dec-2026 (user: "add these columns in mrdc main report" - link pln-current-mrst-copy-3; then "same like add on MRDC - BGT
# VS MODEL"): MRDC - BGT VS AUTO (copy 3) and MRDC - BGT VS MODEL (copy 4) get the extra columns of _gap_extra too (BGT VS
# MODEL-GAP, BGT VS AUTO(L7D)-GAP, BGT VS MODEL QTY, FILL RATE %); their GAP rule stays +/-20%. Their saved layouts get them next
# to their anchors (_place_extra), also when saved again later without them.
MAIN_EXTRA_COPIES = {3, 4}


_MRST_ONLY = {"SD_QG_AUTO_Q"}   # extra columns only the MRST < 70% / > 130% reports place (COPY_EXTRA)


def _place_extra(cfg, cm):
    """Put the extra columns of _gap_extra into a column set made without them: next to their anchor in the column list, the order
    and the anchor's heading block. Skipped for a column the set already has or whose anchor it does not show."""
    cols, layout = list(cfg.get("cols") or []), dict(cfg.get("layout") or {})
    order, groups = list(layout.get("order") or []), [dict(g) for g in layout.get("groups") or []]

    def put(lst, new, anchor, after):
        if new not in lst and anchor in lst:
            lst.insert(lst.index(anchor) + (1 if after else 0), new)

    for anchor, after, _b, cid, *_ in _gap_extra(cm):
        if cid in _MRST_ONLY or cid in cols or anchor not in cols:
            continue
        put(cols, cid, anchor, after)
        put(order, cid, anchor, after)
        for g in groups:
            gc = list(g.get("cols") or [])
            put(gc, cid, anchor, after)
            g["cols"] = gc
    layout.update(order=order, groups=groups)
    return dict(cfg, cols=cols, layout=layout)


class _StkPlanCopy(_StkPlanDiv):
    base_copy = None   # GAP_COPIES: the copy whose layout this one opens with until it has its own
    place_extra = False   # MAIN_EXTRA_COPIES: the extra columns join this copy's own layout
    n, floor = 0, False

    def config(self, refresh=False):
        own = Explorer.config(self, refresh)
        if own.get("updated_by") is None and own.get("updated_at") is None:
            pick = COPY_PICK.get(self.n)
            if pick:   # MRST < 70% / > 130%: MRST - BGT VS AUTO / MODEL's layout (same tab kind) + their columns
                return _add_cols(COPIES[pick[0]][1 if self.floor else 0].config(refresh), COPY_EXTRA.get(self.n) or [])
            if self.base_copy:
                return _place_extra(COPIES[self.base_copy][0].config(refresh), _cm(stmj._meta(False).get("ready")))
            cfg = ENGINE.config(refresh)
        else:
            cfg = _StkPlanDiv.config(self, refresh)
        if self.n in COPY_SIDE:   # MRST - BGT VS AUTO / MODEL: the extra columns on top of the saved layout
            return _add_cols(cfg, COPY_EXTRA.get(self.n) or [])
        return _place_extra(cfg, _cm(stmj._meta(False).get("ready"))) if self.place_extra else cfg

    def _measure_sql(self, cat, cols=None, raw=False):
        """A force_cf column (COPY_PICK's QTY GAP) is always computed - its filter needs it, shown or not."""
        sel, keys = super()._measure_sql(cat, cols, raw)
        for f in self.force_cf:
            c = cat["byId"].get(f["col"])
            if c and f["col"] not in keys:
                sel.append(f"{c['sql'] if raw else psum_sql(c['sql'], None)} AS \"{f['col']}\"")
                keys.append(f["col"])
        return sel, keys


def _copy(n, floor):
    e = _copy_engine(n, floor)
    e.base_copy = (GAP_COPIES.get(n) or (None,))[0]
    e.place_extra = n in MAIN_EXTRA_COPIES
    e.n, e.floor = n, floor
    if n in COPY_PICK:   # engine hook (mis_explorer_engine.Explorer.force_cf): a column filter every request carries
        _src, col, op, v = COPY_PICK[n]
        e.force_cf = [{"col": col, "op": op, "v1": v}]
    return e


def _copy_engine(n, floor):
    sfx = f"c{n}" + ("-fl" if floor else "")
    side = ((GAP_COPIES.get(n) or (None, None))[1] or ("both" if n in COPY_PICK else COPY_SIDE.get(n))
            or ("main" if n in MAIN_EXTRA_COPIES else None))
    return _StkPlanCopy(
        key=f"stkdvc{n}" + ("f" if floor else ""), prefix=f"/api/v1/mis/stk-plan-div-{sfx}",
        name=COPY_NAMES.get(n, f"CURRENT MRST {n}") + (" (FLOOR)" if floor else ""), read=stmj._read, connect=stmj._connect,
        meta=_meta_fn(floor, side),
        source=(lambda ready, keys=None, _x=COPY_EXCL_DIV.get(n, ()): _source(ready, keys, _x)),
        source_label=f"{stmj.SRC_VIEW} (via {stmj.T_DATA})" + (f" + {SP_VIEW}" if floor else "")
                     + (f" - without division {', '.join(COPY_EXCL_DIV[n])}" if COPY_EXCL_DIV.get(n) else ""),
        levels=stk.LEVELS, presets=stk.PRESETS, cfg_table=f"{SCH}.STKPLN_DIV_C{n}_CONFIG", default_cols=default_cols(None, side),
        tile_sql=stmj.TILE_SQL, grain=["ST_CD", "MAJ_CAT"],
        first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat")],
        search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "FL", "SSN", "SEG", "REG"], rank_sql="SUM(S_MTD__SALE_V)", sort_re=r"^SD_S_MTD$",
        level_extras={"ST": [("OLD_NEW", "ST\nSTATUS"), ("SEG", "SEG")]},
        file_stem="".join(ch if ch.isalnum() else "_" for ch in COPY_NAMES.get(n, f"CURRENT MRST {n}")).replace("___", "_"), rebuild=None, link_source=False)


COPIES = {n: (_copy(n, False), _copy(n, True)) for n in COPY_NS}
routers_copies = [e.router for pair in COPIES.values() for e in pair]
