"""DFS saved MIS reports as MIS explorers (18-Nov-2026, user: "new view added in DFS - V2RETAIL.SILVER.VW_MIS_DAY_WISE_RXL_SUMMARY -
in V2Pulse; think before develop").

DFS publishes every saved MIS report as a SILVER view anchored on the PREVIOUS MONTH-END (read today, its "TD" is the
last day of last month). V2RETAIL.PULSE.SP_REFRESH_DFS_RPT (Snowflake) takes the view's own SQL, puts the newest day with
all-store sale + stock loaded in place of that anchor - as DFS's /dated-sql and the ST-MJ Explorer do - and stores it as
PULSE.<table>; TASK_REFRESH_DFS_RPTS runs it every 20 min 05:00-14:40 IST, building only on a new day (or a DFS re-save
before 07:30). Log: PULSE.DFS_RPT_EXP_META. A report DFS changes (new columns) shows here at the next build, columns
read off the table.

THE NUMBERS ARE DFS'S OWN (the view's SQL), at the report's own grain. Add a report: one entry in REPORTS + one CALL in
the task. Page: /mis/dfs-explorer?rpt=<slug>; API /api/v1/mis/dfs-x/<slug>.

14-Dec-2026: dt-day-wise-rxl-summary (SILVER.VW_DT_DAY_WISE_RXL_SUMMARY) is stored by V2Pulse itself - see mis_dt_rxl.py.
"""
import collections
import re
import threading
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
META_T = f"{SCH}.DFS_RPT_EXP_META"
_read, _connect = make_reader("mis-dfs-rpt")

# 18-Nov-2026 (user: "like we did in Day Wise Trend Explorer"): the same time hierarchy - Year (FY) > Quarter > Month >
# Week > Day, Festival / Season from the admin's calendar (PULSE.VW_DT_TREND_CAL, shared with Day Wise Trend) - worked
# out at query time from each row's day (AS_OF_DT), with the same labels as Day Wise Trend
TIME_LEVELS = [("FY", "Year (FY)", "FY_LBL", None), ("QTR", "Quarter", "QTR_LBL", None), ("MON", "Month", "MON_LBL", "MON_NM"),
               ("WK", "Week", "WK_LBL", "WK_NM"), ("DAY", "Day", "DAY_LBL", "DAY_NM"), ("FEST", "Festival", "FESTIVAL", None),
               ("FEST_YR", "Festival × year", "FEST_YR", None), ("SSN_W", "Season", "SEASON", None), ("SSN_YR", "Season × year", "SEASON_YR", None)]
TIME_COLS = ["DAY_LBL", "DAY_NM", "WK_LBL", "WK_NM", "MON_LBL", "MON_NM", "QTR_LBL", "FY_LBL", "FESTIVAL", "FEST_YR", "SEASON", "SEASON_YR",
             "WK_SHORT", "ZONE_RETAIL", "OLD_NEW", "CLUSTER", "D_PUJA", "ST_STATS"]
STORE_MASTER = "V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER"
DIM_STORE = "V2RETAIL.AKS_SILVER.SLV_DIM_STORE"
V_CAL = f"{SCH}.VW_DT_TREND_CAL"
_Y = "IFF(MONTH(t.AS_OF_DT) >= 4, YEAR(t.AS_OF_DT), YEAR(t.AS_OF_DT) - 1)"
_FS = f"DATE_FROM_PARTS({_Y}, 4, 1)"
TIME_SQL = (f"TO_CHAR(t.AS_OF_DT, 'YYYY-MM-DD') AS DAY_LBL, TO_CHAR(t.AS_OF_DT, 'DY') AS DAY_NM, "
            f"'FY' || {_Y} || '-' || RIGHT(TO_CHAR({_Y} + 1), 2) || ' W' || LPAD(TO_CHAR(1 + FLOOR((DATEDIFF(day, {_FS}, t.AS_OF_DT) + DAYOFWEEKISO({_FS}) - 1) / 7)), 2, '0') AS WK_LBL, "
            f"TO_CHAR(GREATEST({_FS}, DATEADD(day, 1 - DAYOFWEEKISO(t.AS_OF_DT), t.AS_OF_DT)), 'DD Mon') || ' - ' || "
            f"TO_CHAR(LEAST(DATEADD(day, -1, DATEADD(year, 1, {_FS})), DATEADD(day, 7 - DAYOFWEEKISO(t.AS_OF_DT), t.AS_OF_DT)), 'DD Mon') AS WK_NM, "
            f"TO_CHAR(t.AS_OF_DT, 'YYYY-MM') AS MON_LBL, TO_CHAR(t.AS_OF_DT, 'Mon YYYY') AS MON_NM, "
            f"'FY' || {_Y} || '-' || RIGHT(TO_CHAR({_Y} + 1), 2) || ' Q' || TO_CHAR(FLOOR(MOD(MONTH(t.AS_OF_DT) + 8, 12) / 3) + 1) AS QTR_LBL, "
            f"'FY ' || {_Y} || '-' || RIGHT(TO_CHAR({_Y} + 1), 2) AS FY_LBL, c.FESTIVAL, c.FEST_YR, c.SEASON, c.SEASON_YR, "
            f"'WK-' || TO_CHAR(1 + FLOOR((DATEDIFF(day, {_FS}, t.AS_OF_DT) + DAYOFWEEKISO({_FS}) - 1) / 7)) AS WK_SHORT")
# 14-Dec-2026: a report that carries its own store columns (DT Day Wise RXL Summary) takes the time columns alone
TIME_ONLY_COLS, TIME_ONLY_SQL = TIME_COLS[:13], TIME_SQL
TIME_SQL = (TIME_SQL + ", "
            f"sm.ZONE_RETAIL, sm.OLD_NEW, ds.CLUSTER, ds.D_PUJA, "
            # the format's row 13: =IF((date + 1) - ACT OP-DT <= 60, "INC", ST-STATS)
            f"IFF(DATEDIFF(day, t.ST_OP_DT, t.AS_OF_DT) + 1 <= 60, 'INC', sm.OLD_NEW) AS ST_STATS")
STORE_JOIN = (f" LEFT JOIN (SELECT TRIM(ST_CD) AS SM_K, ZONE_RETAIL, OLD_NEW FROM {STORE_MASTER}"
              f" QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1) sm ON sm.SM_K = TRIM(t.ST_CD)"
              f" LEFT JOIN (SELECT TRIM(ST_CD) AS DS_K, CLUSTER, D_PUJA FROM {DIM_STORE}"
              f" QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1) ds ON ds.DS_K = TRIM(t.ST_CD)")
STORE_LV = [("ZONE_R", "Zone (retail)", "ZONE_RETAIL", None), ("CLUSTER", "Cluster", "CLUSTER", None),
            ("ST_STATS", "Store status (old / new / INC)", "ST_STATS", None), ("DPUJA", "Durga Puja", "D_PUJA", None),
            ("ZONE", "Zone", "ZONE", None), ("REG", "Region", "REG", None), ("AREA", "Area", "AREA", None),
            ("STATE", "State", "STATE", None), ("ST", "Store", "ST_CD", "ST_NM"), ("ST_STAT", "Store status", "ST_STAT", None),
            ("ST_TYP", "Store type", "ST_TYP", None)]
REPORTS = collections.OrderedDict([
    ("day-wise-rxl-summary", dict(
        view="V2RETAIL.SILVER.VW_MIS_DAY_WISE_RXL_SUMMARY", table="DWRXL_EXP", title="Day Wise RXL Summary",
        # 18-Nov-2026 (user: "the vertical Date column is not there"): kept day by day - Date is the first row level
        grain=["DAY_LBL", "ST_CD"], levels=TIME_LEVELS + STORE_LV, path=["DAY", "ZONE_R", "REG", "ST"], timed=True, detail_levels=[],
        # 18-Nov-2026: the user's Excel format DAY-WISE-RXL-TD-MTD-SALES-SUMMARY - its store columns in its order
        first_dims=[("ST_NM", "ST-NM"), ("ST_CD", "ST-CD"), ("ST_OP_DT", "ACT OP-DT"), ("STATE", "STATE-NM"), ("D_PUJA", "DURGA PUJA"),
                    ("ACT_ST_AREA", "AREA NEW"), ("ZONE_RETAIL", "ZONE"), ("REG", "REG"), ("CLUSTER", "CLUSTER"), ("OLD_NEW", "ST-STATS TD"),
                    ("ST_STATS", "ST-STATS"), ("WK_SHORT", "DAY WEEK"), ("MON_LBL", "MTH"), ("DAY_LBL", "DATE")],
        # 19-Nov-2026 (user: "in month we grouped zone, region, opening date, old/new - now not showing"): rows grouped by
        # store (the Period box: store x month...) carry the store's own columns too - one value per store (MAX)
        level_extras={"ST": [("ST_OP_DT", "ACT OP-DT"), ("STATE", "STATE-NM"), ("D_PUJA", "DURGA PUJA"), ("ACT_ST_AREA", "AREA NEW"), ("ZONE_RETAIL", "ZONE"), ("REG", "REG"), ("CLUSTER", "CLUSTER"), ("OLD_NEW", "ST-STATS TD"), ("ST_STATS", "ST-STATS")]},
        default=["F_LYSP_V", "F_INC_BGT", "F_BGT_V", "F_SALE", "F_GM", "F_LYSP_GM", "F_BGT_PSF", "F_ACT_PSF", "F_LYSP_PSF", "F_ACT_GP_PSF",
                 "F_LYSP_GP_PSF", "F_STR", "F_FILL", "F_BGT_STK_PSF", "F_ACT_STK_PSF", "F_BGT_STK", "F_ACT_STK", "F_GR_SALE", "F_GR_GP",
                 "F_ACH_INT", "F_ACH_REV", "F_GM_P", "F_LYSP_GM_P"],
        src="DFS › MIS Reports › DAY-WISE-RXL-SUMMARY (SILVER.VW_MIS_DAY_WISE_RXL_SUMMARY)",
        note="DFS's saved MIS report DAY-WISE-RXL-SUMMARY, one row per store (stores only), re-dated to the newest day with "
             "all-store sale and stock loaded (DFS's view itself reads the last day of the previous month). TD = that day; "
             "LYSP = DFS's last-year same day (LYSP master); RXL = the day's RXL sale; Display = Plan Store Live display of the "
             "month. KPIs on each row's / group's own totals: GM %, growth vs LYSP, RXL achievement (sale / RXL), PSF on the "
             "actual store area. Kept day by day (Date = the day): sale, GM, LYSP and RXL add up over the days shown; stock, "
             "display and store area are snapshots, so over several days they show the average per day. A new day is added "
             "automatically each morning when it is loaded.",
        algo="FORMAT (DAY-WISE-RXL-TD-MTD-SALES-SUMMARY): LYSP VAL = R_TD__LYSP_SALE_V; INC BGT = BGT VAL = X_TD__RXL_SALE_V (RXL); "
             "SALE ACT = S_TD__SALE_V; GM = S_TD__GM_V; LYSP GM = R_TD__LYSP_GM_VAL; BGT / ACT / LYSP PSF = BGT / SALE / LYSP VAL per sq ft "
             "(ACT_ST_AREA); ACT / LYSP GP-PSF = GM / LYSP GM per sq ft; STR = ACT STK value / (SALE - GM); FILL RATE % = stock Q / BGT STK; "
             "BGT STK = Plan Store Live display (L_<month>__DISPLAY, pcs); ACT STK = 0001 stock value (K_0001__STOCK_V - the format's values "
             "match the value); BGT STK PSF = display pcs per sq ft, ACT STK PSF = stock value per sq ft (as the format); TD-SALE LYSP GR % = SALE / LYSP - 1; TD-GP LYSP GR % = "
             "ACT GP-PSF / LYSP GP-PSF - 1; TD-SALE ACH% INT / REV = SALE / BGT; TD-GM % = GM / SALE; LYSP TD-GM % = LYSP GM / LYSP VAL. "
             "ST-STATS = INC when the store opened 60 days or less before the date, else OLD / NEW; DAY WEEK = FY week (Monday weeks from 1-Apr). "
             "Totals and groups work every ratio out on their own totals (the format's rows 10-12). Not in V2Pulse data: ZM / CM / RM names, "
             "LYSM area 2025 (LYSP PSF uses today's area), the Z5-R13 region names, a separate INC budget.")),
])
# 14-Dec-2026 (user: "under mis workspace add this report V2RETAIL.SILVER.VW_DT_DAY_WISE_RXL_SUMMARY"): DFS's Day Wise Trend
# report, already in the workbook's columns (TD + MTD, lakhs) and dated by itself - stored by V2Pulse (mis_dt_rxl.py), not
# by SP_REFRESH_DFS_RPT; it has its own store hierarchy, catalogue and build
from . import mis_dt_rxl as _dt  # noqa: E402
REPORTS["dt-day-wise-rxl-summary"] = dict(
    view=_dt.VIEW, table=_dt.TGT, title="Day Wise RXL Summary (DT)",
    grain=["DAY_LBL", "ST_CD"], levels=TIME_LEVELS + _dt.STORE_LV, path=["DAY", "TERR", "ZONE", "ST"], timed=True, detail_levels=[],
    first_dims=_dt.FIRST_DIMS, level_extras=_dt.LEVEL_EXTRAS, default=_dt.DEFAULT, src=_dt.SRC, note=_dt.NOTE, algo=_dt.ALGO,
    own_store=True, catalogue=_dt.catalogue, tile_sql=_dt.TILE_SQL, rank_sql="SUM(SALE_V)", sort_re=r"^F_SALE$",
    rebuild=lambda ctx: ({"queued": True, "message": "Rebuild started - about a minute (the report is read again from DFS's view and stored)."}
                         if _dt.start(f"{getattr(ctx, 'emp_code', '')} (Rebuild)") else
                         {"queued": False, "message": "A rebuild is already running - it shows here when it is done."}))


def _lab(c):
    m = re.match(r"^([SKRXLD])_([A-Z0-9]+)__(.+)$", c)
    if c == "ACT_ST_AREA":
        return "Store area (sq ft)", "Store"
    if not m:
        return c.replace("_", " ").title(), "Other"
    p, w, meas = m.groups()
    mon = ""
    if p in ("L", "D") and re.match(r"^\d{6}$", w):
        mon = f" {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(w[4:]) - 1]} {w[:4]}"
    nice = meas.replace("STOCK_", "STK ").replace("SALE_", "SALE ").replace("_VAL", " V").replace("_", " ").strip()
    if p == "S":
        return f"{w} {nice}", "Sale"
    if p == "K":
        return f"{w} {nice}", "Stock"
    if p == "R":
        return f"{w} {nice}", "Day ref (LYSP)"
    if p == "X":
        return f"{w} {nice}", "RXL"
    if p == "L":
        return f"{nice}{mon}", "Plan Store Live"
    return f"{nice}{mon}", "Disp vs Sale"


def _catalogue(cols):
    have, groups = set(cols), collections.OrderedDict()
    num = [c for c in cols if re.match(r"^[SKRXLD]_[A-Z0-9]+__", c) or c == "ACT_ST_AREA"]
    days = "COUNT(DISTINCT AS_OF_DT)" if "AS_OF_DT" in have else "1"
    for c in num:
        lab, g = _lab(c)
        fmt = "q" if c.endswith(("_Q", "DISPLAY")) or c == "ACT_ST_AREA" else "v"
        # a snapshot (stock, display, store area) does not add up over days: over several days it is the average per day
        snap = c.startswith(("K_", "L_", "D_")) or c == "ACT_ST_AREA"
        groups.setdefault(g, []).append({"id": c, "label": lab + (" (avg/day)" if snap and days != "1" else ""), "fmt": fmt,
                                         "sql": f"SUM({c}) / NULLIF({days}, 0)" if snap and days != "1" else f"SUM({c})"})
    kpi = []

    def k(i, lab, fmt, sql, need):
        if all(n in have for n in need):
            kpi.append({"id": i, "label": lab, "fmt": fmt, "sql": sql})
    k("X__GM_PCT", "TD GM %", "p", "SUM(S_TD__GM_V) / NULLIF(SUM(S_TD__SALE_V), 0) * 100", ["S_TD__GM_V", "S_TD__SALE_V"])
    k("X__LYSP_GM_PCT", "LYSP GM %", "p", "SUM(R_TD__LYSP_GM_VAL) / NULLIF(SUM(R_TD__LYSP_SALE_V), 0) * 100", ["R_TD__LYSP_GM_VAL", "R_TD__LYSP_SALE_V"])
    k("X__GR_LYSP", "Growth % vs LYSP", "p", "(SUM(S_TD__SALE_V) / NULLIF(SUM(R_TD__LYSP_SALE_V), 0) - 1) * 100", ["S_TD__SALE_V", "R_TD__LYSP_SALE_V"])
    k("X__RXL_ACH", "RXL ach %", "p", "SUM(S_TD__SALE_V) / NULLIF(SUM(X_TD__RXL_SALE_V), 0) * 100", ["S_TD__SALE_V", "X_TD__RXL_SALE_V"])
    k("X__RXL_GAP", "RXL gap V (sale - RXL)", "v", "COALESCE(SUM(S_TD__SALE_V), 0) - COALESCE(SUM(X_TD__RXL_SALE_V), 0)", ["S_TD__SALE_V", "X_TD__RXL_SALE_V"])
    k("X__SALE_PSF", "TD sale PSF", "x", "SUM(IFF(ACT_ST_AREA > 0, S_TD__SALE_V, NULL)) / NULLIF(SUM(IFF(ACT_ST_AREA > 0, ACT_ST_AREA, NULL)), 0)", ["S_TD__SALE_V", "ACT_ST_AREA"])
    k("X__GP_PSF", "TD GP PSF", "x", "SUM(IFF(ACT_ST_AREA > 0, S_TD__GM_V, NULL)) / NULLIF(SUM(IFF(ACT_ST_AREA > 0, ACT_ST_AREA, NULL)), 0)", ["S_TD__GM_V", "ACT_ST_AREA"])
    k("X__STK_PSF", "Stock V PSF", "x", "SUM(IFF(ACT_ST_AREA > 0, K_0001__STOCK_V, NULL)) / NULLIF(SUM(IFF(ACT_ST_AREA > 0, ACT_ST_AREA, NULL)), 0)", ["K_0001__STOCK_V", "ACT_ST_AREA"])
    k("X__STORES", "Stores", "q", "COUNT(DISTINCT ST_CD)", ["ST_CD"])
    k("X__DAYS", "Days", "q", "COUNT(DISTINCT AS_OF_DT)", ["AS_OF_DT"])
    # THE EXCEL FORMAT (DAY-WISE-RXL-TD-MTD-SALES-SUMMARY): row 5 = the raw column, row 13 = the algorithm. Values in rupees
    # (the page's Lakh / Cr switch shows them as the format does); PSF per sq ft per day on the actual store area; every
    # ratio worked out on the row's / group's own totals (as the format's rows 10-12 do with SUMIFS)
    disp = sorted([c for c in cols if re.match(r"^L_\d{6}__DISPLAY$", c)])
    dc = disp[-1] if disp else None
    if {"S_TD__SALE_V", "S_TD__GM_V", "R_TD__LYSP_SALE_V", "R_TD__LYSP_GM_VAL", "X_TD__RXL_SALE_V", "ACT_ST_AREA"} <= have:
        A = "NULLIF(SUM(IFF(ACT_ST_AREA > 0, ACT_ST_AREA, NULL)), 0)"

        def nA(c):
            return f"SUM(IFF(ACT_ST_AREA > 0, {c}, NULL))"
        f = [("F_LYSP_V", "LYSP VAL", "v", "SUM(R_TD__LYSP_SALE_V)"),
             ("F_INC_BGT", "INC BGT", "v", "SUM(X_TD__RXL_SALE_V)"),
             ("F_BGT_V", "BGT VAL", "v", "SUM(X_TD__RXL_SALE_V)"),
             ("F_SALE", "SALE ACT", "v", "SUM(S_TD__SALE_V)"),
             ("F_GM", "GM", "v", "SUM(S_TD__GM_V)"),
             ("F_LYSP_GM", "LYSP GM", "v", "SUM(R_TD__LYSP_GM_VAL)"),
             ("F_BGT_PSF", "BGT PSF", "x", f"{nA('X_TD__RXL_SALE_V')} / {A}"),
             ("F_ACT_PSF", "ACT PSF", "x", f"{nA('S_TD__SALE_V')} / {A}"),
             ("F_LYSP_PSF", "LYSP PSF", "x", f"{nA('R_TD__LYSP_SALE_V')} / {A}"),
             ("F_ACT_GP_PSF", "ACT GP-PSF", "x", f"{nA('S_TD__GM_V')} / {A}"),
             ("F_LYSP_GP_PSF", "LYSP GP-PSF", "x", f"{nA('R_TD__LYSP_GM_VAL')} / {A}"),
             ("F_GR_SALE", "TD-SALE LYSP GR %", "p", "(SUM(S_TD__SALE_V) / NULLIF(SUM(R_TD__LYSP_SALE_V), 0) - 1) * 100"),
             ("F_GR_GP", "TD-GP LYSP GR %", "p", f"({nA('S_TD__GM_V')} / NULLIF({nA('R_TD__LYSP_GM_VAL')}, 0) - 1) * 100"),
             ("F_ACH_INT", "TD-SALE ACH% INT", "p", "SUM(S_TD__SALE_V) / NULLIF(SUM(X_TD__RXL_SALE_V), 0) * 100"),
             ("F_ACH_REV", "TD-SALE ACH% REV", "p", "SUM(S_TD__SALE_V) / NULLIF(SUM(X_TD__RXL_SALE_V), 0) * 100"),
             ("F_GM_P", "TD-GM %", "p", "SUM(S_TD__GM_V) / NULLIF(SUM(S_TD__SALE_V), 0) * 100"),
             ("F_LYSP_GM_P", "LYSP TD-GM %", "p", "SUM(R_TD__LYSP_GM_VAL) / NULLIF(SUM(R_TD__LYSP_SALE_V), 0) * 100")]
        if "K_0001__STOCK_V" in have:
            f.insert(11, ("F_STR", "STR", "x", "SUM(K_0001__STOCK_V) / NULLIF(SUM(S_TD__SALE_V) - SUM(S_TD__GM_V), 0)"))
            f.insert(12, ("F_ACT_STK", "ACT STK", "v", f"SUM(K_0001__STOCK_V) / NULLIF({days}, 0)"))
        if dc and "K_0001__STOCK_Q" in have:
            f += [("F_FILL", "FILL RATE % (pcs)", "p", f"SUM(K_0001__STOCK_Q) / NULLIF(SUM({dc}), 0) * 100"),
                  ("F_BGT_STK_PSF", "BGT STK PSF (pcs)", "x", f"{nA(dc)} / {A}"),
                  ("F_ACT_STK_PSF", "ACT STK PSF", "x", f"{nA('K_0001__STOCK_V')} / {A}"),
                  ("F_BGT_STK", "BGT STK (pcs)", "q", f"SUM({dc}) / NULLIF({days}, 0)")]
        # the format's order (its columns W..AS), whatever was added above
        want = ["F_LYSP_V", "F_INC_BGT", "F_BGT_V", "F_SALE", "F_GM", "F_LYSP_GM", "F_BGT_PSF", "F_ACT_PSF", "F_LYSP_PSF", "F_ACT_GP_PSF",
                "F_LYSP_GP_PSF", "F_STR", "F_FILL", "F_BGT_STK_PSF", "F_ACT_STK_PSF", "F_BGT_STK", "F_ACT_STK", "F_GR_SALE", "F_GR_GP",
                "F_ACH_INT", "F_ACH_REV", "F_GM_P", "F_LYSP_GM_P"]
        f.sort(key=lambda x: want.index(x[0]) if x[0] in want else 99)
        groups["DAY-WISE-RXL TD (Excel format)"] = [{"id": i, "label": l, "fmt": fm, "sql": q} for i, l, fm, q in f]
    out = []
    order = ["DAY-WISE-RXL TD (Excel format)", "Sale", "Day ref (LYSP)", "RXL", "Stock", "Plan Store Live", "Disp vs Sale", "Store", "Other"]
    for g in order:
        if g in groups:
            out.append({"group": g, "cols": groups[g]})
    if kpi:
        out.append({"group": "KPIs (worked out on the totals)", "cols": kpi})
    return {"groups": out, "byId": {c["id"]: c for g in out for c in g["cols"]}, "cols": list(cols)}


_MC = {}
_ML = threading.Lock()


def _make(slug, spec):
    table = f"{SCH}.{spec['table']}"
    levels = collections.OrderedDict((k, (lab, col, lc)) for k, lab, col, lc in spec["levels"])

    def meta(refresh=False):
        with _ML:
            c = _MC.get(slug)
            if c and not refresh and time.time() - c["at"] < 120:
                return c["val"]
            _n, rows = _read(f"SELECT BUILD_ID, TO_VARCHAR(AS_OF), STATUS, TO_VARCHAR(STARTED_AT), TO_VARCHAR(FINISHED_AT), ROWS_N,"
                             f" SECONDS, ERROR, REQUESTED_BY FROM {META_T} WHERE TGT = %s ORDER BY BUILD_ID DESC LIMIT 40",
                             [spec["table"]])
            hist = [{"build_id": r[0], "as_of": r[1], "status": r[2], "started_at": r[3], "finished_at": r[4], "rows": r[5],
                     "seconds": r[6], "error": r[7], "requested_by": r[8]} for r in rows]
            # the newest DAY (a back-fill builds older days later), with the newest build's id (caches turn over on any build)
            oks = [h for h in hist if h["status"] == "OK"]
            ready = dict(max(oks, key=lambda h: str(h["as_of"])), build_id=max(h["build_id"] for h in oks)) if oks else None
            cat = None
            if ready:
                _n, crow = _read("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE'"
                                 " AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION", [spec["table"]])
                cat = spec.get("catalogue", _catalogue)([x[0] for x in crow])
                if spec.get("timed"):
                    cat["cols"] = cat["cols"] + (TIME_ONLY_COLS if spec.get("own_store") else TIME_COLS)
            val = {"ready": ready, "latest": hist[0] if hist else None, "history": hist, "cat": cat,
                   "notices": [spec["note"]] + ([spec["algo"]] if spec.get("algo") else []) + ["Source: " + spec["src"] + "."]}
            _MC[slug] = {"at": time.time(), "val": val}
            return val

    def rebuild(ctx):
        by = f"{getattr(ctx, 'emp_code', '')} (Rebuild)"

        def go():
            conn = _connect(compute=True)
            try:
                conn.cursor().execute("CALL V2RETAIL.PULSE.SP_REFRESH_DFS_RPT(%s, %s, TRUE, %s, NULL)", (spec["view"], spec["table"], by))
            except Exception:   # noqa: BLE001 - logged in DFS_RPT_EXP_META by the procedure
                pass
            finally:
                conn.close()
                _MC.pop(slug, None)
        threading.Thread(target=go, daemon=True).start()
        return {"queued": True, "message": "Rebuild started - about a minute (the report is re-dated and stored again)."}

    tile_sql = spec.get("tile_sql") or {"T_SALE": "SUM(S_TD__SALE_V)", "T_RXL": "SUM(X_TD__RXL_SALE_V)", "T_LYSP": "SUM(R_TD__LYSP_SALE_V)"}
    if spec.get("own_store"):   # the report's own store columns: the time columns alone
        src = (lambda ready: f"(SELECT t.*, {TIME_ONLY_SQL} FROM {table} t LEFT JOIN {V_CAL} c ON c.CAL_DATE = t.AS_OF_DT)")
    elif spec.get("timed"):
        src = (lambda ready: f"(SELECT t.*, {TIME_SQL} FROM {table} t LEFT JOIN {V_CAL} c ON c.CAL_DATE = t.AS_OF_DT{STORE_JOIN})")
    else:
        src = (lambda ready: table)
    return Explorer(
        key="dfsx-" + slug, prefix=f"/api/v1/mis/dfs-x/{slug}", name=spec["title"], read=_read, connect=_connect,
        meta=meta, source=src, source_label=spec["src"], levels=levels,
        presets={"store": spec["path"], "product": spec["path"]}, cfg_table=f"{SCH}.DFS_X_CFG_" + spec["table"],
        default_cols=spec["default"], tile_sql=tile_sql, grain=spec["grain"], first_dims=spec["first_dims"],
        search=[k for k in levels if k not in ("FY", "QTR", "FEST_YR", "SSN_YR")], rank_sql=spec.get("rank_sql", "SUM(S_TD__SALE_V)"),
        sort_re=spec.get("sort_re", r"^S_TD__SALE_V$"), file_stem=slug.upper().replace("-", "_"), rebuild=spec.get("rebuild") or rebuild, unique_grain=True, rollup=True,
        detail_levels=spec.get("detail_levels"), level_extras=spec.get("level_extras"))


EXPLORERS = {slug: _make(slug, spec) for slug, spec in REPORTS.items()}
# 14-Dec-2026: the DT report opens in its template's layout (headings, column groups, frozen columns, heading colours)
_dt_cfg = EXPLORERS["dt-day-wise-rxl-summary"].config
EXPLORERS["dt-day-wise-rxl-summary"].config = lambda refresh=False: _dt.default_config(_dt_cfg(refresh))


def forget(slug):
    """Drop a report's cached meta (a build finished: the page sees it at once)."""
    _MC.pop(slug, None)


def routers():
    return [e.router for e in EXPLORERS.values()]
