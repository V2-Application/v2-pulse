"""ST-MJ Explorer: the DFS saved MIS report ST-MJ (store x maj-cat, "MRST") as a drill-down tree (V2Pulse addition).

THE NUMBERS ARE DFS'S OWN. DFS publishes every saved MIS report as a SILVER view; ST-MJ is V2RETAIL.SILVER.VW_MIS_ST_MJ
(sale windows, 30 stock tags, Sale Plan, Plan Store Live and Disp vs Sale per month, at store x maj-cat, with the
report's saved filters). That view anchors every window on the PREVIOUS MONTH-END - the one expression
LAST_DAY(ADD_MONTHS(<today IST>, -1)), repeated everywhere a date is needed. Once a day the worker takes the view's
SQL, puts the newest fully loaded day in place of that expression (exactly what DFS's own /dated-sql does for a saved
report) and materialises it, with the store's zone / region / state / RDC from the MIS store master, into

    V2RETAIL.PULSE.STMJ_EXP       store x maj-cat     (~3.2 lakh rows)

Every click is then one GROUP BY on that table. Because the view is re-read on every build, a change DFS makes to
the ST-MJ definition (new tags, new months) reaches the explorer on its next build with no change here.

WHEN IT BUILDS: the same rule as the Variant Explorer (pulse/modules/mis_var_explorer.py) - job stmj_explorer_build,
every 10 min, 05:00-15:00 IST, when MIS_LOAD_RUN shows a newer all-store sale + stock day or a reload, or when a
mis.admin asks. Built into STMJ_EXP_NEW and SWAPped in; STMJ_EXP_META logs every build.

NEEDS: SELECT for DATA_PLATFORM_ADMIN on AKS_GOLD.VW_PLAN_STORE_LIVE and AKS_GOLD.VW_MIS_DISP_VS_SALE (the view's
SQL reads them directly) - snowflake_grants/V2PULSE_STMJ_EXPLORER_GRANTS.sql.
"""
import collections
import logging
import re
import threading
import time
from datetime import datetime

from .. import db
from .mis_explorer_engine import Explorer, make_reader
from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST, rebuild_guard

log = logging.getLogger("pulse.stmj_explorer")
SCH = "V2RETAIL.PULSE"
T_DATA, T_META = f"{SCH}.STMJ_EXP", f"{SCH}.STMJ_EXP_META"
# the columns everyone sees, set by a mis.admin (one row): {"cols", "labels", "layout"} - see Explorer.config()
T_CFG = f"{SCH}.STMJ_EXP_CONFIG"
SRC_VIEW = "V2RETAIL.SILVER.VW_MIS_ST_MJ"
STORE_MASTER = "V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER"
JOB = "stmj_explorer_build"
# the view's one date anchor (DFS base.MONTH_END_ANCHOR_SQL as published)
ANCHOR = "LAST_DAY(ADD_MONTHS(CONVERT_TIMEZONE('UTC','Asia/Kolkata',CURRENT_TIMESTAMP())::DATE, -1))"
# 24-Dec-2026: DFS republished the view on 23-Dec with the auto display plan (Q_ADP__* from AKS_GOLD.VW_ALLOC_DESP_CUR_MONTH, one
# set of rows per MONTH_ID), filtered on today's month. The build reads the month of its as-of day instead, like the MTD columns.
MONTH_NOW = re.compile(r"TO_CHAR\(\s*CONVERT_TIMEZONE\(\s*(?:'UTC'\s*,\s*)?'Asia/Kolkata'\s*,\s*CURRENT_TIMESTAMP\(\)\s*\)(?:::DATE)?\s*,\s*'YYYYMM'\s*\)", re.I)
# store attributes added from the MIS store master (the view carries ST_CD / ST_NM only)
# (ST_PART added 6-Nov-2026 for the Store attributes filter - in the table from the next build)
STORE_ATTRS = ["ZONE", "REG", "STATE", "RDC_CD", "RDC_NM", "ST_TYP", "AREA", "OLD_NEW", "ZONE_RETAIL", "ST_STAT", "ST_PART"]

# ── the levels: key -> (label, value column, label column or None) ──────────────────────────────────────
LEVELS = collections.OrderedDict([
    ("ZONE", ("Zone", "ZONE", None)),
    ("REG", ("Region", "REG", None)),
    ("STATE", ("State", "STATE", None)),
    ("RDC", ("RDC", "RDC_CD", "RDC_NM")),
    ("ST", ("Store", "ST_CD", "ST_NM")),
    ("AREA", ("Area", "AREA", None)),
    ("ZONE_RETAIL", ("Zone (retail)", "ZONE_RETAIL", None)),
    ("OLD_NEW", ("Old / new store", "OLD_NEW", None)),
    ("ST_STAT", ("Store status", "ST_STAT", None)),
    ("ST_TYP", ("Store type", "ST_TYP", None)),
    ("ST_PART", ("Store part", "ST_PART", None)),
    ("SEG", ("Segment", "SEG", None)),
    ("DIV", ("Division", "DIV", None)),
    ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MAJ_CAT", None)),
])
PRESETS = {"store": ["ZONE", "REG", "ST", "DIV", "SUB_DIV", "MAJ_CAT"],
           "product": ["DIV", "SUB_DIV", "MAJ_CAT", "ZONE", "ST"]}

# sale windows of the view, in its order; RANGE is dropped (from = to = the as-of day, so it is TD again)
WIN_KEYS = collections.OrderedDict([("TD", "TD"), ("MTD", "MTD"), ("LAST_7DAYS", "L7D"), ("LAST_4WEEK", "L4W"),
                                    ("QTR", "QTR"), ("YTD", "YTD"), ("LAST_6MONTH", "L6M"), ("LYSP_MONTH", "LYSP M"),
                                    ("LYSP_SSN", "LYSP SSN")])
# sale measures shown per window: view measure -> (label, format). AVG_* and *_DAYS are left out: they are daily
# averages / day counts of a store x maj-cat row, and no sum, max or mean of rows gives the group's own figure.
SALE_MEAS = [("SALE_V", "Sale V", "v"), ("SALE_Q", "Sale Q", "q"), ("GM_V", "GM V", "v"), ("DISCOUNT_V", "Disc V", "v")]
# 18-Nov-2026 (user: "add auto fix columns in ST-MJ"): + DFS's AUTO FIX (VW_PLAN_STORE_LIVE AUTO_FIX_L7D / MTD / L30D - the
# fixtures a store x maj-cat earns by its sale productivity over the last 7 days / month to date / last 30 days); the
# build already fills these L_ columns, they were only missing here. They add up (fixtures), like Gandola / Display.
# 18-Nov-2026 (user: "disp V = disp Q x ASP"): + DISPLAY_V (VW_PLAN_STORE_LIVE: DISPLAY x sale budget ASP = SALE_BGT_V /
# SALE_BGT_Q, DFS db-scripts/554) - a value in Rs, adds up like Sale bgt V.
LIVE_MEAS = ["SALE_BGT_Q", "SALE_BGT_V", "GANDOLA", "DISPLAY", "DISPLAY_V", "TRANSFER_QTY", "PURCHASE_QTY", "AUTO_FIX_L7D", "AUTO_FIX_MTD",
             "AUTO_FIX_L30D"]
LIVE_LABEL = {"SALE_BGT_Q": "Sale bgt Q", "SALE_BGT_V": "Sale bgt V", "GANDOLA": "Gandola", "DISPLAY": "Display", "DISPLAY_V": "Display V",
              "TRANSFER_QTY": "Transfer Q", "PURCHASE_QTY": "Purchase Q", "AUTO_FIX_L7D": "Auto fix L7D",
              "AUTO_FIX_MTD": "Auto fix MTD", "AUTO_FIX_L30D": "Auto fix L30D"}
LIVE_FMT = {"AUTO_FIX_L7D": "x", "AUTO_FIX_MTD": "x", "AUTO_FIX_L30D": "x"}   # fixtures: 2 decimals
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# Disp vs Sale: a % is recomputed on the group's totals, never summed (DFS sf_mis_report._DVS_RATIO)
DVS_RATIO = {
    "CURR_MODEL_GAP_PCT": ("CURR_MODEL_GAP", "MODEL_FIX", 100),
    "CURR_AUTO_GAP_PCT": ("CURR_AUTO_GAP", "AUTO_FIX", 100),
    "CURR_LYSP_GAP_PCT": ("CURR_LYSP_GAP", "LYSP_FIX", 100),
    "FINAL_DENSITY": ("AUTO_DISP_Q", "AUTO_FIX", 1),
    "CURR_MODEL_DISP_GAP_PCT": ("CURR_MODEL_DISP_GAP", "MODEL_DISP_Q", 100),
    "CURR_AUTO_DISP_GAP_PCT": ("CURR_AUTO_DISP_GAP", "AUTO_DISP_Q", 100),
    "CURR_LYSP_DISP_GAP_PCT": ("CURR_LYSP_DISP_GAP", "LYSP_DISP_Q", 100),
    "DISP_GAP_PCT": ("DISP_GAP_Q", "AUTO_DISP_Q", 100),
    "SALE_GAP_Q_PCT": ("SALE_GAP_Q", "AUTO_SALE_Q", 100),
    "SALE_GAP_V_PCT": ("SALE_GAP_V", "AUTO_SALE_V", 100),
}
TOTAL_STK_Q = "K_TOTAL_STORE_STOCK__STOCK_Q"
# LY COMPARISON (R_<window>__<measure>, DFS's Store-wise Variant Article report): this year (ACT) against last year
# same period (LYSP) and same month (LYSM) for each sale window - all add up; growth % and GMROI on the group's totals
R_MEAS = [("ACT_SALE_V", "Sale V", "v"), ("ACT_SALE_Q", "Sale Q", "q"), ("ACT_GM_VAL", "GM V", "v"),
          ("ACT_AVG_STK_V", "Avg stock V", "v"), ("ACT_AVG_STK_Q", "Avg stock Q", "q"),
          ("LYSP_SALE_V", "LYSP sale V", "v"), ("LYSP_SALE_Q", "LYSP sale Q", "q"), ("LYSP_GM_VAL", "LYSP GM V", "v"),
          ("LYSP_AVG_STK_V", "LYSP avg stock V", "v"), ("LYSP_AVG_STK_Q", "LYSP avg stock Q", "q"),
          ("LYSM_SALE_V", "LYSM sale V", "v"), ("LYSM_SALE_Q", "LYSM sale Q", "q"), ("LYSM_GM_VAL", "LYSM GM V", "v"),
          ("LYSM_AVG_STK_V", "LYSM avg stock V", "v"), ("LYSM_AVG_STK_Q", "LYSM avg stock Q", "q")]
# stock tags: one "Stock" group, or - for a report with very many (the variant article report has 319) - sub-groups
STOCK_SUB = [("K_LQ", "Stock · LQ bins"), ("K_SDC", "Stock · SDC bins"), ("K_V2R", "Stock · V2R"), ("K_V2S", "Stock · V2S"),
             ("K_MSA", "Stock · MSA"), ("K_00", "Stock · company"), ("K_01", "Stock · company")]
# A column id is the table's own column name (S_MTD__SALE_V, K_0001__STOCK_Q, L_202612__GANDOLA, D_202610__DISP_GAP_PCT,
# P_TD__SALE_PLAN_V) or a KPI worked out on the group's totals: X_<window>__GM_PCT / DISC_PCT / ST_PCT / ACH_PCT, and
# X__COVER. Until a MIS admin saves a set (PUT /config), everyone sees this one.
# DAY-TREND WINDOW AVERAGES (DFS put them in VW_MIS_ST_MJ on 22-Oct-2026 and out again on 23-Oct): W_<window>__<measure>,
# read by the build straight from the snapshot table BRONZE.MIS_DT_ST_MJ_TR_WIN (DFS sf_day_trend: one row per store x maj-cat, its own AS_OF,
# not the view's date). Each is an AVERAGE or a RATIO for one store x maj-cat, so above that grain:
#   AVG_SALE_Q/V, AVG_GM_V  divide by every day of the window -> they add up exactly (SUM)
#   AVG_STK_Q/V, AVG_AREA   divide by the days the row held stock -> SUM = the rows' average holdings added up
#   SALE/GP/STK_PSF, STR    ratios -> the row's own value for one row, else worked out on the group's totals:
#                           PSF = numerator over rows that have area / area (DFS's rule), STR = stock V / (sale V - GM V)
W_SNAPSHOT = "V2RETAIL.BRONZE.MIS_DT_ST_MJ_TR_WIN"
W_WINDOWS = collections.OrderedDict([("TD", "TD"), ("L7D", "L7D"), ("L30D", "L30D"), ("MTD", "MTD")])
W_MEAS = [("AVG_SALE_Q", "Avg sale Q", "q"), ("AVG_SALE_V", "Avg sale V", "v"), ("AVG_GM_V", "Avg GM V", "v"),
          ("AVG_STK_Q", "Avg stock Q", "q"), ("AVG_STK_V", "Avg stock V", "v"), ("AVG_AREA", "Avg area", "q"),
          ("SALE_PSF", "Sale PSF", "x"), ("GP_PSF", "GP PSF", "x"), ("STK_PSF", "Stock PSF", "x"), ("STR", "STR", "x")]
W_RATIO = {"SALE_PSF": ("AVG_SALE_V", "AVG_AREA"), "GP_PSF": ("AVG_GM_V", "AVG_AREA"), "STK_PSF": ("AVG_STK_V", "AVG_AREA")}
# 22-Dec-2026 (V65022, user: "1+6 STR and PD AVG GP PSF blank in Current MRST" -> "go with option 2"): DFS renamed the columns
# of SILVER.VW_DT_ST_MJ_TR on 17-Dec-2026 ("TD 0001-AVG-STR", "TD AVG-GP-PSF", ...) and its job still recreates the snapshot
# above every morning (~05:36) with the old column names but EVERY value NULL - DFS's own VW_MIS_ST_MJ is blank the same way.
# While the snapshot has no values, the build reads DFS's view itself (~1 min) and maps it to the same W_ columns; once DFS
# fills the snapshot again the build goes back to it by itself. The view's windows count back from its anchor = the newest
# 0001/0006 stock day; its averages divide by the days the row had sale or stock (D below), so the roll-up rules above hold:
#   AVG_SALE_Q/V = "<w> PER-AVG-SALE-Q/V" (sale / D)     AVG_AREA = "<w> TTL-AREA" (an average area, despite the name)
#   AVG_GM_V     = "<w> AVG-GP-PSF" x "<w> TTL-AREA" (= GM / D, so GP_PSF = AVG_GM_V / AVG_AREA as before)
#   AVG_STK_Q/V  = "<w> 0001-AVG-STK-Q/V"   SALE/GP/STK_PSF = "<w> AVG-SALE-PSF" / "AVG-GP-PSF" / "0001-AVG-STK-PSF"
#   STR          = "<w> 0001-AVG-STR" as a number: '0' = no stock -> 0; 'K' = stock but no sale -> blank
W_VIEW = "V2RETAIL.SILVER.VW_DT_ST_MJ_TR"
W_VIEW_ANCHOR = ("SELECT MAX(DT) FROM V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK"
                 " WHERE KPI IN ('0001', '0006') AND DT >= DATEADD(day, -60, CURRENT_DATE())")   # = the view's __ANCHOR
W_VIEW_MAP = {"AVG_SALE_Q": '"{w} PER-AVG-SALE-Q"', "AVG_SALE_V": '"{w} PER-AVG-SALE-V"',
              "AVG_GM_V": '"{w} AVG-GP-PSF" * "{w} TTL-AREA"', "AVG_STK_Q": '"{w} 0001-AVG-STK-Q"',
              "AVG_STK_V": '"{w} 0001-AVG-STK-V"', "AVG_AREA": '"{w} TTL-AREA"', "SALE_PSF": '"{w} AVG-SALE-PSF"',
              "GP_PSF": '"{w} AVG-GP-PSF"', "STK_PSF": '"{w} 0001-AVG-STK-PSF"', "STR": 'TRY_TO_DOUBLE("{w} 0001-AVG-STR")'}


def _w_view_source(cur):
    """(subquery, column names, as-of) reading W_VIEW in the snapshot's shape, or None if the view lacks a column it needs."""
    cur.execute(f"DESC VIEW {W_VIEW}")
    have = {r[0] for r in cur.fetchall()}
    sel, cols = [], []
    for w in W_WINDOWS:
        for m, _lab, _f in W_MEAS:
            expr = W_VIEW_MAP[m].format(w=w)
            if any(c not in have for c in re.findall(r'"([^"]+)"', expr)):
                log.warning("ST-MJ explorer: %s has no %s - day-trend averages not taken from it", W_VIEW, expr)
                return None
            sel.append(f'({expr})::FLOAT AS "{w}__{m}"')
            cols.append(f"{w}__{m}")
    cur.execute(W_VIEW_ANCHOR)
    as_of = cur.fetchone()[0]
    return f"(SELECT TRIM(ST_CD) AS ST_CD, TRIM(MAJ_CAT) AS MAJ_CAT, {', '.join(sel)} FROM {W_VIEW})", cols, as_of
# PLAN STORE LIVE (L_<yyyymm>__*) AND DISP VS SALE (D_<yyyymm>__*): since DFS's 23-Oct-2026 republish the view lists these
# columns but hard-codes every one as CAST(NULL AS FLOAT) (plan_measures empty in the saved def). The build fills them
# itself from the same two AKS_GOLD views, joined on ST_CD + MAJ_CAT + month (one row per key in both), on ONE row of a
# split store x maj-cat (like W_). A value the view does carry wins (COALESCE), so if DFS fills them again nothing changes.
# VW_MIS_DISP_VS_SALE keeps its rupee columns (*_V) in LAKH (BGT_SALE_V 0.1696 = 16,958.68 in VW_PLAN_STORE_LIVE) -
# they are scaled x 1,00,000 so the explorer's Rs / Lakh / Cr switch reads them like every other value.
PLAN_SRC = {"L": ("V2RETAIL.AKS_GOLD.VW_PLAN_STORE_LIVE", 1),
            "D": ("V2RETAIL.AKS_GOLD.VW_MIS_DISP_VS_SALE", 100000)}
PLAN_KEYS = {"MONTH_ID", "MONTH_YEAR", "ST_CD", "ST_NM", "RDC_CD", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "SSN",
             "SYNCED_AT", "SYNCED_BY"}
DEFAULT_COLS = ["S_TD__SALE_V", "S_MTD__SALE_V", "S_MTD__SALE_Q", "S_MTD__GM_V", "X_MTD__GM_PCT", "S_YTD__SALE_V",
                "K_TOTAL_STORE_STOCK__STOCK_V", "K_TOTAL_STORE_STOCK__STOCK_Q", "K_0001__STOCK_V", "K_0001__STOCK_Q",
                "X__COVER"]


# ══ Snowflake access ══════════════════════════════════════════════════════════════════════════════════
_read, _connect = make_reader("mis-stmj-explorer")

_META_CACHE = {"at": 0.0, "val": None}


def _meta(refresh=False):
    """The latest successful build, any build in progress, and the column catalogue of the built table."""
    if not refresh and _META_CACHE["val"] is not None and time.time() - _META_CACHE["at"] < 60:
        return _META_CACHE["val"]
    sql = (f"SELECT BUILD_ID, AS_OF, STATUS, STARTED_AT, FINISHED_AT, ROWS_N, SECONDS, ERROR, REQUESTED_BY, W_AS_OF"
           f" FROM {T_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 20")
    try:
        try:
            _n, rows = _read(sql)
        except Exception as e:  # noqa: BLE001 - a META table from before W_AS_OF existed: add it, read again
            if "invalid identifier" not in str(e) or "W_AS_OF" not in str(e):
                raise
            _read(f"ALTER TABLE {T_META} ADD COLUMN IF NOT EXISTS W_AS_OF DATE")
            _n, rows = _read(sql)
    except Exception as e:  # noqa: BLE001 - the table does not exist before the first build
        if "does not exist" in str(e) or "not authorized" in str(e):
            rows = []
        else:
            raise
    keys = ["build_id", "as_of", "status", "started_at", "finished_at", "rows", "seconds", "error", "requested_by", "w_as_of"]
    hist = [dict(zip(keys, r)) for r in rows]
    for h in hist:
        for k in ("as_of", "started_at", "finished_at", "w_as_of"):
            h[k] = h[k].isoformat() if h[k] is not None and hasattr(h[k], "isoformat") else h[k]
    ok = next((h for h in hist if h["status"] == "OK"), None)
    cat = _catalogue() if ok else None
    val = {"ready": ok, "latest": hist[0] if hist else None, "history": hist[:10], "cat": cat}
    _META_CACHE.update(at=time.time(), val=val)
    return val


def _mon(m):
    return f"{MON[int(m[4:6]) - 1]} {m[:4]}"


def _label(m):
    return m.replace("_PCT", " %").replace("_", " ").capitalize()


# LIVE SPACE PRODUCTIVITY per sale window (10-Nov-2026, planners: "GP-PSF against the time hierarchy, live"):
#   GP PSF   = (GM of the window / its days) / average sq ft      Sale PSF = the same with sale value
# DFS's own definition (its day-trend GP_PSF = AVG_GM_V / AVG_AREA, AVG_GM_V = window GM / window days - checked on
# HB09 x M_JEANS MTD: 2,62,482 / 9 days / 5,775 sq ft), worked out on the GROUP's totals at any level - store, maj-cat,
# zone, generic article, colour, any mix - never added up from rows. Space: the store x maj-cat average sq ft of the
# window's own day-trend window (TD, L7D, MTD), the 30-day average for the long windows (L4W, QTR, YTD, L6M); last
# year's windows (LYSP) have no last-year space - left out. A group counts each store x maj-cat's space once; below one
# store x maj-cat (an article, a generic article) it is that maj-cat's whole space, so the articles' GP PSF add up to
# the maj-cat's (its contribution). Window days = the longest DATA_DAYS of the window in the table (TD 1, MTD = day of
# the month, L7D 7, L4W 28, QTR = days into the quarter...), read once per 10 minutes (a MAX - Snowflake's metadata).
PSF_AREA_WIN = {"TD": "TD", "MTD": "MTD", "LAST_7DAYS": "L7D", "LAST_4WEEK": "L30D", "QTR": "L30D", "YTD": "L30D",
                "LAST_6MONTH": "L30D"}
_WDAYS = {}


def _win_days(table, wins):
    hit = _WDAYS.get(table)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    try:
        _n, rows = _read(f"SELECT {', '.join(f'MAX(S_{w}__DATA_DAYS)' for w in wins)} FROM V2RETAIL.PULSE.{table}")
        d = {w: int(v) for w, v in zip(wins, rows[0]) if v} if rows else {}
    except Exception:   # noqa: BLE001 - no PSF columns rather than no explorer
        d = {}
    _WDAYS[table] = (time.time(), d)
    return d


def _catalogue(table="STMJ_EXP"):
    """Every column the built table (PULSE.<table>; the ST-ARTICLE Explorer passes its own) can show, read off its
    column names, in groups:
    [{group, cols: [{id, label, fmt, sql}]}]. fmt: v value, q quantity, p percent (already x100), x decimal, d days."""
    _n, rows = _read("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE'"
                     " AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION", (table,))
    cols = [r[0] for r in rows]
    have = set(cols)
    groups = []

    def grp(name, items):
        items = [i for i in items if i]
        if items:
            groups.append({"group": name, "cols": [{"id": i[0], "label": i[1], "fmt": i[2], "sql": i[3]} for i in items]})

    def s(c):
        return f"SUM({c})"

    # the table's as-of month (yyyymm) - the month whose Plan Store Live AUTO FIX the Day-trend windows show
    cur_mo = None
    try:
        if "AS_OF_DT" in have:
            _n, r_ = _read(f"SELECT TO_CHAR(MAX(AS_OF_DT), 'YYYYMM') FROM V2RETAIL.PULSE.{table}")
            cur_mo = r_[0][0] if r_ and r_[0][0] else None
    except Exception:   # noqa: BLE001 - no Day-trend auto fix rather than no explorer
        cur_mo = None
    if not cur_mo:
        cur_mo = datetime.now(IST).strftime("%Y%m")
    # the space a group stands on (see PSF_AREA_WIN): ST-MJ one row per store x maj-cat; ST-ARTICLE J_ columns (each
    # of a pair's J_NPAIR article rows carries 1/N of it; inside one pair, the pair's whole space)
    pre = "J_" if "J_NPAIR" in have else ""
    def area(aw):
        a = f"{pre}W_{aw}__AVG_AREA"
        if a not in have:
            return None
        return (f"IFF(COUNT(DISTINCT ST_CD, MAJ_CAT) = 1, MAX({a}), SUM({a} / NULLIF(J_NPAIR, 0)))" if pre else f"SUM({a})")
    psf_w = [w for w in PSF_AREA_WIN if f"S_{w}__DATA_DAYS" in have and f"S_{w}__GM_V" in have]
    wdays = _win_days(table, psf_w) if psf_w and area("L30D") else {}

    def psf(w):
        ar, dd = area(PSF_AREA_WIN.get(w, "")) if w in PSF_AREA_WIN else None, wdays.get(w)
        if not ar or not dd:
            return []
        return [(f"X_{w}__GP_PSF", "GP PSF", "x", f"({s(f'S_{w}__GM_V')} / {dd}) / NULLIF({ar}, 0)"),
                (f"X_{w}__SALE_PSF", "Sale PSF", "x", f"({s(f'S_{w}__SALE_V')} / {dd}) / NULLIF({ar}, 0)")]
    for w, wl in WIN_KEYS.items():
        if f"S_{w}__SALE_V" not in have:
            continue
        sv, sq, gm, dv = (f"S_{w}__SALE_V", f"S_{w}__SALE_Q", f"S_{w}__GM_V", f"S_{w}__DISCOUNT_V")
        grp(f"Sale · {wl}", [(f"S_{w}__{m}", lab, f, s(f"S_{w}__{m}")) for m, lab, f in SALE_MEAS if f"S_{w}__{m}" in have] + [
            (f"X_{w}__GM_PCT", "GM %", "p", f"{s(gm)} / NULLIF({s(sv)}, 0) * 100"),
            (f"X_{w}__DISC_PCT", "Disc %", "p", f"{s(dv)} / NULLIF({s(sv)} + {s(dv)}, 0) * 100"),
            (f"X_{w}__ST_PCT", "Sell-thru %", "p", f"{s(sq)} / NULLIF({s(sq)} + {s(TOTAL_STK_Q)}, 0) * 100")
            if TOTAL_STK_Q in have else None] + psf(w))
        if f"P_{w}__SALE_PLAN_V" in have:
            grp(f"Sale plan · {wl}", [(f"P_{w}__SALE_PLAN_Q", "Plan Q", "q", s(f"P_{w}__SALE_PLAN_Q")),
                                      (f"P_{w}__SALE_PLAN_V", "Plan V", "v", s(f"P_{w}__SALE_PLAN_V")),
                                      (f"X_{w}__ACH_PCT", "Plan ach %", "p", f"{s(sv)} / NULLIF({s(f'P_{w}__SALE_PLAN_V')}, 0) * 100")])
    # MTD ACHIEVEMENT (19-Nov-2026, DFS added H_MTD__MTD_SALE_ACH_QTY/VAL_PCT to VW_MIS_ST_MJ): the month-to-date sale
    # projected to month end at the day's run-rate / the month's sale budget (Plan Store Live), x100. One store x maj-cat
    # shows DFS's figure; a group = budget-weighted, i.e. its projected sale / its budget (the as-of month's L_ budget,
    # the same AKS_GOLD.VW_PLAN_STORE_LIVE the view divides by - only on the pair's first row, so split pairs count once)
    # P / S / ONE as in ctx() below: ST-MJ ("", SUM, COUNT = 1); ST-ARTICLE (J_ = the store x maj-cat's figure on each
    # of its article rows, S = SUM(x / J_NPAIR) so each pair counts once, ONE = one store x maj-cat)
    def mtd_ach(P, S, ONE, tag):
        hach = []
        for h, lab, bm in (("H_MTD__MTD_SALE_ACH_QTY_PCT", "MTD sale ach % (qty, projected)", "SALE_BGT_Q"),
                           ("H_MTD__MTD_SALE_ACH_VAL_PCT", "MTD sale ach % (value, projected)", "SALE_BGT_V")):
            c = P + h
            if c not in have:
                continue
            bg = f"{P}L_{cur_mo}__{bm}" if cur_mo else None
            hach.append((c, lab, "p", f"IFF({ONE(c)}, MAX({c}), {S(f'({c} * {bg})')} / NULLIF({S(f'IFF({c} IS NOT NULL, {bg}, NULL)')}, 0))"
                         if bg and bg in have else f"IFF({ONE(c)}, MAX({c}), NULL)"))
        grp(f"MTD achievement{tag}", hach)
    mtd_ach("", s, lambda c: f"COUNT({c}) = 1", "")
    if "J_NPAIR" in have:
        mtd_ach("J_", lambda c: f"SUM({c} / NULLIF(J_NPAIR, 0))", lambda c: "COUNT(DISTINCT ST_CD, MAJ_CAT) = 1", " (MJ)")
    stock = []
    for c in cols:
        m = re.match(r"^K_(.+)__STOCK_([VQ])$", c)
        if m:
            stock.append((c, f"{m.group(1)} {m.group(2)}", "v" if m.group(2) == "V" else "q", s(c)))
    if TOTAL_STK_Q in have and "S_LAST_4WEEK__SALE_Q" in have:
        stock.append(("X__COVER", "Cover days", "d", f"{s(TOTAL_STK_Q)} / NULLIF({s('S_LAST_4WEEK__SALE_Q')} / 28, 0)"))
    if len(stock) <= 120:
        grp("Stock", stock)
    else:
        subs = collections.OrderedDict([("Stock", [])])
        for it in stock:
            name = next((g for p, g in STOCK_SUB if it[0].startswith(p)), "Stock")
            subs.setdefault(name, []).append(it)
        for name, items in subs.items():
            grp(name, items)

    # LY COMPARISON per sale window
    for w, wl in WIN_KEYS.items():
        if f"R_{w}__ACT_SALE_V" not in have:
            continue
        items = [(f"R_{w}__{m}", lab, f, s(f"R_{w}__{m}")) for m, lab, f in R_MEAS if f"R_{w}__{m}" in have]
        a = f"R_{w}__ACT_SALE_V"
        for ly, lab in (("LYSP", "Growth % vs LYSP"), ("LYSM", "Growth % vs LYSM")):
            if f"R_{w}__{ly}_SALE_V" in have:
                items.append((f"X_{w}__GR_{ly}", lab, "p", f"({s(a)} / NULLIF({s(f'R_{w}__{ly}_SALE_V')}, 0) - 1) * 100"))
        if f"R_{w}__ACT_GM_VAL" in have and f"R_{w}__ACT_AVG_STK_V" in have:
            items.append((f"X_{w}__GMROI", "GMROI", "x", f"{s(f'R_{w}__ACT_GM_VAL')} / NULLIF({s(f'R_{w}__ACT_AVG_STK_V')}, 0)"))
        grp(f"LY comparison · {wl}", items)

    # RECEIPTS & ORDERS (V_PV__*, names made safe by the build): GRC, pending PO by delivery month, STO pending,
    # store-hub stock in transit; GRC dates become ages against the table's as-of day (AS_OF_DT)
    pv = [c for c in cols if c.startswith("V_PV__") and not c.endswith("_DATE") and re.match(r"^[A-Z0-9_]+$", c)]
    if pv:
        items = [(c, c[6:].replace("_", " ").replace("DEL PEND PO", "pending PO").replace(" QTY", " Q").replace(" VAL", " V"),
                  "v" if c.endswith(("_VAL", "_V")) else "q", s(c)) for c in pv]
        for unit, suf in (("Q", "_QTY"), ("V", "_VAL")):
            po = [c for c in pv if "_DEL_PEND_PO" in c and c.endswith(suf)]
            if po:
                items.append((f"X__PO_PEND_{unit}", f"Pending PO total {unit}", "q" if unit == "Q" else "v",
                              " + ".join(f"NVL({s(c)}, 0)" for c in po)))
        if "AS_OF_DT" in have:
            for c, ag, lab in (("V_PV__ST_FIRST_GRC_DATE", "MIN", "Age days (store's first GRC)"),
                               ("V_PV__ST_LAST_GRC_DATE", "MAX", "Days since store's last GRC"),
                               ("V_PV__F_GRC_DATE", "MIN", "Age days (article's first GRC)"),
                               ("V_PV__L_GRC_DATE", "MAX", "Days since article's last GRC")):
                if c in have:
                    items.append((f"X__{c[6:-5]}_DAYS", lab, "d", f"DATEDIFF(day, {ag}({c}), MAX(AS_OF_DT))"))
        grp("Receipts & orders", items)

    # DAY-TREND / PLAN STORE LIVE / DISP VS SALE: the store x maj-cat families. P = column prefix, S(c) = how a group
    # adds a column up, ONE = the test for "one store x maj-cat" (then its own value), tag = added to the group names.
    #  - in ST-MJ: P "", S = SUM, one row = COUNT(c) = 1
    #  - in ST-ARTICLE (J_ columns, every article row carrying its store x maj-cat's value): S = SUM(c / J_NPAIR) - each
    #    of a pair's N article rows carries 1/N, so a group holding whole pairs (maj-cat, store, zone...) counts each
    #    store x maj-cat exactly once; one store x maj-cat (an article row, a generic article inside it) shows the value
    def ctx(P, S, ONE, tag):
        def one_or(c, expr):
            return f"IFF({ONE(c)}, MAX({c}), {expr})"
        for w, wl in W_WINDOWS.items():
            if f"{P}W_{w}__AVG_SALE_V" not in have:
                continue
            items = []
            for m, lab, fm in W_MEAS:
                c = f"{P}W_{w}__{m}"
                if c not in have:
                    continue
                if m in W_RATIO:
                    num, den = (f"{P}W_{w}__{x}" for x in W_RATIO[m])
                    expr = one_or(c, f"{S(f'IFF({den} > 0, {num}, NULL)')} / NULLIF({S(den)}, 0)")
                elif m == "STR":
                    sv, gm, sk = (f"{P}W_{w}__AVG_SALE_V", f"{P}W_{w}__AVG_GM_V", f"{P}W_{w}__AVG_STK_V")
                    expr = one_or(c, f"{S(sk)} / NULLIF({S(sv)} - {S(gm)}, 0)")
                else:
                    expr = one_or(c, S(c)) if P else S(c)
                items.append((c, lab, fm, expr))
            # 18-Nov-2026: AUTO FIX of the same window, next to its productivity (DFS's figure for the table's as-of month)
            af = f"{P}L_{cur_mo}__AUTO_FIX_{w}" if cur_mo else None
            if af and af in have:
                items.append((f"{P}X_{w}__AUTO_FIX", "Auto fix", "x", one_or(af, S(af)) if P else S(af)))
            grp(f"Day-trend avg{tag} · {wl}", items)
        for mo in sorted({c[len(P) + 2:len(P) + 8] for c in cols if re.match(r"^" + P + r"L_\d{6}__", c)}):
            grp(f"Plan Store Live{tag} · {_mon(mo)}", [(f"{P}L_{mo}__{m}", LIVE_LABEL[m], LIVE_FMT.get(m) or ("v" if m.endswith("_V") else "q"),
                                                        one_or(f"{P}L_{mo}__{m}", S(f"{P}L_{mo}__{m}")) if P else S(f"{P}L_{mo}__{m}"))
                                                       for m in LIVE_MEAS if f"{P}L_{mo}__{m}" in have])
        for mo in sorted({c[len(P) + 2:len(P) + 8] for c in cols if re.match(r"^" + P + r"D_\d{6}__", c)}):
            items = []
            for c in cols:
                if not c.startswith(f"{P}D_{mo}__"):
                    continue
                m = c[len(f"{P}D_{mo}__"):]
                if m in DVS_RATIO:
                    num, den, scale = DVS_RATIO[m]
                    if f"{P}D_{mo}__{num}" in have and f"{P}D_{mo}__{den}" in have:
                        e = f"{S(f'{P}D_{mo}__{num}')} / NULLIF({S(f'{P}D_{mo}__{den}')}, 0) * {scale}"
                        items.append((c, _label(m), "p" if scale == 100 else "x", one_or(c, e) if P else e))
                else:
                    items.append((c, _label(m), "v" if m.endswith("_V") else "q", one_or(c, S(c)) if P else S(c)))
            grp(f"Disp vs Sale{tag} · {_mon(mo)}", items)

    # FLOOR (19-Nov-2026): DFS's Z_ family - the store's floor figures from DFS's floor trend (same value on every maj-cat
    # of that floor). A total counts each store x floor once (Z__FID, integer-code trick: SUM(DISTINCT fid*1e12 + v*1000)
    # minus the fids); floor GP PSF of a group = weighted by the floors' FINAL-AREA; GP-PSF ACH % of a group = the group's
    # day-trend GP PSF / its floors' GP PSF; H/V = how many store x maj-cats carry each label (Z__PID, each pair once).
    def floor(P, S, ONE, tag):
        fid, pid = f"{P}Z__FID", f"{P}Z__PID"
        if fid not in have or f"{P}Z_L30D__GP_PSF" not in have:
            return
        def once(v):
            code = f"IFF({v} IS NULL OR {fid} IS NULL, NULL, {fid} * 1000000000000 + ROUND({v} * 1000)::NUMBER(38, 0))"
            return f"((SUM(DISTINCT {code}) - SUM(DISTINCT IFF({v} IS NULL OR {fid} IS NULL, NULL, {fid})) * 1000000000000) / 1000)"
        area = f"{P}Z_L30D__FINAL_AREA"
        items = []
        for w in W_WINDOWS:
            z = f"{P}Z_{w}__GP_PSF"
            if z not in have:
                continue
            zg = (f"{once(f'({z} * {area})')} / NULLIF({once(f'IFF({z} IS NULL, NULL, {area})')}, 0)" if area in have else None)
            items.append((z, f"Floor GP PSF · {w}", "x", f"IFF({ONE(z)}, MAX({z}), {zg})" if zg else f"IFF({ONE(z)}, MAX({z}), NULL)"))
            num, den = f"{P}W_{w}__AVG_GM_V", f"{P}W_{w}__AVG_AREA"
            a = f"{P}Z_{w}__GP_PSF_ACH_PCT"
            if zg and num in have and den in have:
                wg = f"{S(f'IFF({den} > 0, {num}, NULL)')} / NULLIF({S(den)}, 0)"
                g = f"100 * ({wg}) / NULLIF({zg}, 0)"
                items.append((a if a in have else f"{P}X_{w}__FLR_PSF_ACH", f"GP-PSF ACH % vs floor · {w}", "p",
                              f"IFF({ONE(a)}, MAX({a}), {g})" if a in have else g))
            elif a in have:
                items.append((a, f"GP-PSF ACH % vs floor · {w}", "p", f"IFF({ONE(a)}, MAX({a}), NULL)"))
        for c, lab in (("Z_L30D__FINAL_AREA", "FINAL-AREA (L30D)"), ("Z_NOW__GND_ACTUAL_NEW", "GND-ACTUAL_NEW"),
                       ("Z_NOW__FLR_INSTALLED_FIX", "FLR-INSTALLED_FIX"), ("Z_NOW__FLR_FL_AREA", "FLR-FL_AREA")):
            if P + c in have:
                items.append((P + c, lab, "x", once(P + c)))
        for hv, hl in (("Z_TD_L7D__HV", "TD-L7D"), ("Z_L7D_L30D__HV", "L7D-L30D")):
            c = P + hv
            if c not in have or pid not in have:
                continue
            for lab in ("HH", "H", "V", "VV", "NA"):
                code = f"IFF({c} = '{lab}', {pid} * 1000000000000 + 1000, NULL)"
                items.append((f"{P}X_{hv[2:-4]}__HV_{lab}", f"H/V {hl} · {lab} (ST-MJ count)", "q",
                              f"NVL((SUM(DISTINCT {code}) - SUM(DISTINCT IFF({c} = '{lab}', {pid}, NULL)) * 1000000000000) / 1000, 0)"))
        grp(f"Floor{tag}", items)

    # ST-MJ's own: a column that is there on one row is that row's value (COUNT = 1)
    ctx("", s, lambda c: f"COUNT({c}) = 1", "")
    floor("", s, lambda c: f"COUNT({c}) = 1", "")
    # ST-ARTICLE: the store x maj-cat values its build joined from PULSE.STMJ_EXP (J_ columns, J_NPAIR articles per pair)
    if "J_NPAIR" in have:
        ctx("J_", lambda c: f"SUM({c} / NULLIF(J_NPAIR, 0))", lambda c: "COUNT(DISTINCT ST_CD, MAJ_CAT) = 1", " (MJ)")
        floor("J_", lambda c: f"SUM({c} / NULLIF(J_NPAIR, 0))", lambda c: "COUNT(DISTINCT ST_CD, MAJ_CAT) = 1", " (MJ)")
    return {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": cols}


# ══ the build ═════════════════════════════════════════════════════════════════════════════════════════
def _ensure_meta(cur):
    cur.execute(f"CREATE TABLE IF NOT EXISTS {T_META} (BUILD_ID NUMBER AUTOINCREMENT, AS_OF DATE, STATUS VARCHAR,"
                f" REQUESTED_BY VARCHAR, STARTED_AT TIMESTAMP_NTZ, FINISHED_AT TIMESTAMP_NTZ, ROWS_N NUMBER,"
                f" SECONDS NUMBER, ERROR VARCHAR, HOST VARCHAR)")
    cur.execute(f"ALTER TABLE {T_META} ADD COLUMN IF NOT EXISTS W_AS_OF DATE")


def dated_sql(ddl: str, as_of: str, view: str = SRC_VIEW) -> str:
    """The view's SELECT with its month-end anchor replaced by `as_of` (YYYY-MM-DD). `view` only names it in errors."""
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", as_of):
        raise ValueError(f"bad as-of day {as_of!r}")
    # CREATE ... VIEW NAME(<columns>) [COMMENT='...'] as <select>
    m = re.search(r"\)\s*(?:COMMENT\s*=\s*'(?:[^']|'')*'\s*)?as\s+", ddl, re.I)
    if not m:
        raise RuntimeError(f"cannot find the SELECT in the DDL of {view}")
    body = ddl[m.end():].rstrip().rstrip(";")
    if ANCHOR not in body:
        raise RuntimeError(f"{view} no longer dates itself on the previous month-end the way this build expects"
                           " - DFS changed how it publishes reports; pulse/modules/mis_stmj_explorer.py needs a look")
    body = body.replace(ANCHOR, f"'{as_of}'::DATE")
    body = MONTH_NOW.sub(f"'{as_of[:4]}{as_of[5:7]}'", body)
    up = body.upper()
    if "CURRENT_TIMESTAMP" in up or "CURRENT_DATE" in up or "SYSDATE" in up:
        raise RuntimeError(f"{view} has a date expression this build does not know - left unbuilt")
    return body


def build(as_of: str | None = None, requested_by: str = "schedule") -> dict:
    """Materialise STMJ_EXP for `as_of` (default: the newest fully loaded day). Blocking - a few minutes."""
    t0 = time.time()
    conn = _connect(compute=True)
    bid = None
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        if not as_of:
            cur.execute(LOAD_STATE_SQL)
            ready = cur.fetchone()[0]
            if not ready:
                raise RuntimeError("BRONZE.MIS_LOAD_RUN shows no finished all-store sale and stock load in 30 days")
            as_of = ready.isoformat()
        cur.execute(f"INSERT INTO {T_META} (AS_OF, STATUS, REQUESTED_BY, STARTED_AT, HOST) "
                    f"SELECT %s, 'BUILDING', %s, {NOW_IST}, %s", (as_of, requested_by, HOST))
        cur.execute(f"SELECT MAX(BUILD_ID) FROM {T_META} WHERE STATUS = 'BUILDING' AND HOST = %s", (HOST,))
        bid = cur.fetchone()[0]
        cur.execute(f"SELECT GET_DDL('VIEW', '{SRC_VIEW}')")
        body = dated_sql(cur.fetchone()[0], as_of)
        cur.execute(f"DESC VIEW {SRC_VIEW}")
        vlist = [r[0].upper() for r in cur.fetchall()]
        vcols = set(vlist)
        add = [c for c in STORE_ATTRS if c not in vcols]
        sm_sel = ", ".join(f"sm.{c}" for c in add)
        # DAY-TREND WINDOW AVERAGES are read from DFS's snapshot table here, not from the view: they are not part of the
        # saved ST-MJ definition, and DFS republishes the view with them on one day (22-Oct-2026) and without them on
        # the next (23-Oct). Same table and same join as the view used (ST_CD + MAJ_CAT). A store x maj-cat the report
        # splits over two rows (332 on 22-Oct, one with DIV and one without) gets them on ONE of its rows only, so a
        # total does not count them twice. Any W_ columns the view itself carries are dropped in favour of these.
        drop_w = [c for c in vcols if c.startswith("W_")]
        wsel, w_as_of, wtab = "", None, W_SNAPSHOT
        try:
            cur.execute(f"DESC TABLE {W_SNAPSHOT}")
            wsrc = [r[0].upper() for r in cur.fetchall() if r[0].upper() not in ("ST_CD", "MAJ_CAT", "AS_OF", "LOADED_AT")]
            cur.execute(f"SELECT MAX(AS_OF), COUNT(TD__GP_PSF) + COUNT(L30D__AVG_AREA) FROM {W_SNAPSHOT}")
            w_as_of, w_filled = cur.fetchone()
            if not w_filled:   # 22-Dec-2026: the snapshot is there but empty (see W_VIEW) - read DFS's view instead
                vs = _w_view_source(cur)
                if vs:
                    wtab, wsrc, w_as_of = vs
                    log.info("ST-MJ explorer: %s is empty - day-trend averages read from %s (as of %s)", W_SNAPSHOT, W_VIEW, w_as_of)
            wsel = "".join(f', IFF(q._RN = 1, w."{c}", NULL) AS "W_{c}"' for c in wsrc)
        except Exception as e:  # noqa: BLE001 - snapshot missing or not readable: build without the averages
            log.warning("ST-MJ explorer: day-trend averages left out (%s)", e)
        wjoin = (f" LEFT JOIN {wtab} w ON w.ST_CD = TRIM(q.ST_CD) AND w.MAJ_CAT = TRIM(q.MAJ_CAT)" if wsel else "")
        # PLAN STORE LIVE / DISP VS SALE (see PLAN_SRC): the view's L_ / D_ columns, filled from AKS_GOLD
        psel = ""
        for pre, (pview, vscale) in PLAN_SRC.items():
            try:
                cur.execute(f"DESC VIEW {pview}")
                meas = {r[0].upper() for r in cur.fetchall()} - PLAN_KEYS
            except Exception as e:  # noqa: BLE001 - grant missing: those columns stay as the view has them
                log.warning("ST-MJ explorer: %s not readable, its columns left as the view has them (%s)", pview, e)
                continue
            want = []
            for c in vlist:
                m = re.match(rf"^{pre}_(\d{{6}})__(.+)$", c)
                if m and m.group(2) in meas:
                    want.append((c, int(m.group(1)), m.group(2)))
            if not want:
                continue
            al = f"p{pre.lower()}"
            piv = ", ".join(f'MAX(IFF(MONTH_ID = {mo}, "{me}"'
                            f'{f" * {vscale}" if vscale != 1 and me.endswith("_V") else ""}, NULL)) AS "{c}"'
                            for c, mo, me in want)
            # 23-Dec-2026 (user: "ST-FLR INST GND is empty in all reports"): DFS's floor day-trend view lost FLR-INSTALLED_FIX
            # on 17-Dec, so Z_NOW__FLR_INSTALLED_FIX is blank. The store's installed gondolas (MRST one-liner, the Excel's
            # ST-FLR INST GND) are DISP VS SALE's ST_INSTALLED_FIX - one value per store - read in this same pass of the view:
            # D__ST_INSTALLED_FIX on every row of the store (latest month of the read)
            if pre == "D" and "ST_INSTALLED_FIX" in meas:
                mo_last = max(w[1] for w in want)
                piv += (f', MAX(MAX(IFF(MONTH_ID = {mo_last}, ST_INSTALLED_FIX, NULL))) OVER (PARTITION BY TRIM(ST_CD))'
                        ' AS "D__ST_INSTALLED_FIX"')
            wjoin += (f" LEFT JOIN (SELECT TRIM(ST_CD) AS P_ST, TRIM(MAJ_CAT) AS P_MC, {piv} FROM {pview}"
                      f" WHERE MONTH_ID IN ({', '.join(map(str, sorted({w[1] for w in want})))}) GROUP BY 1, 2) {al}"
                      f" ON {al}.P_ST = TRIM(q.ST_CD) AND {al}.P_MC = TRIM(q.MAJ_CAT)")
            psel += "".join(f', COALESCE(q."{c}", IFF(q._RN = 1, {al}."{c}", NULL))::FLOAT AS "{c}"' for c, _m, _e in want)
            if pre == "D" and "ST_INSTALLED_FIX" in meas:
                psel += f', {al}."D__ST_INSTALLED_FIX"::FLOAT AS "D__ST_INSTALLED_FIX"'
            drop_w += [c for c, _m, _e in want]
        # FLOOR FAMILY (19-Nov-2026, user: "add floor family in st-mj explorer and st-article explorer"): DFS's Z_ columns
        # are the store's FLOOR figures (BRONZE.MIS_DT_ST_FLR_TR_WIN joined on the floor set SLV_SP_FLOOR_DIV gives the
        # row's ST_CD + DIV) - the same value on every maj-cat of that floor. Z__FID numbers each store x floor set (the
        # view's own join) and Z__PID each store x maj-cat, so the catalogue counts a floor / a pair once in a total.
        zsel = (", zf.ZF_FLR AS Z__FLR, IFF(zf.ZF_FLR IS NULL, NULL, DENSE_RANK() OVER (ORDER BY UPPER(TRIM(q.ST_CD)), zf.ZF_FLR))::NUMBER(38, 0) AS Z__FID"
                ", DENSE_RANK() OVER (ORDER BY UPPER(TRIM(q.ST_CD)), UPPER(TRIM(q.MAJ_CAT)))::NUMBER(38, 0) AS Z__PID")
        wjoin += (" LEFT JOIN (SELECT UPPER(TRIM(ST_CD)) AS ZF_ST, UPPER(TRIM(DIV)) AS ZF_DIV, LISTAGG(DISTINCT TRIM(FL), ',')"
                  " WITHIN GROUP (ORDER BY TRIM(FL)) AS ZF_FLR FROM V2RETAIL.AKS_SILVER.SLV_SP_FLOOR_DIV WHERE TRIM(NVL(FL, '')) <> ''"
                  " GROUP BY 1, 2) zf ON zf.ZF_ST = UPPER(TRIM(q.ST_CD)) AND zf.ZF_DIV = UPPER(TRIM(q.DIV))")
        wsel += zsel
        excl = ", ".join(['_RN'] + [f'"{c}"' for c in drop_w])
        src = (f"(SELECT q0.*, ROW_NUMBER() OVER (PARTITION BY q0.ST_CD, q0.MAJ_CAT ORDER BY q0.DIV NULLS LAST,"
               f" q0.SUB_DIV NULLS LAST, q0.SEG NULLS LAST) AS _RN FROM ({body}) q0)")
        cur.execute(f"CREATE OR REPLACE TABLE {T_DATA}_NEW AS SELECT {sm_sel + ', ' if add else ''}q.* EXCLUDE ({excl}){psel}{wsel}"
                    f" FROM {src} q"
                    f" LEFT JOIN (SELECT TRIM(ST_CD) AS SM_ST, {', '.join(add) or 'NULL AS X'} FROM {STORE_MASTER}"
                    f" QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1) sm"
                    f" ON sm.SM_ST = TRIM(q.ST_CD){wjoin}"
                    + " ORDER BY q.MAJ_CAT, q.ST_CD")
        cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD) FROM {T_DATA}_NEW")
        n, n_st = cur.fetchone()
        # GUARD: DFS republishes the view on every save of the report, and on 23-Oct-2026 a save left it filtered to one
        # store for a while (ST_CD IN ('HD22')) - a build in that window made an 872-row table. A build that has less
        # than half the rows or stores of the last good one is not swapped in; the previous table stays.
        cur.execute(f"SHOW TABLES LIKE 'STMJ_EXP' IN SCHEMA {SCH}")
        if cur.fetchone():
            cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD) FROM {T_DATA}")
            p_n, p_st = cur.fetchone()
            if p_n and (n < 0.5 * p_n or n_st < 0.5 * p_st):
                cur.execute(f"DROP TABLE IF EXISTS {T_DATA}_NEW")
                raise RuntimeError(f"the ST-MJ view gave {n:,} rows / {n_st} stores against {p_n:,} / {p_st} in the table"
                                   f" now - it looks filtered (DFS republishing the report?). Kept the previous table;"
                                   f" the next build tries again.")
        cur.execute(f"SHOW TABLES LIKE 'STMJ_EXP' IN SCHEMA {SCH}")
        if cur.fetchone():
            cur.execute(f"ALTER TABLE {T_DATA} SWAP WITH {T_DATA}_NEW")
            cur.execute(f"DROP TABLE {T_DATA}_NEW")
        else:
            cur.execute(f"ALTER TABLE {T_DATA}_NEW RENAME TO {T_DATA}")
        secs = int(time.time() - t0)
        cur.execute(f"UPDATE {T_META} SET STATUS = 'OK', FINISHED_AT = {NOW_IST}, ROWS_N = %s, SECONDS = %s, W_AS_OF = %s"
                    f" WHERE BUILD_ID = %s", (n, secs, w_as_of, bid))
        _META_CACHE["val"] = None
        return {"as_of": as_of, "rows": n, "seconds": secs}
    except Exception as e:
        log.exception("ST-MJ explorer build failed")
        if bid is not None:
            try:
                conn.cursor().execute(f"UPDATE {T_META} SET STATUS = 'FAILED', FINISHED_AT = {NOW_IST}, SECONDS = %s,"
                                      f" ERROR = %s WHERE BUILD_ID = %s", (int(time.time() - t0), str(e)[:4000], bid))
            except Exception:  # noqa: BLE001
                pass
        raise
    finally:
        conn.close()


_thread = {"t": None}
GATE_OBJECTS = (T_META, "V2RETAIL.BRONZE.MIS_LOAD_RUN", SRC_VIEW, W_SNAPSHOT)
IDLE_OUTCOMES = {"up_to_date", "outside_hours", "no_load_found", "waiting_for_load"}


def tick() -> dict:
    """Worker job (every 10 min). Asks first, without a warehouse, whether the build table, the MIS load log, the
    source view or the window snapshot changed since the last check that found nothing to do; only then opens an
    AKS_WH_XS session (_tick_full). Before, every tick woke the warehouse around the clock."""
    from ..data import wake_gate
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"building": True}
    in_hours = 5 <= datetime.now(IST).hour < 15
    skip, toks = wake_gate.check("stmj_explorer", GATE_OBJECTS, in_hours)
    if skip:
        return {"no_change": True}
    out = _tick_full()
    if IDLE_OUTCOMES & set(out):
        wake_gate.idle("stmj_explorer", toks, in_hours)
    else:
        wake_gate.busy("stmj_explorer")
    return out


def _tick_full() -> dict:
    """Start a build in the background when a newer day is loaded, data was reloaded, or one was asked for."""
    t = _thread["t"]
    if t is not None and t.is_alive():
        return {"building": True}
    hour = datetime.now(IST).hour
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        cur.execute(f"SELECT STATUS, AS_OF, STARTED_AT, REQUESTED_BY, BUILD_ID FROM {T_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
        last = cur.fetchone()
        requested = last is not None and last[0] == "REQUESTED"
        if last is not None and last[0] == "BUILDING":
            cur.execute(f"SELECT DATEDIFF(minute, STARTED_AT, {NOW_IST}) FROM {T_META} WHERE BUILD_ID = %s", (last[4],))
            if cur.fetchone()[0] < 180:
                return {"building_elsewhere": True}
            cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', ERROR = 'stopped answering (worker restarted?)'"
                        f" WHERE BUILD_ID = %s", (last[4],))
        cur.execute(f"SELECT AS_OF, STARTED_AT FROM {T_META} WHERE STATUS = 'OK' ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
        ok = cur.fetchone()
        if not requested and ok is not None and not (5 <= hour < 15):
            return {"outside_hours": True}
        # a failed build is retried at most once an hour, so a missing grant does not run the query every 10 min
        if not requested and last is not None and last[0] == "FAILED":
            cur.execute(f"SELECT DATEDIFF(minute, STARTED_AT, {NOW_IST}) FROM {T_META} WHERE BUILD_ID = %s", (last[4],))
            if cur.fetchone()[0] < 60:
                return {"failed_recently": True}
        cur.execute(LOAD_STATE_SQL)
        ready, finish_ist, running = cur.fetchone()
        if running and not requested:
            return {"waiting_for_load": True}
        if ready is None:
            return {"no_load_found": True}
        # also when DFS republished the view (new columns) or reloaded the window-averages snapshot after our build
        cur.execute("SELECT CONVERT_TIMEZONE('Asia/Kolkata', MAX(LAST_ALTERED))::TIMESTAMP_NTZ FROM V2RETAIL.INFORMATION_SCHEMA.TABLES"
                    " WHERE (TABLE_SCHEMA, TABLE_NAME) IN (('SILVER', %s), ('BRONZE', %s))",
                    (SRC_VIEW.split(".")[-1], W_SNAPSHOT.split(".")[-1]))
        src_changed = cur.fetchone()[0]
        need = (requested or ok is None or ready > ok[0] or (finish_ist is not None and finish_ist > ok[1])
                or (src_changed is not None and src_changed > ok[1]))
        if need:
            _hold = rebuild_guard(requested, ok, ready, finish_ist, src_changed)
            if _hold:
                return _hold
        # 17-Nov-2026 (user: "already decided the schedule time - why is a rebuild going on?" - reports are rebuilt before
        # 07:30 IST): from 07:30 only a NEW day's data or a manual Rebuild starts a build; a DFS view republish, a reload
        # or an ST-MJ rebuild later in the day waits for the next morning's build
        _now = datetime.now(IST)
        if need and not requested and ok is not None and (_now.hour, _now.minute) >= (7, 30) and not ready > ok[0]:
            return {"up_to_date": ok[0].isoformat(), "after_0730": True}
        if not need:
            return {"up_to_date": ok[0].isoformat()}
        who = last[3] if requested else "schedule"
        if requested:
            cur.execute(f"DELETE FROM {T_META} WHERE BUILD_ID = %s", (last[4],))
    finally:
        conn.close()
    as_of = ready.isoformat()
    th = threading.Thread(target=_bg_build, args=(as_of, who), name="stmj-explorer-build", daemon=True)
    _thread["t"] = th
    th.start()
    return {"started": as_of, "by": who}


def _bg_build(as_of, who):
    try:
        r = build(as_of, who)
        print("ST-MJ explorer built: %s" % r, flush=True)
    except Exception as e:  # noqa: BLE001
        print("ST-MJ explorer build FAILED: %s" % e, flush=True)
        return
    try:   # the MR-ST NIKHIL columns' snapshot of this build (24-Dec-2026); a failure here leaves the build as it is
        n = _mrst_scm.snapshot(_connect, _meta(True)["ready"])
        print("MRST-SCM snapshot: %s rows" % n, flush=True)
    except Exception as e:  # noqa: BLE001
        print("MRST-SCM snapshot failed: %s" % e, flush=True)


# ══ API: the shared explorer engine (pulse/modules/mis_explorer_engine.py) ══════════════════════════════════
# always read, for the masthead tiles (not columns unless the admin also picked them)
TILE_SQL = {"T_SALE_V": "SUM(S_MTD__SALE_V)", "T_SALE_Q": "SUM(S_MTD__SALE_Q)", "T_GM_V": "SUM(S_MTD__GM_V)",
            "T_STK_Q": f"SUM({TOTAL_STK_Q})", "T_L4W_Q": "SUM(S_LAST_4WEEK__SALE_Q)"}


def _rebuild(ctx):
    """Ask the worker to rebuild now (it picks the request up within a minute)."""
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        cur.execute(f"SELECT STATUS FROM {T_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
        r = cur.fetchone()
        if r and r[0] in ("BUILDING", "REQUESTED"):
            return {"queued": False, "status": r[0]}
        cur.execute(f"INSERT INTO {T_META} (STATUS, REQUESTED_BY, STARTED_AT, HOST) SELECT 'REQUESTED', %s, {NOW_IST}, %s",
                    (ctx.emp_code, HOST))
    finally:
        conn.close()
    with db.tx() as c:
        c.execute("select 1 from ops.job_request where job_code = %s and claimed_at is null", (JOB,))
        if not c.fetchone():
            c.execute("insert into ops.job_request (job_code, requested_by) values (%s, %s)", (JOB, ctx.user_id))
    _META_CACHE["val"] = None
    return {"queued": True}


ENGINE = Explorer(
    key="stmj", prefix="/api/v1/mis/stmj-explorer", name="ST-MJ Explorer", read=_read, connect=_connect, meta=_meta,
    source=lambda ready: T_DATA, source_label=SRC_VIEW, levels=LEVELS, presets=PRESETS, cfg_table=T_CFG,
    default_cols=DEFAULT_COLS, tile_sql=TILE_SQL, grain=["ST_CD", "MAJ_CAT"],
    first_dims=[("ST_CD", "Store"), ("ST_NM", "Store name"), ("MAJ_CAT", "Maj-cat")],
    search=["ST", "MAJ_CAT", "SUB_DIV", "DIV", "REG"], rank_sql="SUM(S_MTD__SALE_V)", sort_re=r"^S_\w+__SALE_V$",
    file_stem="ST_MJ", rebuild=_rebuild,
    # 23-Nov-2026 LINKED COLUMNS: shows ST-ARTICLE's columns (PULSE.XLINK_START_ST_MJ) and is a source for Display / Sales
    # Gap (PULSE.XLINK_STMJ_ST_MJ). STMJ_EXP has no date column - its day is the build's as-of. 82 store x maj-cats are
    # split over two rows (one with DIV, one without - 22-Nov-2026): the linked values go on the build's _RN = 1 row.
    link_keys={"ST": "ST_CD", "MJ": "MAJ_CAT"}, link_grain=["ST", "MJ"],
    link_rank="DIV NULLS LAST, SUB_DIV NULLS LAST, SEG NULLS LAST", link_gate=(T_META,))
router = ENGINE.router

# 24-Dec-2026 (Nikhil: preset "MR-ST NIKHIL" = the MR-ST-TTL-SCM Excel): the Excel's missing columns (MS_*), on this page only -
# _meta / _catalogue above stay as they are for the reports built on them
from . import mis_mrst_scm as _mrst_scm  # noqa: E402
_mrst_scm.attach(ENGINE)
