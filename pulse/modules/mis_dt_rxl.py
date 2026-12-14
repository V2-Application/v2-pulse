"""DAY WISE RXL SUMMARY (DT) for the MIS workspace (14-Dec-2026, user: "under mis workspace add this report
V2RETAIL.SILVER.VW_DT_DAY_WISE_RXL_SUMMARY").

The view (written by ml-engine sf_day_rxl.py, DFS "Day Wise Trend Reports") is the user's workbook
DAY-WISE-RXL-TD-MTD-SALES-SUMMARY already worked out: one row per store per day of the month of the latest loaded sale
day (days after it carry the RXL budget, sale 0), TD columns of the day + MTD / YTD columns of the store (the same on
every day row of the store), VALUES IN LAKHS. It reads BRONZE live - 6-9 s a query on X-Small - so it is stored:

  PULSE.DTRXL_EXP = the view's columns + AS_OF_DT (= DT, for the shared time hierarchy) + REPORT_DT (the view's latest
  loaded sale day) + N_DAYS (its day of month). A build replaces the rows of the view's month and keeps earlier months,
  so the table grows a month at a time. Log: PULSE.DFS_RPT_EXP_META (TGT = DTRXL_EXP), as the DFS report explorers.

The worker job dtrxl_build (every 20 min, 05:00-15:00 IST) builds when the newest sale day is newer than the stored one
or the sale / stock tables were reloaded after the last build. The page: /mis/dfs-explorer?rpt=dt-day-wise-rxl-summary.
"""
import collections
import re
import threading
import time
from datetime import datetime, timedelta, timezone

from .mis_explorer_engine import make_reader

SCH = "V2RETAIL.PULSE"
VIEW = "V2RETAIL.SILVER.VW_DT_DAY_WISE_RXL_SUMMARY"
TGT = "DTRXL_EXP"
TABLE = f"{SCH}.{TGT}"
META_T = f"{SCH}.DFS_RPT_EXP_META"
SALE_T, STOCK_T = "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE", "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK"
IST = timezone(timedelta(hours=5, minutes=30))
TODAY_IST = "CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', CURRENT_TIMESTAMP())::DATE"
# the view's own "latest loaded sale day" (its CTE p.R)
REPORT_DT_SQL = f"(SELECT MAX(DT) FROM {SALE_T} WHERE DT <= {TODAY_IST})::DATE"
_read, _connect = make_reader("mis-dt-rxl")
_thread = {"t": None}

L = 100000   # the view is in lakhs; the page shows rupees (its Lakh / Cr switch shows them as the workbook does)


# ── the catalogue: the workbook's columns, every ratio worked out on the row's / group's own totals ──
def _area(c):
    """per sq ft per day on the store area (stores without an area left out, as the view's DIV0)"""
    return f"SUM(IFF(AREA > 0, {c}, 0)) * {L} / NULLIF(SUM(IFF(AREA > 0, AREA, NULL)), 0)"


def _wavg(c):
    """a store-level PSF averaged over the group on the store areas (one store: its own value)"""
    return f"SUM(IFF(AREA > 0, {c} * AREA, 0)) / NULLIF(SUM(IFF(AREA > 0, AREA, NULL)), 0)"


def _mtd(c):
    """an MTD / YTD column is the store's, repeated on every day row of its month: summed once per store"""
    return f"SUM({c}) / NULLIF(COUNT(DISTINCT DT), 0) * COUNT(DISTINCT MTH) * {L}"


def _pct(a, b):
    return f"SUM({a}) / NULLIF(SUM({b}), 0) * 100"


_LOADED = "COUNT(DISTINCT IFF(DT <= REPORT_DT, DT, NULL))"
TD = [   # the workbook's TD block (columns X..AW), in its order
    ("F_LYSP_V", "LYSP VAL", "v", f"SUM(LYSP_V) * {L}"),
    ("F_INC_BGT", "INC BGT", "v", f"SUM(INC_BGT) * {L}"),
    ("F_BGT_V", "BGT VAL", "v", f"SUM(BGT_V) * {L}"),
    ("F_SALE", "SALE ACT", "v", f"SUM(SALE_V) * {L}"),
    ("F_GM", "GM", "v", f"SUM(GM_V) * {L}"),
    ("F_LYSP_GM", "LYSP GM", "v", f"SUM(LYSP_GM) * {L}"),
    ("F_BGT_PSF", "BGT PSF", "x", _area("BGT_V")),
    ("F_ACT_PSF", "ACT PSF", "x", _area("SALE_V")),
    ("F_LYSP_PSF", "LYSP PSF", "x", _area("LYSP_V")),
    ("F_ACT_GP_PSF", "ACT GP-PSF", "x", _area("GM_V")),
    ("F_LYSP_GP_PSF", "LYSP GP-PSF", "x", _area("LYSP_GM")),
    ("F_STR", "STR", "x", "SUM(ACT_STK) / NULLIF(SUM(SALE_V) - SUM(GM_V), 0)"),
    ("F_FILL", "FILL RATE %", "p", "SUM(ACT_STK + STK_0006) / NULLIF(SUM(BGT_STK), 0) * 100"),
    ("F_BGT_STK_PSF", "BGT STK PSF", "x", _area("BGT_STK")),
    ("F_ACT_STK_PSF", "ACT STK PSF", "x", _area("(ACT_STK + STK_0006)")),
    ("F_BGT_STK", "BGT STK", "v", f"SUM(BGT_STK) / NULLIF(COUNT(DISTINCT DT), 0) * {L}"),
    ("F_ACT_STK", "ACT STK", "v", f"SUM(ACT_STK) / NULLIF({_LOADED}, 0) * {L}"),
    ("F_STK_0006", "0006-ACT STK", "v", f"SUM(STK_0006) / NULLIF({_LOADED}, 0) * {L}"),
    ("F_GR_SALE", "TD-SALE LYSP GR %", "p", "(SUM(SALE_V) / NULLIF(SUM(LYSP_V), 0) - 1) * 100"),
    ("F_GR_GP", "TD-GP LYSP GR %", "p", "(SUM(IFF(AREA > 0, GM_V, 0)) / NULLIF(SUM(IFF(AREA > 0, LYSP_GM, 0)), 0) - 1) * 100"),
    ("F_ACH_INT", "TD-SALE ACH% INT", "p", _pct("SALE_V", "INC_BGT")),
    ("F_ACH_REV", "TD-SALE ACH% REV", "p", _pct("SALE_V", "BGT_V")),
    ("F_GM_P", "TD-GM %", "p", _pct("GM_V", "SALE_V")),
    ("F_LYSP_GM_P", "LYSP TD-GM %", "p", _pct("LYSP_GM", "LYSP_V")),
]
MTD = [   # the workbook's MTD / YTD block (columns AX..BX), in its order
    ("M_INC_BGT", "INC BGT", "v", _mtd("M_INC_BGT")),
    ("M_BGT_V", "BGT VAL", "v", _mtd("M_BGT_V")),
    ("M_INC_BGT_TILL", "INC BGT-TILL-DT", "v", _mtd("M_INC_BGT_TILL")),
    ("M_BGT_TILL", "BGT TILL-DT", "v", _mtd("M_BGT_TILL")),
    ("M_INC_AVG_BGT", "INC AVG BGT", "v", _mtd("M_INC_AVG_BGT")),
    ("M_AVG_BGT", "AVG MTD BGT", "v", _mtd("M_AVG_BGT")),
    ("M_SALE", "MTD SALE", "v", _mtd("M_SALE")),
    ("YTD_SALE", "YTD SALE", "v", _mtd("YTD_SALE")),
    ("YTLM_SALE", "YTLM SALE", "v", _mtd("YTLM_SALE")),
    ("M_GM", "ACT MTD GM", "v", _mtd("M_GM")),
    ("YTD_GM", "YTD GM", "v", _mtd("YTD_GM")),
    ("YTLM_GM", "YTLM GM", "v", _mtd("YTLM_GM")),
    ("M_LYSP_GM", "LYSP GM", "v", _mtd("M_LYSP_GM")),
    ("M_PD_INT_BGT", "MTD PD INT-BGT", "v", _mtd("M_PD_INT_BGT")),
    ("M_PD_REV_BGT", "MTD PD REV-BGT", "v", _mtd("M_PD_REV_BGT")),
    ("M_ACT_AVG", "MTD ACT AVG", "v", _mtd("M_ACT_AVG")),
    ("M_GP_PSF", "MTD GP-PSF", "x", _wavg("M_GP_PSF")),
    ("M_LYSP_GP_PSF", "LYSP GP-PSF", "x", _wavg("M_LYSP_GP_PSF")),
    ("M_PD_BGT_PSF", "MTH PD-BGT PSF", "x", _wavg("M_PD_BGT_PSF")),
    ("M_PD_ACT_PSF", "MTH PD-ACT PSF", "x", _wavg("M_PD_ACT_PSF")),
    ("CO_MTD_ACT", "CO MTD ACT", "x", _wavg("CO_MTD_ACT")),
    ("M_ACH_INT_PD", "MTD INT-PD ACH %", "p", _pct("M_SALE", "M_INC_BGT_TILL")),
    ("M_ACH_REV_PD", "MTD REV-PD ACH %", "p", _pct("M_SALE", "M_BGT_TILL")),
    ("M_LYSP_SALE", "LYSP SALE", "v", _mtd("M_LYSP_SALE")),
    ("M_LYSP_GR", "LYSP MTD GR %", "p", "(SUM(M_SALE) / NULLIF(SUM(M_LYSP_SALE), 0) - 1) * 100"),
    ("M_GP_GR", "GP LYSP GR %", "p", "(SUM(IFF(AREA > 0, M_GM, 0)) / NULLIF(SUM(IFF(AREA > 0, M_LYSP_GM, 0)), 0) - 1) * 100"),
    ("M_GM_P", "GM %", "p", _pct("M_GM", "M_SALE")),
    ("M_LYSP_GM_P", "LYSP GM %", "p", _pct("M_LYSP_GM", "M_LYSP_SALE")),
    ("ACH_INC_MTD", "INC MTD", "p", _pct("M_SALE", "M_INC_BGT_TILL")),
    ("ACH_AUTO_MTD", "AUTO MTD", "p", _pct("M_SALE", "M_BGT_TILL")),
]
KPI = [
    ("X__STORES", "Stores", "q", "COUNT(DISTINCT ST_CD)"),
    ("X__DAYS", "Days", "q", "COUNT(DISTINCT DT)"),
    ("X__AREA", "Store area (sq ft)", "q", "SUM(AREA) / NULLIF(COUNT(DISTINCT DT), 0) * COUNT(DISTINCT MTH)"),
    ("X__RXL_TILL", "RXL till the report day", "v", f"SUM(IFF(DT <= REPORT_DT, BGT_V, 0)) * {L}"),
    ("X__ACH_TILL", "ACH% till the report day", "p", "SUM(SALE_V) / NULLIF(SUM(IFF(DT <= REPORT_DT, BGT_V, 0)), 0) * 100"),
]
DEFAULT = [c[0] for c in TD + MTD]
# every column a formula above reads
NEED = {"LYSP_V", "INC_BGT", "BGT_V", "SALE_V", "GM_V", "LYSP_GM", "AREA", "ACT_STK", "STK_0006", "BGT_STK", "DT", "MTH",
        "REPORT_DT", "M_INC_BGT", "M_BGT_V", "M_INC_BGT_TILL", "M_BGT_TILL", "M_INC_AVG_BGT", "M_AVG_BGT", "M_SALE", "YTD_SALE",
        "YTLM_SALE", "M_GM", "YTD_GM", "YTLM_GM", "M_LYSP_GM", "M_PD_INT_BGT", "M_PD_REV_BGT", "M_ACT_AVG", "M_GP_PSF",
        "M_LYSP_GP_PSF", "M_PD_BGT_PSF", "M_PD_ACT_PSF", "CO_MTD_ACT", "M_LYSP_SALE", "ST_CD"}


def catalogue(cols):
    have = set(cols)
    missing = sorted(NEED - have)
    if missing:   # the view dropped a column: say so instead of failing every query
        raise RuntimeError("DTRXL_EXP lacks " + ", ".join(missing) + " - rebuild after the view is fixed")
    groups = [("DAY-WISE-RXL TD (workbook format)", TD), ("MTD / YTD (workbook format)", MTD), ("KPIs", KPI)]
    out = [{"group": g, "cols": [{"id": i, "label": lab, "fmt": f, "sql": q} for i, lab, f, q in cs]} for g, cs in groups]
    return {"groups": out, "byId": {c["id"]: c for g in out for c in g["cols"]}, "cols": list(cols)}


TILE_SQL = {"T_SALE": f"SUM(SALE_V) * {L}", "T_RXL": f"SUM(IFF(DT <= REPORT_DT, BGT_V, 0)) * {L}", "T_LYSP": f"SUM(LYSP_V) * {L}"}

# store levels: the view's own hierarchy (HR store hierarchy: territory > zone > cluster > store)
STORE_LV = [("TERR", "Territory", "TERRITORY", "TERRITORY_HEAD"), ("ZONE", "Zone", "ZONE", "ZONAL_NAME"),
            ("CLUSTER", "Cluster", "CLUSTER", "CM_NAME"), ("ST", "Store", "ST_CD", "ST_NM"),
            ("ST_STATS", "Store status (old / new / INC)", "ST_STATS", None), ("STM", "ST-STATS MTD", "ST_STATS_MTD", None), ("STATE", "State", "STATE", None),
            ("DPUJA", "Durga Puja", "D_PUJA", None), ("HV", "HV status (MTD PSF band)", "HV_STAT", None),
            ("WS", "Working sheet", "WORKING_SHEET", None)]
# the template's columns A..W in its order (DAY-WISE-RXL-TD-MTD-SALES-SUMMARY-TEMPLATE.xlsx, sheet 01-DAY-WISE-TD-MTD-RXL)
FIRST_DIMS = [("ST_NM", "ST-NM"), ("ST_CD", "ST-CD"), ("ST_OP_DT", "ACT OP-DT"), ("STATE", "STATE-NM"), ("D_PUJA", "DURGA PUJA"),
              ("AREA_L", "AREA NEW"), ("AREA", "AREA NEW"), ("LY_AREA", "LYSM AREA 2025"), ("TERRITORY", "TERITORY"),
              ("TERRITORY_HEAD", "TERITORY HEAD"), ("ZONE", "ZONE"), ("ZONAL_NAME", "ZONAL NAME"), ("CLUSTER", "CLUSTER"),
              ("CM_NAME", "CM NAME"), ("ST_STATS_TD", "TD"), ("ST_STATS_MTD", "MTD"), ("ST_STATS", "ST-STATS"),
              ("DAY_WEEK", "DAY WEEK"), ("MON_LBL", "MTH"), ("TEMP_MIN", "MIN"), ("TEMP_MAX", "MAX"), ("DAY_LBL", "DATE"),
              ("WORKING_SHEET", "WORKING SHEET"), ("HV_STAT", "H-V STAT")]
LEVEL_EXTRAS = {"ST": [("ST_OP_DT", "ACT OP-DT"), ("STATE", "STATE-NM"), ("D_PUJA", "DURGA PUJA"), ("AREA", "AREA NEW"),
                       ("TERRITORY", "TERRITORY"), ("ZONE", "ZONE"), ("CLUSTER", "CLUSTER"), ("ST_STATS_TD", "ST-STATS TD"),
                       ("ST_STATS", "ST-STATS"), ("HV_STAT", "HV STAT")]}

NOTE = ("DFS's Day Wise Trend report DAY-WISE-RXL-SUMMARY (the workbook DAY-WISE-RXL-TD-MTD-SALES-SUMMARY), one row per store "
        "per day of the month of the latest loaded sale day; days after it carry the RXL budget with no sale yet. TD columns "
        "are the day's (they add up over the days shown; stock is the average per day). MTD / YTD columns are the store's as of "
        "the report day and the same on every day of the month - counted once per store. Every %, PSF and ratio is worked "
        "out on the row's / group's own totals. Each month is kept: the next month's builds add to it.")
ALGO = ("SOURCE COLUMNS (lakhs in the view, rupees here): LYSP VAL = LYSP_V, INC BGT = INC_BGT, BGT VAL = BGT_V (RXL), SALE ACT "
        "= SALE_V, GM = GM_V, LYSP GM = LYSP_GM; PSF = value / AREA per day; STR = ACT STK / (SALE - GM); FILL RATE = (0001 + 0006 "
        "stock) / BGT STK (Plan Store Live display); GR % = this year / LYSP - 1; ACH% INT = SALE / INC BGT, REV = SALE / BGT; "
        "MTD ACH% = MTD SALE / BGT TILL DATE; MTD GP-PSF and PER DAY PSF = the stores' own values weighted by their area; "
        "HV STAT = band of the store's average daily ACT PSF x 30 (VV < 500, V < 700, H < 1000, HH < 1500, else D).")
# ── THE TEMPLATE'S LOOK (14-Dec-2026, user: "this is the template i want layout as is with group, ungroup, headers") ──
# DAY-WISE-RXL-TD-MTD-SALES-SUMMARY-TEMPLATE.xlsx: header names (row 7 / merged row 6), the column order A..CB, the bands
# (ST-STATS over TD / MTD, TEMPERATURE over MIN / MAX, TD, MTD, ACH%), the Excel column groups ([+] / [-], folded as the
# workbook's outline level 1), the first columns frozen (the workbook freezes A..X), the yellow divider columns X / AW,
# light-blue headings with the workbook's green / yellow / red ones. Until a MIS admin saves their own layout.
D = lambda c: "_d_" + c   # noqa: E731
ORDER = ([D(c) for c, _l in FIRST_DIMS if c != "HV_STAT"] + [c[0] for c in TD]
         + [c[0] for c in MTD[:20]] + [D("HV_STAT")] + [c[0] for c in MTD[20:]] + [c[0] for c in KPI])
BANDS = [("ST-STATS", [D("ST_STATS_TD"), D("ST_STATS_MTD")]), ("TEMPERATURE", [D("TEMP_MIN"), D("TEMP_MAX")]),
         ("TD", [c[0] for c in TD]), ("MTD", [c[0] for c in MTD if c[0] not in ("ACH_INC_MTD", "ACH_AUTO_MTD")] + [D("HV_STAT")]),
         ("ACH%", ["ACH_INC_MTD", "ACH_AUTO_MTD"])]
# the workbook's grouped columns (outline level 1): B C D E G I..O Q..U W | AA AC AD AG AI AN AT | AY BB BC BE..BH BJ BK BN BU
OUTLINE = [D(c) for c in ("ST_CD", "ST_OP_DT", "STATE", "D_PUJA", "AREA", "TERRITORY", "TERRITORY_HEAD", "ZONE", "ZONAL_NAME",
                          "CLUSTER", "CM_NAME", "ST_STATS_TD", "ST_STATS", "DAY_WEEK", "MON_LBL", "TEMP_MIN", "TEMP_MAX",
                          "WORKING_SHEET")] + \
          ["F_BGT_V", "F_GM", "F_LYSP_GM", "F_LYSP_PSF", "F_LYSP_GP_PSF", "F_BGT_STK", "F_ACH_REV",
           "M_BGT_V", "M_INC_AVG_BGT", "M_AVG_BGT", "YTD_SALE", "YTLM_SALE", "M_GM", "YTD_GM", "M_LYSP_GM", "M_PD_INT_BGT",
           "M_GP_PSF", "M_ACH_REV_PD"]
FROZEN = [D(c) for c, _l in FIRST_DIMS if c != "HV_STAT"]
DIVIDERS = ["F_LYSP_V", "M_INC_BGT"]   # the workbook's thin yellow columns X and AW
_HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "wr": 1}
_HEAD_BG = {"#FFFF00": [D("D_PUJA"), D("ZONAL_NAME"), D("CM_NAME"), "F_LYSP_V"], "#FF0000": [D("LY_AREA")],
            "#92D050": ["F_SALE", "F_GR_SALE", "M_SALE", "M_LYSP_GR", "M_GP_GR"]}


def default_config(v):
    """The engine's config with the template's layout, names and heading colours filling what the admin has not saved."""
    labels = {D(c): lab for c, lab in FIRST_DIMS}
    labels.update({i: lab for i, lab, _f, _q in TD + MTD + KPI})
    lay = dict(v.get("layout") or {})
    if not v.get("updated_by") or not lay.get("order"):
        lay = dict({"order": ORDER, "groups": [{"name": n, "cols": c} for n, c in BANDS],
                    "frozen": {k: 1 for k in FROZEN}, "widths": {}}, **{k: x for k, x in lay.items() if x})
    if not lay.get("outline"):
        lay["outline"] = {k: 1 for k in OUTLINE}
    fm = {k: {"head": dict(_HEAD), "cell": {}} for k in ORDER}
    for bg, ks in _HEAD_BG.items():
        for k in ks:
            fm[k] = {"head": dict(_HEAD, bg=bg, fc="#FFFFFF" if bg == "#FF0000" else "#000000"), "cell": {}}
    fm.update(v.get("formats") or {})
    return dict(v, layout=lay, labels=dict(labels, **(v.get("labels") or {})), formats=fm)


SRC = "DFS › Day Wise Trend Reports › DAY_WISE_RXL_SUMMARY (SILVER.VW_DT_DAY_WISE_RXL_SUMMARY)"


# ── the build ──
def _cols(cur, table):
    """column -> its full type (NUMBER(38,10), VARCHAR(…), FLOAT, DATE); empty when the table is not there. DESC also sees
    the session's temporary table."""
    try:
        cur.execute(f"DESC TABLE {table}")
    except Exception:  # noqa: BLE001 - not there yet
        return collections.OrderedDict()
    return collections.OrderedDict((r[0], r[1]) for r in cur.fetchall())


def build(requested_by="schedule"):
    """Store the view's month in DTRXL_EXP (blocking, about a minute). Returns the log row's fields."""
    t0 = time.time()
    conn = _connect(compute=True)
    bid = None
    try:
        cur = conn.cursor()
        cur.execute(f"INSERT INTO {META_T} (TGT, SRC_VIEW, STATUS, REQUESTED_BY, STARTED_AT)"
                    f" SELECT %s, %s, 'BUILDING', %s, CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ",
                    (TGT, VIEW, requested_by))
        cur.execute(f"SELECT MAX(BUILD_ID) FROM {META_T} WHERE TGT = %s AND STATUS = 'BUILDING' AND REQUESTED_BY = %s",
                    (TGT, requested_by))
        bid = cur.fetchone()[0]
        # one statement reads the view and its report day together, into a session-only table
        cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {SCH}.DTRXL_STAGE AS SELECT v.*, v.DT AS AS_OF_DT, r.R AS REPORT_DT,"
                    f" DAY(r.R) AS N_DAYS FROM {VIEW} v CROSS JOIN (SELECT {REPORT_DT_SQL} AS R) r")
        cur.execute(f"SELECT COUNT(*), MAX(REPORT_DT), COUNT(DISTINCT MTH) FROM {SCH}.DTRXL_STAGE")
        n, as_of, months = cur.fetchone()
        if not n or as_of is None or months != 1:
            raise RuntimeError(f"the view gave {n} rows, report day {as_of}, {months} months - nothing stored")
        stage = _cols(cur, f"{SCH}.DTRXL_STAGE")
        have = _cols(cur, TABLE)
        if not have:
            cur.execute(f"CREATE TABLE {TABLE} AS SELECT * FROM {SCH}.DTRXL_STAGE")
        else:
            # a column the view gained is added (earlier months keep NULL in it); one it lost stays, NULL from now on
            for c, typ in stage.items():
                if c not in have and re.match(r"^[A-Z0-9_]+$", c) and re.match(r"^[A-Z_]+(\(\d+(,\d+)?\))?$", typ):
                    cur.execute(f'ALTER TABLE {TABLE} ADD COLUMN "{c}" {typ}')
            cl = ", ".join(f'"{c}"' for c in stage)
            cur.execute("BEGIN")
            cur.execute(f"DELETE FROM {TABLE} WHERE MTH IN (SELECT DISTINCT MTH FROM {SCH}.DTRXL_STAGE)")
            cur.execute(f"INSERT INTO {TABLE} ({cl}) SELECT {cl} FROM {SCH}.DTRXL_STAGE")
            cur.execute("COMMIT")
        secs = int(time.time() - t0)
        cur.execute(f"UPDATE {META_T} SET STATUS = 'OK', AS_OF = %s, ROWS_N = %s, SECONDS = %s,"
                    f" FINISHED_AT = CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ WHERE BUILD_ID = %s",
                    (as_of, n, secs, bid))
        return {"as_of": str(as_of), "rows": n, "seconds": secs}
    except Exception as e:  # noqa: BLE001 - logged, then raised to the caller
        try:
            conn.cursor().execute("ROLLBACK")
        except Exception:  # noqa: BLE001
            pass
        if bid is not None:
            try:
                conn.cursor().execute(f"UPDATE {META_T} SET STATUS = 'FAILED', ERROR = %s, SECONDS = %s, FINISHED_AT ="
                                      f" CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ"
                                      f" WHERE BUILD_ID = %s", (str(e)[:2000], int(time.time() - t0), bid))
            except Exception:  # noqa: BLE001
                pass
        raise
    finally:
        conn.close()


def start(requested_by):
    """Build in a background thread (one at a time in this process)."""
    t = _thread["t"]
    if t is not None and t.is_alive():
        return False

    def go():
        try:
            print("DT Day Wise RXL Summary stored: %s" % build(requested_by), flush=True)
        except Exception as e:  # noqa: BLE001 - logged in DFS_RPT_EXP_META
            print("DT Day Wise RXL Summary build failed: %s" % e, flush=True)
        finally:
            from . import mis_dfs_rpt_explorers
            mis_dfs_rpt_explorers.forget("dt-day-wise-rxl-summary")
    th = threading.Thread(target=go, name="dtrxl-build", daemon=True)
    _thread["t"] = th
    th.start()
    return True


def tick():
    """Worker job (every 20 min): build when a newer sale day is in, or the sale / stock tables were reloaded after the
    last build - 05:00-15:00 IST (any time when nothing is stored yet). Cheap: metadata and one MAX(DT)."""
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"building": True}
    hour = datetime.now(IST).hour
    n, rows = _read(f"SELECT STATUS, AS_OF, STARTED_AT, BUILD_ID, DATEDIFF(minute, STARTED_AT, CONVERT_TIMEZONE('UTC',"
                    f" 'Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ) FROM {META_T} WHERE TGT = %s"
                    f" ORDER BY BUILD_ID DESC LIMIT 1", [TGT])
    last = rows[0] if rows else None
    if last is not None and last[0] == "BUILDING" and last[4] < 60:
        return {"building_elsewhere": True}
    if last is not None and last[0] == "FAILED" and last[4] < 60:
        return {"failed_recently": True}
    _n, ok = _read(f"SELECT AS_OF, STARTED_AT FROM {META_T} WHERE TGT = %s AND STATUS = 'OK' ORDER BY BUILD_ID DESC LIMIT 1", [TGT])
    ok = ok[0] if ok else None
    if ok is not None and not (5 <= hour < 15):
        return {"outside_hours": True}
    _n, st = _read(f"SELECT {REPORT_DT_SQL}, (SELECT MAX(CONVERT_TIMEZONE('Asia/Kolkata', LAST_ALTERED))::TIMESTAMP_NTZ"
                   f" FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'BRONZE'"
                   f" AND TABLE_NAME IN ('DAY_WISE_ST_VAR_SALE', 'DAY_WISE_ST_VAR_STOCK'))", [])
    ready, altered = st[0]
    if ready is None:
        return {"no_sale_day": True}
    if ok is not None and not ready > ok[0] and not (altered is not None and altered > ok[1]):
        return {"up_to_date": str(ok[0])}
    return {"started": start("schedule"), "report_day": str(ready)}
