"""Day Wise Trend Explorer (V2Pulse MIS, 10-Nov-2026): DFS's Day Wise Sale & Stock Trend, VERTICAL - the periods are rows.

DFS (sale-plan ml-engine/app/routes/sf_day_trend.py, ported as pulse/mis_engine/routes/sf_day_trend.py) shows one block
of columns per day, at most 31 days, side by side. The planners asked for the same data with the TIME as a hierarchy
of rows - Year › Quarter › Month › Week › Day, plus Festival and Season - in the explorer grid (tree / detail, drill
path, group by, presets, formatting, Excel), so this is an Explorer spec on pulse/modules/mis_explorer_engine.py over

    V2RETAIL.PULSE.DT_TREND_EXP     one row per STORE x VARIANT ARTICLE x DAY, 1-Apr-2025 .. the as-of day

THE NUMBERS. Sale is DFS's day-wise fact (BRONZE.DAY_WISE_ST_VAR_SALE, the same rows its Day Wise Trend adds up):
sale Q / V, GM V, discount V per store x article x day - they add up across days, so every period (a week, a month,
Diwali) is the plain sum of its days. Checked 10-Nov-2026: HB09 1-9 Nov = Rs 1,71,59,865 here, ST-ARTICLE MTD
Rs 1,71,51,018.

STOCK IS THE AS-OF DAY ONLY - a choice forced by size, not a shortcut: BRONZE.DAY_WISE_ST_VAR_STOCK holds ~2 crore store
x article pairs EVERY day (203 crore rows / 57 GB for 81 days), so a day-wise stock history at article grain would be
2 crore rows a day. The as-of day's position (per tag group, below) sits on that day's rows: any total - a store, a
maj-cat, a month - shows the position on the as-of day. Tags as DFS names them: 0001 / 0006, ET store stock (0001 0002
0004 0005 0006 0017), in transit to the store (0099 at STORE plants), packed for it (DH24/DW01/F_HUB/G_HUB PRD), total.

THE CALENDAR. Day, Week (V2's fiscal week: FY Apr-Mar, week 1 = 1-Apr to the first Sunday, then Monday-Sunday - the
store calendar's FY_FY_WK), Month (calendar month), Quarter (FY quarter Apr-Jun ...), Year (FY) are stamped on every row
at build. FESTIVAL and SEASON have no source anywhere (DFS's calendar columns are empty), so an MIS admin keeps them on
the page (PULSE.DT_TREND_FESTIVAL / DT_TREND_SEASON: a name and a from / to date, every year its own row); they are
joined at query time through PULSE.VW_DT_TREND_CAL, so an edit shows at once without a rebuild.

Build: job dt_trend_explorer_build, every 10 min 05:00-15:00 IST once a new all-store load shows in MIS_LOAD_RUN, a full
CTAS into DT_TREND_EXP_NEW and a swap (guards as the other explorers).
"""
import collections
import json
import logging
import re
import threading
import time
from datetime import date, datetime

from fastapi import Depends, HTTPException
from pydantic import BaseModel

from .. import db
from ..iam.context import Ctx
from ..web import require
from .mis_explorer_engine import ADMIN, VIEW, Explorer, make_reader
from .mis_st_art_explorer import LEVELS as ART_LEVELS
from .mis_stmj_explorer import STORE_ATTRS, STORE_MASTER
from .mis_var_explorer import HOST, IST, LOAD_STATE_SQL, NOW_IST, rebuild_guard

log = logging.getLogger("pulse.dt_trend_explorer")
SCH = "V2RETAIL.PULSE"
TABLE = "DT_TREND_EXP"
T_DATA, T_META, T_CFG = f"{SCH}.{TABLE}", f"{SCH}.{TABLE}_META", f"{SCH}.{TABLE}_CONFIG"
T_FEST, T_SSN, V_CAL = f"{SCH}.DT_TREND_FESTIVAL", f"{SCH}.DT_TREND_SEASON", f"{SCH}.VW_DT_TREND_CAL"
SALE_TBL = "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_SALE"
STOCK_TBL = "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK"
PROD_TBL = "V2RETAIL.AKS_SILVER.SLV_PRODUCT_MASTER_SNAP"
# SPACE & STR (16-Nov-2026, user: "DFS Day Wise Trend got new KPIs - add them"): DFS sf_day_trend.py (13-Nov-2026) prices
# area per piece = store master AVG_AREA_PER_FIX / SLV_DIM_PRODUCT DENSITY_7FT (MAJ_CAT) and works PSF / STR / averages
# from DAILY stock of the picked tags (DFS default 0001 + 0006) over at most 31 days. Daily stock at article grain is
# ~1.3 crore rows a day, so it lives in its own table, DT_TREND_KPI (the last 31 days: sale + daily stock + area, one
# row per store x article x day), read only by a query that shows one of these columns - every other query keeps the
# lean DT_TREND_EXP.
DIM_PRODUCT = "V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT"
KPI_TABLE = "DT_TREND_KPI"
T_KPI = f"{SCH}.{KPI_TABLE}"
KPI_DAYS = 31
# GND & FLOOR (19-Nov-2026, user: "DFS Day Wise Trend added new KPIs - not in V2Pulse"; DFS commit 5400b33): the store's
# latest gondola entry per maj-cat (RETAIL_HUB.GONDOLA_ACTUALS ACTUAL_NEW / BIG_SIZE_GND), the space plan's floors for the
# maj-cat's division (AKS_SILVER.SLV_SP_FLOOR_DIV + SLV_SP_STORE_FLOOR: fixtures, floor area) and FINAL AREA's floor cap
# (MIN(1, floor area / the floor's L30D AVG-AREA demand)) - DFS's own lookups, one row per store x maj-cat in DT_TREND_GND,
# refreshed by every build after the KPI table and joined at query time only when such a column is shown. CURRENT
# snapshots (no day history), so a total counts each store x maj-cat (gondola) / store x floor (fixtures, area) ONCE.
GND_TABLE = "DT_TREND_GND"
T_GND = f"{SCH}.{GND_TABLE}"
GND_IDS = ("GN__ACTUAL_NEW", "GN__BIG_SIZE_GND", "GN__FLR_FIX", "GN__FLR_AREA", "SP__FINAL_AREA")
KPI_TAGS = ("0001", "0006")
FROM_DT = "2025-04-01"                # the day-wise sale fact starts here
CAL_TO = "2028-03-31"
JOB = "dt_trend_explorer_build"
WAKE_KEY = "dt_trend_explorer"
SRC_LABEL = "BRONZE.DAY_WISE_ST_VAR_SALE + DAY_WISE_ST_VAR_STOCK (DFS day-wise facts)"

ET_TAGS = ("0001", "0002", "0004", "0005", "0006", "0017")
PRD_TAGS = ("DH24_PRD", "DW01_PRD", "F_HUBPRD", "G_HUBPRD")

# ── the levels: TIME first (a hierarchy of its own on the page), then the ST-ARTICLE Explorer's store / product levels
TIME_LEVELS = [
    ("FY", ("Year (FY)", "FY_LBL", None)),
    ("QTR", ("Quarter", "QTR_LBL", None)),
    ("MON", ("Month", "MON_LBL", "MON_NM")),
    ("WK", ("Week", "WK_LBL", "WK_NM")),
    ("DAY", ("Day", "DAY_LBL", "DAY_NM")),
    ("FEST", ("Festival", "FESTIVAL", None)),
    ("FEST_YR", ("Festival × year", "FEST_YR", None)),
    ("SSN_W", ("Season", "SEASON", None)),
    ("SSN_YR", ("Season × year", "SEASON_YR", None)),
]
LEVELS = collections.OrderedDict(TIME_LEVELS + list(ART_LEVELS.items()))
CAL_COLS = ["FESTIVAL", "FEST_YR", "SEASON", "SEASON_YR"]     # joined at query time (VW_DT_TREND_CAL)
PRESETS = {"store": ["FY", "MON", "WK", "DAY"], "product": ["MON", "MAJ_CAT", "GEN_ART", "ART"]}
DEFAULT_COLS = ["SALE_Q", "SALE_V", "GM_V", "X__GM_PCT", "DISCOUNT_V", "X__ASP", "STK_TOT_Q", "STK_TOT_V"]
TILE_SQL = {"T_SALE_V": "SUM(SALE_V)", "T_SALE_Q": "SUM(SALE_Q)", "T_GM_V": "SUM(GM_V)", "T_STK_Q": "SUM(STK_TOT_Q)"}

_read, _connect = make_reader("mis-dt-trend-explorer")
_META_CACHE = {"at": 0.0, "val": None}


def _ensure_meta(cur):
    cur.execute(f"CREATE TABLE IF NOT EXISTS {T_META} (BUILD_ID NUMBER AUTOINCREMENT, AS_OF DATE, STATUS VARCHAR,"
                f" REQUESTED_BY VARCHAR, STARTED_AT TIMESTAMP_NTZ, FINISHED_AT TIMESTAMP_NTZ, ROWS_N NUMBER,"
                f" SECONDS NUMBER, ERROR VARCHAR, HOST VARCHAR)")


def _ensure_calendar(cur):
    """The admin's festival and season tables and the one-row-per-day view the explorer joins (no-op when there)."""
    for t in (T_FEST, T_SSN):
        cur.execute(f"CREATE TABLE IF NOT EXISTS {t} (NAME VARCHAR, FROM_DT DATE, TO_DT DATE, UPDATED_BY VARCHAR,"
                    f" UPDATED_AT TIMESTAMP_NTZ)")
    cur.execute(f"""CREATE OR REPLACE VIEW {V_CAL} AS
WITH d AS (SELECT DATEADD(day, ROW_NUMBER() OVER (ORDER BY SEQ4()) - 1, '{FROM_DT}'::DATE) AS CAL_DATE
             FROM TABLE(GENERATOR(ROWCOUNT => 1500)) QUALIFY CAL_DATE <= '{CAL_TO}'::DATE),
     f AS (SELECT d.CAL_DATE, x.NAME, x.FROM_DT FROM d JOIN {T_FEST} x ON d.CAL_DATE BETWEEN x.FROM_DT AND x.TO_DT
           QUALIFY ROW_NUMBER() OVER (PARTITION BY d.CAL_DATE ORDER BY x.FROM_DT, x.NAME) = 1),
     s AS (SELECT d.CAL_DATE, x.NAME, x.FROM_DT FROM d JOIN {T_SSN} x ON d.CAL_DATE BETWEEN x.FROM_DT AND x.TO_DT
           QUALIFY ROW_NUMBER() OVER (PARTITION BY d.CAL_DATE ORDER BY x.FROM_DT, x.NAME) = 1)
SELECT d.CAL_DATE,
       NVL(f.NAME, 'No festival') AS FESTIVAL, IFF(f.NAME IS NULL, 'No festival', f.NAME || ' ' || YEAR(f.FROM_DT)) AS FEST_YR,
       NVL(s.NAME, 'No season') AS SEASON, IFF(s.NAME IS NULL, 'No season', s.NAME || ' ' || YEAR(s.FROM_DT)) AS SEASON_YR
  FROM d LEFT JOIN f ON f.CAL_DATE = d.CAL_DATE LEFT JOIN s ON s.CAL_DATE = d.CAL_DATE""")


# ── the catalogue: what the grid can show, each as the SQL a group adds it up with ──
def _catalogue(cols):
    have = set(cols)

    def it(cid, label, fmt, sql):
        # a column shows only when the table has every column its SQL adds up
        need = [c for c in re.findall(r"\b([A-Z][A-Z0-9_]+)\b", sql)
                if c not in ("SUM", "NULLIF", "COUNT", "DISTINCT", "IFF", "NULL", "DT", "NVL")]
        return {"id": cid, "label": label, "fmt": fmt, "sql": sql} if all(c in have for c in need) else None
    sale = [it("SALE_Q", "Sale Q", "q", "SUM(SALE_Q)"), it("SALE_V", "Sale V", "v", "SUM(SALE_V)"),
            it("GM_V", "GM V", "v", "SUM(GM_V)"), it("DISCOUNT_V", "Disc V", "v", "SUM(DISCOUNT_V)"),
            it("X__GM_PCT", "GM %", "p", "SUM(GM_V) / NULLIF(SUM(SALE_V), 0) * 100"),
            it("X__DISC_PCT", "Disc %", "p", "SUM(DISCOUNT_V) / NULLIF(SUM(SALE_V) + SUM(DISCOUNT_V), 0) * 100"),
            it("X__ASP", "ASP", "x", "SUM(SALE_V) / NULLIF(SUM(SALE_Q), 0)"),
            it("X__DAYS", "Days sold", "q", "COUNT(DISTINCT IFF(SALE_Q <> 0, DT, NULL))"),
            it("X__AVG_SALE_Q", "Avg sale Q / day sold", "x", "SUM(SALE_Q) / NULLIF(COUNT(DISTINCT IFF(SALE_Q <> 0, DT, NULL)), 0)"),
            it("X__AVG_SALE_V", "Avg sale V / day sold", "v", "SUM(SALE_V) / NULLIF(COUNT(DISTINCT IFF(SALE_Q <> 0, DT, NULL)), 0)")]
    stock = []
    for k, lab in (("0001", "0001"), ("0006", "0006"), ("ET", "Store stock (ET)"), ("TRANSIT", "In transit (0099)"),
                   ("PRD", "Packed for store (PRD)"), ("TOT", "Total store stock")):
        stock += [it(f"STK_{k}_Q", f"{lab} Q", "q", f"SUM(STK_{k}_Q)"), it(f"STK_{k}_V", f"{lab} V", "v", f"SUM(STK_{k}_V)")]
    stock.append(it("X__ST_PCT", "Sell-thru %", "p", "SUM(SALE_Q) / NULLIF(SUM(SALE_Q) + SUM(STK_TOT_Q), 0) * 100"))
    # DFS's Day Wise Trend KPIs. A DAY row is DFS's day value exactly; a longer period (week, month ...) is the period's
    # sale over the sum of its daily areas (PSF), stock over cost of sale (STR), and averages over its days
    cogs = "(NVL(SUM(SALE_V), 0) - NVL(SUM(GM_V), 0))"
    space = [it("SP__STK_Q", "TOTAL-STK-Q (day)", "q", "SUM(DSTK_Q)"), it("SP__STK_V", "TOTAL-STK-V (day)", "v", "SUM(DSTK_V)"),
             it("SP__AVG_SALE_Q", "AVG-SALE-Q", "x", "SUM(SALE_Q) / NULLIF(COUNT(DISTINCT DT), 0)"),
             it("SP__AVG_SALE_V", "AVG-SALE-V", "v", "SUM(SALE_V) / NULLIF(COUNT(DISTINCT DT), 0)"),
             it("SP__AVG_GM_V", "AVG-GM-V", "v", "SUM(GM_V) / NULLIF(COUNT(DISTINCT DT), 0)"),
             it("SP__AVG_STK_Q", "AVG-STK-Q", "x", "SUM(DSTK_Q) / NULLIF(COUNT(DISTINCT IFF(DSTK_Q > 0, DT, NULL)), 0)"),
             it("SP__AVG_STK_V", "AVG-STK-V", "v", "SUM(DSTK_V) / NULLIF(COUNT(DISTINCT IFF(DSTK_V > 0, DT, NULL)), 0)"),
             it("SP__AVG_AREA", "AVG-AREA", "x", "SUM(SP_AREA) / NULLIF(COUNT(DISTINCT IFF(SP_AREA > 0, DT, NULL)), 0)"),
             it("SP__SALE_PSF", "SALE-PSF", "x", "IFF(SUM(SP_AREA) > 0, NVL(SUM(HSALE_V), 0) / SUM(SP_AREA), NULL)"),
             it("SP__GP_PSF", "GP-PSF", "x", "IFF(SUM(SP_AREA) > 0, NVL(SUM(HGM_V), 0) / SUM(SP_AREA), NULL)"),
             it("SP__STK_PSF", "STK-PSF", "x", "IFF(SUM(SP_AREA) > 0, NVL(SUM(HSTK_V), 0) / SUM(SP_AREA), NULL)"),
             it("SP__STR", "STR", "x", f"IFF({cogs} <> 0, NVL(SUM(DSTK_V), 0) / NULLIF({cogs}, 0), NULL)")]
    # FINAL AREA (DFS): AVG-AREA with each row's area scaled by its floor's cap, so a floor never holds more than its area
    if "SP_AREA" in have:
        space.append({"id": "SP__FINAL_AREA", "label": "FINAL-AREA", "fmt": "x",
                      "sql": "SUM(SP_AREA * G_CAP) / NULLIF(COUNT(DISTINCT IFF(SP_AREA > 0, DT, NULL)), 0)"})

    # GND & FLOOR (see GND_TABLE): each store x maj-cat's gondola / each store x floor set's fixtures and area ONCE in a
    # total. The snapshot carries code = key id x 1e9 + value x 1000 (one value per key), so SUM(DISTINCT code) minus
    # SUM(DISTINCT id) x 1e9 is the distinct keys' values x 1000 - fast at 40 crore rows; on one row it is the row's value.
    # (19-Nov-2026: every store's divisions share ONE floor set in the space plan, so a store x floor set = its floors.)
    def once(code, key):
        return f"(SUM(DISTINCT {code}) - SUM(DISTINCT IFF({code} IS NULL, NULL, {key})) * 1000000000) / 1000"
    gnd = [{"id": "GN__ACTUAL_NEW", "label": "GND-ACTUAL_NEW", "fmt": "x", "sql": once("G_NEW_C", "G_GID")},
           {"id": "GN__BIG_SIZE_GND", "label": "GND-BIG_SIZE_GND", "fmt": "x", "sql": once("G_BIG_C", "G_GID")},
           {"id": "GN__FLR_FIX", "label": "FLR-INSTALLED_FIX", "fmt": "x", "sql": once("G_FIX_C", "G_FID")},
           {"id": "GN__FLR_AREA", "label": "FLR-FL_AREA", "fmt": "x", "sql": once("G_AREA_C", "G_FID")}]
    groups = [{"group": g, "cols": [c for c in items if c]}
              for g, items in (("Sale", sale), ("Stock", stock), ("Space & STR · last 31 days (DFS)", space),
                               ("GND & floor · current (DFS)", gnd))]
    groups = [g for g in groups if g["cols"]]
    return {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": list(cols) + CAL_COLS + STORE_AREA_COLS}


def _cal_version():
    try:
        _n, rows = _read(f"SELECT TO_VARCHAR(GREATEST(NVL((SELECT MAX(UPDATED_AT) FROM {T_FEST}), '2000-01-01'),"
                         f" NVL((SELECT MAX(UPDATED_AT) FROM {T_SSN}), '2000-01-01')), 'YYYYMMDDHH24MISS')"
                         # + the row counts: emptying a list moves the version too
                         f" || '-' || (SELECT COUNT(*) FROM {T_FEST}) || '-' || (SELECT COUNT(*) FROM {T_SSN})")
        return rows[0][0] if rows else "0"
    except Exception:  # noqa: BLE001 - not made yet
        return "0"


def _meta(refresh=False):
    """The latest successful build, any build in progress, the catalogue - and the calendar's version in the build id,
    so a festival / season edit makes every cached answer stale at once."""
    if not refresh and _META_CACHE["val"] is not None and time.time() - _META_CACHE["at"] < 60:
        return _META_CACHE["val"]
    try:
        _n, rows = _read(f"SELECT BUILD_ID, AS_OF, STATUS, STARTED_AT, FINISHED_AT, ROWS_N, SECONDS, ERROR, REQUESTED_BY"
                         f" FROM {T_META} ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 20")
    except Exception as e:  # noqa: BLE001
        if "does not exist" in str(e) or "not authorized" in str(e):
            rows = []
        else:
            raise
    keys = ["build_id", "as_of", "status", "started_at", "finished_at", "rows", "seconds", "error", "requested_by"]
    hist = [dict(zip(keys, r)) for r in rows]
    for h in hist:
        for k in ("as_of", "started_at", "finished_at"):
            h[k] = h[k].isoformat() if h[k] is not None and hasattr(h[k], "isoformat") else h[k]
    ok = next((h for h in hist if h["status"] == "OK"), None)
    cat = None
    if ok:
        ok = dict(ok, build_id=f"{ok['build_id']}.{_cal_version()}")
        _n, crow = _read("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE'"
                         " AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION", (TABLE,))
        cat = _catalogue([r[0] for r in crow])
        try:
            _n, kr = _read(f"SELECT MIN(DT), MAX(DT) FROM {T_KPI}")
            if kr and kr[0][0] is not None:
                ok["kpi_from"], ok["kpi_to"] = kr[0][0].isoformat(), kr[0][1].isoformat()
        except Exception:  # noqa: BLE001 - no KPI table yet: the KPI columns read the lean table (blank)
            pass
    val = {"ready": ok, "latest": hist[0] if hist else None, "history": hist[:10], "cat": cat,
           "notices": ["Space & STR columns are DFS's Day Wise Trend KPIs on daily 0001 + 0006 stock for the last 31 days: "
                       "area = (sale Q + stock Q) x area per piece (store AVG_AREA_PER_FIX / maj-cat DENSITY_7FT). A Day row "
                       "is DFS's day value; a week or month row is its sale over the sum of its daily areas, and averages "
                       "over its days. Older days have no daily stock, so these columns are blank there."]}
    _META_CACHE.update(at=time.time(), val=val)
    return val


# ══ the build ═════════════════════════════════════════════════════════════════════════════════════════
def _fy(e):
    return f"IFF(MONTH({e}) >= 4, YEAR({e}), YEAR({e}) - 1)"


def build_sql(as_of: str, kpi: bool = False, d_from: str | None = None, d_to: str | None = None) -> str:
    """The lean table (kpi=False: 1-Apr-2025 .. as-of, stock on the as-of day) or the KPI table (kpi=True: the last
    KPI_DAYS days, plus each day's 0001 + 0006 stock and DFS's area). Both have the same columns in the same order."""
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", as_of):
        raise ValueError(f"bad as-of day {as_of!r}")
    from datetime import timedelta
    d0 = d_from or (date.fromisoformat(as_of) - timedelta(days=KPI_DAYS - 1)).isoformat()
    d1 = d_to or as_of   # the KPI table is filled / topped up in day slices: d0 .. d1 (<= as_of)
    kt = ", ".join(f"'{t}'" for t in KPI_TAGS)
    et = ", ".join(f"'{t}'" for t in ET_TAGS)
    prd = ", ".join(f"'{t}'" for t in PRD_TAGS)
    allk = ", ".join(f"'{t}'" for t in ET_TAGS + PRD_TAGS + ("0099",))

    def stk(name, pred):
        p = f"({pred}) AND f.DT = '{as_of}'"   # the tag columns are the AS-OF position, in both tables
        return (f"SUM(IFF({p}, f.STOCK_Q, NULL)) AS STK_{name}_Q, SUM(IFF({p}, f.STOCK_V, NULL)) AS STK_{name}_V")
    sm_cols = ", ".join(c for c in STORE_ATTRS)
    y, fs = "c.FY_Y", "c.FY_START"
    return f"""
WITH s AS (
  SELECT DT, TRIM(ST_CD) AS ST_CD, ARTICLE_NUMBER, MAX(MAJ_CAT) AS F_MAJ_CAT, MAX(SEG) AS F_SEG, MAX(GEN_ART_NUMBER) AS F_GA,
         MAX(GEN_ART_DESC) AS F_GAD, MAX(COLOR) AS F_CLR, MAX(SIZE_1) AS F_SZ,
         SUM(SALE_Q) AS SALE_Q, SUM(SALE_V) AS SALE_V, SUM(GM_V) AS GM_V, SUM(DISCOUNT_V) AS DISCOUNT_V
    FROM {SALE_TBL} WHERE DT BETWEEN '{d0 if kpi else FROM_DT}' AND '{d1 if kpi else as_of}' GROUP BY 1, 2, 3),
pt AS (SELECT TRIM(ST_CD) AS ST_CD, TRIM(NVL(ST_TYP, '')) AS ST_TYP FROM {STORE_MASTER}
        QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1),
k AS (
  SELECT f.DT, TRIM(f.ST_CD) AS ST_CD, f.ARTICLE_NUMBER, MAX(f.MAJ_CAT) AS F_MAJ_CAT, MAX(f.SEG) AS F_SEG,
         MAX(f.GEN_ART_NUMBER) AS F_GA, MAX(f.GEN_ART_DESC) AS F_GAD, MAX(f.COLOR) AS F_CLR, MAX(f.SIZE_1) AS F_SZ,
         {stk("0001", "f.KPI = '0001'")}, {stk("0006", "f.KPI = '0006'")}, {stk("ET", f"f.KPI IN ({et})")},
         {stk("TRANSIT", "f.KPI = '0099' AND pt.ST_TYP = 'STORE'")}, {stk("PRD", f"f.KPI IN ({prd})")},
         SUM(IFF(f.KPI IN ({kt}), f.STOCK_Q, NULL)) AS DSTK_Q, SUM(IFF(f.KPI IN ({kt}), f.STOCK_V, NULL)) AS DSTK_V
    FROM {STOCK_TBL} f LEFT JOIN pt ON pt.ST_CD = TRIM(f.ST_CD)
   WHERE {f"((f.DT = '{as_of}' AND '{d1}' = '{as_of}' AND f.KPI IN ({allk})) OR (f.DT BETWEEN '{d0}' AND '{d1}' AND f.KPI IN ({kt})))" if kpi
          else f"f.DT = '{as_of}' AND f.KPI IN ({allk})"} GROUP BY 1, 2, 3),
j AS (
  SELECT COALESCE(s.DT, k.DT) AS DT, COALESCE(s.ST_CD, k.ST_CD) AS ST_CD, COALESCE(s.ARTICLE_NUMBER, k.ARTICLE_NUMBER) AS ARTICLE_NUMBER,
         COALESCE(s.F_MAJ_CAT, k.F_MAJ_CAT) AS F_MAJ_CAT, COALESCE(s.F_SEG, k.F_SEG) AS F_SEG, COALESCE(s.F_GA, k.F_GA) AS F_GA,
         COALESCE(s.F_GAD, k.F_GAD) AS F_GAD, COALESCE(s.F_CLR, k.F_CLR) AS F_CLR, COALESCE(s.F_SZ, k.F_SZ) AS F_SZ,
         s.SALE_Q, s.SALE_V, s.GM_V, s.DISCOUNT_V,
         k.STK_0001_Q, k.STK_0001_V, k.STK_0006_Q, k.STK_0006_V, k.STK_ET_Q, k.STK_ET_V, k.STK_TRANSIT_Q, k.STK_TRANSIT_V,
         k.STK_PRD_Q, k.STK_PRD_V,
         IFF(k.ST_CD IS NULL OR k.DT <> '{as_of}', NULL, NVL(k.STK_ET_Q, 0) + NVL(k.STK_TRANSIT_Q, 0) + NVL(k.STK_PRD_Q, 0)) AS STK_TOT_Q,
         IFF(k.ST_CD IS NULL OR k.DT <> '{as_of}', NULL, NVL(k.STK_ET_V, 0) + NVL(k.STK_TRANSIT_V, 0) + NVL(k.STK_PRD_V, 0)) AS STK_TOT_V,
         k.DSTK_Q, k.DSTK_V
    FROM s FULL OUTER JOIN k ON s.DT = k.DT AND s.ST_CD = k.ST_CD AND s.ARTICLE_NUMBER = k.ARTICLE_NUMBER),
c AS (
  SELECT DISTINCT DT, {_fy("DT")} AS FY_Y, DATE_FROM_PARTS({_fy("DT")}, 4, 1) AS FY_START FROM j),
cal AS (
  SELECT DT,
         TO_CHAR(DT, 'YYYY-MM-DD') AS DAY_LBL, TO_CHAR(DT, 'DY') AS DAY_NM,
         'FY' || {y} || '-' || RIGHT(TO_CHAR({y} + 1), 2) || ' W' || LPAD(TO_CHAR(1 + FLOOR((DATEDIFF(day, {fs}, DT) + DAYOFWEEKISO({fs}) - 1) / 7)), 2, '0') AS WK_LBL,
         TO_CHAR(GREATEST({fs}, DATEADD(day, 1 - DAYOFWEEKISO(DT), DT)), 'DD Mon') || ' - '
           || TO_CHAR(LEAST(DATEADD(day, -1, DATEADD(year, 1, {fs})), DATEADD(day, 7 - DAYOFWEEKISO(DT), DT)), 'DD Mon') AS WK_NM,
         TO_CHAR(DT, 'YYYY-MM') AS MON_LBL, TO_CHAR(DT, 'Mon YYYY') AS MON_NM,
         'FY' || {y} || '-' || RIGHT(TO_CHAR({y} + 1), 2) || ' Q' || TO_CHAR(FLOOR(MOD(MONTH(DT) + 8, 12) / 3) + 1) AS QTR_LBL,
         'FY ' || {y} || '-' || RIGHT(TO_CHAR({y} + 1), 2) AS FY_LBL
    FROM c),
sm AS (SELECT TRIM(ST_CD) AS SM_ST, ST_NM, {sm_cols} FROM {STORE_MASTER}
        QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1),
pm AS (SELECT * FROM {PROD_TBL} QUALIFY ROW_NUMBER() OVER (PARTITION BY ARTICLE_NUMBER ORDER BY ARTICLE_NUMBER) = 1),
sp AS (SELECT a.ST_CD, d.MK, DIV0NULL(a.APF, d.DEN) AS PPC
         FROM (SELECT TRIM(ST_CD) AS ST_CD, AVG_AREA_PER_FIX AS APF FROM {STORE_MASTER}
                QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1) a
        CROSS JOIN (SELECT UPPER(TRIM(MAJ_CAT)) AS MK, MAX(DENSITY_7FT) AS DEN FROM {DIM_PRODUCT}
                     WHERE NULLIF(TRIM(MAJ_CAT), '') IS NOT NULL GROUP BY 1) d)
SELECT j.DT, cal.DAY_LBL, cal.DAY_NM, cal.WK_LBL, cal.WK_NM, cal.MON_LBL, cal.MON_NM, cal.QTR_LBL, cal.FY_LBL,
       j.ST_CD, sm.ST_NM, {", ".join("sm." + c for c in STORE_ATTRS)},
       NVL(pm.SEGMENT, j.F_SEG) AS SEG, pm.DIVISION AS DIV, pm.SUB_DIVISION AS SUB_DIV, j.F_MAJ_CAT AS MAJ_CAT,
       pm.MERCHANDISE_CATEGORY_CODE AS MC_CODE, pm.MERCHANDISE_CATEGORY_DESCRIPTION AS MC_DESC,
       j.F_GA AS GEN_ART_NUMBER, NVL(j.F_GAD, pm.GEN_ARTICLE_DESC) AS GEN_ART_DESC, j.ARTICLE_NUMBER,
       pm.ARTICLE_DESCRIPTION AS ARTICLE_DESC, pm.ART_STATUS, pm.ARTICLE_TYPE AS ART_TYPE, pm.NATURE_OF_ARTICLE,
       pm.MERGE_VENDOR_CODE, pm.MERGE_VENDOR_NAME, pm.MRP, NVL(pm.NEW_COLOR_DESC, j.F_CLR) AS NEW_COLOR_DESC,
       NVL(pm.NEW_SIZE_DESC, j.F_SZ) AS NEW_SIZE_DESC, NVL(pm.COLOR, j.F_CLR) AS SAP_COLOR, NVL(pm.SIZE1, j.F_SZ) AS SAP_SIZE,
       pm.NEW_COLOR_CODE, pm.COLOR_CODE, pm.M_FAB_MAIN_MVGR_1, pm.M_FAB_MAIN_MVGR_2, pm.M_FIT, pm.M_PATTERN,
       pm.M_WEAVE_1, pm.M_WEAVE_2, pm.M_WEAVE_3, pm.RANGE_SEGMENT AS REG_SEG, pm.SSN, pm.M_MACRO_MVGR AS MACRO_MVGR,
       pm.M_MAIN_MVGR AS MAIN_MVGR, pm.SUB_CATEGORY_DESCRIPTION, pm.M_AGE_GROUP, pm.M_BUYING_TYPE,
       j.SALE_Q, j.SALE_V, j.GM_V, j.DISCOUNT_V,
       j.STK_0001_Q, j.STK_0001_V, j.STK_0006_Q, j.STK_0006_V, j.STK_ET_Q, j.STK_ET_V, j.STK_TRANSIT_Q, j.STK_TRANSIT_V,
       j.STK_PRD_Q, j.STK_PRD_V, j.STK_TOT_Q, j.STK_TOT_V, '{as_of}'::DATE AS AS_OF_DT,
       {"j.DSTK_Q" if kpi else "NULL::NUMBER(38, 3)"} AS DSTK_Q, {"j.DSTK_V" if kpi else "NULL::NUMBER(38, 3)"} AS DSTK_V,
       {"IFF(sp.PPC > 0, (NVL(j.SALE_Q, 0) + NVL(j.DSTK_Q, 0)) * sp.PPC, NULL)" if kpi else "NULL::FLOAT"} AS SP_AREA,
       {"IFF(sp.PPC > 0, j.SALE_V, NULL)" if kpi else "NULL::NUMBER(38, 3)"} AS HSALE_V,
       {"IFF(sp.PPC > 0, j.GM_V, NULL)" if kpi else "NULL::NUMBER(38, 3)"} AS HGM_V,
       {"IFF(sp.PPC > 0, j.DSTK_V, NULL)" if kpi else "NULL::NUMBER(38, 3)"} AS HSTK_V
  FROM j JOIN cal ON cal.DT = j.DT
  LEFT JOIN sm ON sm.SM_ST = j.ST_CD
  LEFT JOIN pm ON pm.ARTICLE_NUMBER = j.ARTICLE_NUMBER
  {"LEFT JOIN sp ON sp.ST_CD = j.ST_CD AND sp.MK = UPPER(TRIM(j.F_MAJ_CAT))" if kpi else ""}
 ORDER BY j.DT, MAJ_CAT, j.ST_CD"""


def _gnd_sql(as_of):
    """PULSE.DT_TREND_GND - DFS's Day Wise Trend GND / FLR / FINAL AREA lookups (DFS commit 5400b33, 19-Nov-2026), one
    row per store x maj-cat the trend tables hold. Current snapshots (gondola's latest entry, the space plan's floors),
    plus the floor cap for FINAL AREA from the L30D demand ending `as_of`."""
    return f"""CREATE OR REPLACE TABLE {T_GND}_NEW AS
WITH k AS (SELECT DISTINCT TRIM(ST_CD) AS ST_CD, TRIM(MAJ_CAT) AS MAJ_CAT FROM {SCH}.DT_TREND_EXP WHERE MAJ_CAT IS NOT NULL),
cd AS (SELECT UPPER(TRIM(MAJOR_CATEGORY_DESCRIPTION)) AS K, MIN(UPPER(TRIM(DIVISION))) AS DV
         FROM V2RETAIL.AKS_SILVER.SLV_PRODUCT_MASTER_SNAP GROUP BY 1),
g AS (SELECT UPPER(TRIM(STORE_CODE)) AS ST_CD, UPPER(TRIM(MC_DES)) AS MAJ_CAT,
             TRY_TO_DOUBLE(ACTUAL_NEW) AS ACTUAL_NEW, TRY_TO_DOUBLE(BIG_SIZE_GND) AS BIG_SIZE_GND
        FROM V2RETAIL.RETAIL_HUB.GONDOLA_ACTUALS WHERE TRIM(NVL(MC_DES, '')) <> ''
      QUALIFY ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(STORE_CODE)), UPPER(TRIM(MC_DES))
              ORDER BY GREATEST_IGNORE_NULLS(
                IFF(SUBMITTED_AT LIKE '% 1440', TO_TIMESTAMP(TRY_TO_NUMBER(SPLIT_PART(SUBMITTED_AT, ' ', 1), 38, 9)), TRY_TO_TIMESTAMP(REPLACE(SUBMITTED_AT, ' Z', ''))),
                IFF(PHOTO_TAKEN_AT LIKE '% 1440', TO_TIMESTAMP(TRY_TO_NUMBER(SPLIT_PART(PHOTO_TAKEN_AT, ' ', 1), 38, 9)), TRY_TO_TIMESTAMP(REPLACE(PHOTO_TAKEN_AT, ' Z', ''))))
              DESC NULLS LAST, ID DESC) = 1),
df AS (SELECT DISTINCT UPPER(TRIM(ST_CD)) AS ST_CD, UPPER(TRIM(DIV)) AS FL_DIV, TRIM(FL) AS FL
         FROM V2RETAIL.AKS_SILVER.SLV_SP_FLOOR_DIV WHERE TRIM(NVL(FL, '')) <> ''),
sf AS (SELECT UPPER(TRIM(ST_CD)) AS ST_CD, TRIM(FL) AS FL, INSTALLED_FIX, FL_AREA FROM V2RETAIL.AKS_SILVER.SLV_SP_STORE_FLOOR),
fl AS (SELECT ST_CD, FL_DIV, LISTAGG(DISTINCT FL, ',') WITHIN GROUP (ORDER BY FL) AS FLR FROM df GROUP BY 1, 2),
ff AS (SELECT df.ST_CD, df.FL_DIV, SUM(sf.INSTALLED_FIX) AS FIX, SUM(sf.FL_AREA) AS FA,
              ARRAY_AGG(DISTINCT sf.ST_CD || '|' || sf.FL || '|' || NVL(TO_VARCHAR(sf.INSTALLED_FIX), '') || '|' || NVL(TO_VARCHAR(sf.FL_AREA), '')) AS ITEMS
         FROM df JOIN sf ON sf.ST_CD = df.ST_CD AND sf.FL = df.FL GROUP BY 1, 2),
ad AS (SELECT UPPER(TRIM(ST_CD)) AS ST, UPPER(TRIM(MAJ_CAT)) AS MC, DT, SUM(SP_AREA) AS A FROM {SCH}.DT_TREND_KPI
        WHERE DT BETWEEN DATEADD(day, -29, '{as_of}'::DATE) AND '{as_of}'::DATE GROUP BY 1, 2, 3),
aa AS (SELECT ST, MC, SUM(IFF(A > 0, A, 0)) / NULLIF(COUNT_IF(A > 0), 0) AS AA FROM ad GROUP BY 1, 2),
dm AS (SELECT aa.ST, fl.FLR, SUM(aa.AA) AS D FROM aa JOIN cd ON cd.K = aa.MC
         JOIN fl ON fl.ST_CD = aa.ST AND fl.FL_DIV = cd.DV GROUP BY 1, 2)
SELECT b.*,
       IFF(b.G_ACTUAL_NEW IS NULL, NULL, b.G_GID * 1000000000 + ROUND(b.G_ACTUAL_NEW * 1000)::NUMBER(38, 0)) AS G_NEW_C,
       IFF(b.G_BIG_SIZE_GND IS NULL, NULL, b.G_GID * 1000000000 + ROUND(b.G_BIG_SIZE_GND * 1000)::NUMBER(38, 0)) AS G_BIG_C,
       IFF(b.G_FL_FIX IS NULL OR b.G_FID IS NULL, NULL, b.G_FID * 1000000000 + ROUND(b.G_FL_FIX * 1000)::NUMBER(38, 0)) AS G_FIX_C,
       IFF(b.G_FL_AREA IS NULL OR b.G_FID IS NULL, NULL, b.G_FID * 1000000000 + ROUND(b.G_FL_AREA * 1000)::NUMBER(38, 0)) AS G_AREA_C
  FROM (
SELECT k.ST_CD, k.MAJ_CAT, cd.DV AS G_DIV, fl.FLR AS G_FLR,
       DENSE_RANK() OVER (ORDER BY UPPER(k.ST_CD), UPPER(k.MAJ_CAT))::NUMBER(38, 0) AS G_GID,
       IFF(fl.FLR IS NULL, NULL, DENSE_RANK() OVER (ORDER BY UPPER(k.ST_CD), fl.FLR NULLS LAST))::NUMBER(38, 0) AS G_FID,
       IFF(g.ST_CD IS NULL, NULL, UPPER(k.ST_CD) || '|' || UPPER(k.MAJ_CAT) || '|' || NVL(TO_VARCHAR(g.ACTUAL_NEW), '') || '|' || NVL(TO_VARCHAR(g.BIG_SIZE_GND), '')) AS G_GKEY,
       g.ACTUAL_NEW AS G_ACTUAL_NEW, g.BIG_SIZE_GND AS G_BIG_SIZE_GND,
       ff.ITEMS AS G_FITEMS, ff.FIX AS G_FL_FIX, ff.FA AS G_FL_AREA, dm.D AS G_DEMAND,
       IFF(fl.FLR IS NULL OR ff.FA IS NULL, NULL, IFF(NVL(dm.D, 0) > 0, LEAST(dm.D, ff.FA) / dm.D, 0)) AS G_CAP,
       '{as_of}'::DATE AS G_AS_OF, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ AS G_BUILT_AT
  FROM k LEFT JOIN cd ON cd.K = UPPER(k.MAJ_CAT)
  LEFT JOIN g ON g.ST_CD = UPPER(k.ST_CD) AND g.MAJ_CAT = UPPER(k.MAJ_CAT)
  LEFT JOIN fl ON fl.ST_CD = UPPER(k.ST_CD) AND fl.FL_DIV = cd.DV
  LEFT JOIN ff ON ff.ST_CD = UPPER(k.ST_CD) AND ff.FL_DIV = cd.DV
  LEFT JOIN dm ON dm.ST = UPPER(k.ST_CD) AND dm.FLR = fl.FLR) b"""


def _gnd_refresh(cur, as_of):
    """DT_TREND_GND afresh (~10 s): built into _NEW, then swapped in."""
    cur.execute(_gnd_sql(as_of))
    cur.execute(f"SELECT COUNT(*) FROM {T_GND}_NEW")
    if not cur.fetchone()[0]:
        cur.execute(f"DROP TABLE IF EXISTS {T_GND}_NEW")
        raise RuntimeError("GND snapshot came out empty - kept the previous one")
    cur.execute(f"CREATE TABLE IF NOT EXISTS {T_GND} LIKE {T_GND}_NEW")
    cur.execute(f"ALTER TABLE {T_GND} SWAP WITH {T_GND}_NEW")
    cur.execute(f"DROP TABLE IF EXISTS {T_GND}_NEW")


def _kpi_refresh(cur, as_of):
    """DT_TREND_KPI = the last KPI_DAYS days at store x article x day (sale + daily 0001 + 0006 stock + area). First time
    (or new columns): filled in 8-day slices into _NEW, then swapped in. Every day after: one transaction drops the days
    older than the window and re-inserts from the previous as-of day (late corrections; it also clears that day's
    as-of stock columns) to the new as-of day - ~1.4 crore rows instead of ~42 crore."""
    from datetime import timedelta
    a = date.fromisoformat(as_of)
    d0 = a - timedelta(days=KPI_DAYS - 1)
    cur.execute("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME = %s"
                " ORDER BY ORDINAL_POSITION", (TABLE,))
    lean = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME = %s"
                " ORDER BY ORDINAL_POSITION", (KPI_TABLE,))
    have = [r[0] for r in cur.fetchall()]
    mx = None
    if have == lean:
        cur.execute(f"SELECT MAX(DT) FROM {T_KPI}")
        mx = cur.fetchone()[0]
    if mx is None or mx < d0 or mx > a:
        start, first = d0, True
        while start <= a:
            end = min(start + timedelta(days=7), a)
            q = build_sql(as_of, kpi=True, d_from=start.isoformat(), d_to=end.isoformat())
            cur.execute(f"CREATE OR REPLACE TABLE {T_KPI}_NEW AS {q}" if first else f"INSERT INTO {T_KPI}_NEW {q}")
            start, first = end + timedelta(days=1), False
        cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD, ARTICLE_NUMBER, DT) FROM {T_KPI}_NEW")
        kn, kk = cur.fetchone()
        if kn != kk or not kn:
            raise RuntimeError(f"KPI table: {kn:,} rows for {kk:,} keys")
        if have:
            cur.execute(f"ALTER TABLE {T_KPI} SWAP WITH {T_KPI}_NEW")
            cur.execute(f"DROP TABLE {T_KPI}_NEW")
        else:
            cur.execute(f"ALTER TABLE {T_KPI}_NEW RENAME TO {T_KPI}")
        return
    redo = max(d0, min(mx, a - timedelta(days=1)))
    cur.execute("BEGIN")
    cur.execute(f"DELETE FROM {T_KPI} WHERE DT < %s OR DT >= %s", (d0.isoformat(), redo.isoformat()))
    cur.execute(f"INSERT INTO {T_KPI} {build_sql(as_of, kpi=True, d_from=redo.isoformat(), d_to=as_of)}")
    cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD, ARTICLE_NUMBER, DT) FROM {T_KPI} WHERE DT >= %s", (redo.isoformat(),))
    kn, kk = cur.fetchone()
    if kn != kk:
        raise RuntimeError(f"KPI table top-up: {kn:,} rows for {kk:,} keys")
    cur.execute("COMMIT")


def build(as_of: str | None = None, requested_by: str = "schedule") -> dict:
    """Materialise DT_TREND_EXP up to `as_of` (default: the newest fully loaded day). Blocking - several minutes."""
    t0 = time.time()
    conn = _connect(compute=True)
    bid = None
    try:
        cur = conn.cursor()
        _ensure_meta(cur)
        _ensure_calendar(cur)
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
        cur.execute(f"CREATE OR REPLACE TABLE {T_DATA}_NEW AS {build_sql(as_of)}")
        cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD), COUNT(DISTINCT ST_CD, ARTICLE_NUMBER, DT) FROM {T_DATA}_NEW")
        n, n_st, n_keys = cur.fetchone()
        if n != n_keys:   # the Detail view reads rows as they are (unique_grain)
            cur.execute(f"DROP TABLE IF EXISTS {T_DATA}_NEW")
            raise RuntimeError(f"{n:,} rows for {n_keys:,} store x article x day keys - not one row per key. Kept the previous table.")
        cur.execute(f"SHOW TABLES LIKE '{TABLE}' IN SCHEMA {SCH}")
        if cur.fetchone():
            cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD) FROM {T_DATA}")
            p_n, p_st = cur.fetchone()
            if p_n and (n < 0.5 * p_n or n_st < 0.5 * p_st):
                cur.execute(f"DROP TABLE IF EXISTS {T_DATA}_NEW")
                raise RuntimeError(f"the new build has {n:,} rows / {n_st} stores against {p_n:,} / {p_st} in use - looks"
                                   f" incomplete. Kept the previous table; the next build tries again.")
            cur.execute(f"ALTER TABLE {T_DATA} SWAP WITH {T_DATA}_NEW")
            cur.execute(f"DROP TABLE {T_DATA}_NEW")
        else:
            cur.execute(f"ALTER TABLE {T_DATA}_NEW RENAME TO {T_DATA}")
        kpi_err = None
        try:
            _kpi_refresh(cur, as_of)
        except Exception as e:  # noqa: BLE001 - the lean table is live already; the KPI columns keep their days
            log.exception("Day Wise Trend KPI table failed")
            kpi_err = f"KPI table not refreshed (Space & STR columns keep the previous days): {str(e)[:500]}"
            for q in ("ROLLBACK", f"DROP TABLE IF EXISTS {T_KPI}_NEW"):
                try:
                    cur.execute(q)
                except Exception:  # noqa: BLE001
                    pass
        try:
            _gnd_refresh(cur, as_of)
        except Exception as e:  # noqa: BLE001 - the GND / floor columns keep the previous snapshot
            log.exception("Day Wise Trend GND snapshot failed")
            kpi_err = ((kpi_err + " | ") if kpi_err else "") + f"GND snapshot not refreshed: {str(e)[:400]}"
            try:
                cur.execute(f"DROP TABLE IF EXISTS {T_GND}_NEW")
            except Exception:  # noqa: BLE001
                pass
        secs = int(time.time() - t0)
        cur.execute(f"UPDATE {T_META} SET STATUS = 'OK', FINISHED_AT = {NOW_IST}, ROWS_N = %s, SECONDS = %s, ERROR = %s"
                    f" WHERE BUILD_ID = %s", (n, secs, kpi_err, bid))
        _META_CACHE["val"] = None
        return {"as_of": as_of, "rows": n, "seconds": secs}
    except Exception as e:
        log.exception("Day Wise Trend explorer build failed")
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


def tick() -> dict:
    """Worker job (every 10 min): a build when a newer all-store load is in, or a mis.admin asked (as ST-ARTICLE)."""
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
        need = requested or ok is None or ready > ok[0] or (finish_ist is not None and finish_ist > ok[1])
        if need:
            _hold = rebuild_guard(requested, ok, ready, finish_ist)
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
    th = threading.Thread(target=_bg_build, args=(as_of, who), name="dt-trend-explorer-build", daemon=True)
    _thread["t"] = th
    th.start()
    return {"started": as_of, "by": who}


def _bg_build(as_of, who):
    try:
        print("Day Wise Trend explorer built: %s" % build(as_of, who), flush=True)
    except Exception as e:  # noqa: BLE001
        print("Day Wise Trend explorer build FAILED: %s" % e, flush=True)


def _rebuild(ctx):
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


def _source(ready, keys=None):
    """The lean table, or - when the query shows a Space & STR column and the KPI table is there - the lean table outside
    the KPI table's days + the KPI table (same columns, one row per store x article x day either way)."""
    t = T_DATA
    if keys and any(str(k).startswith("SP__") for k in keys) and ready and ready.get("kpi_from"):
        a, b = ready["kpi_from"], ready["kpi_to"]
        t = (f"(SELECT * FROM {T_DATA} WHERE DT < '{a}' OR DT > '{b}' UNION ALL SELECT * FROM {T_KPI})")
    # 18-Nov-2026 (user: "add column store area from MIS store master"): the store's area, read live from the store
    # master at query time (a change there shows at once, no rebuild) - one value per store, never added over days
    # GND & floor: the snapshot only when one of its columns is shown; otherwise the same names, empty
    if keys and any(str(k) in GND_IDS for k in keys):
        gs, gj = ("g.G_GID, g.G_FID, g.G_NEW_C, g.G_BIG_C, g.G_FIX_C, g.G_AREA_C, g.G_CAP, g.G_FLR",
                  f" LEFT JOIN {T_GND} g ON g.ST_CD = TRIM(t.ST_CD) AND g.MAJ_CAT = TRIM(t.MAJ_CAT)")
    else:
        gs, gj = ("NULL::NUMBER(38, 0) AS G_GID, NULL::NUMBER(38, 0) AS G_FID, NULL::NUMBER(38, 0) AS G_NEW_C, NULL::NUMBER(38, 0) AS G_BIG_C,"
                  " NULL::NUMBER(38, 0) AS G_FIX_C, NULL::NUMBER(38, 0) AS G_AREA_C, NULL::FLOAT AS G_CAP, NULL::VARCHAR AS G_FLR", "")
    return (f"(SELECT t.*, c.FESTIVAL, c.FEST_YR, c.SEASON, c.SEASON_YR, sa.ST_AREA, sa.ACT_ST_AREA, {gs} FROM {t} t"
            f" LEFT JOIN {V_CAL} c ON c.CAL_DATE = t.DT{gj}"
            f" LEFT JOIN (SELECT TRIM(ST_CD) AS SA_ST, ST_AREA, ACT_ST_AREA FROM {STORE_MASTER}"
            f" QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY UPDATED_AT DESC NULLS LAST) = 1) sa ON sa.SA_ST = t.ST_CD)")


STORE_AREA_COLS = ["ST_AREA", "ACT_ST_AREA"]
STORE_AREA_DIMS = [("ST_AREA", "Store area (sq ft)"), ("ACT_ST_AREA", "Actual store area (sq ft)")]

ENGINE = Explorer(
    key="dtrend", prefix="/api/v1/mis/day-trend-explorer", name="Day Wise Trend Explorer", read=_read, connect=_connect,
    meta=_meta,
    # festival / season come from the admin's calendar at query time (an edit needs no rebuild)
    source=_source,
    source_label=SRC_LABEL, levels=LEVELS, presets=PRESETS, cfg_table=T_CFG, default_cols=DEFAULT_COLS, tile_sql=TILE_SQL,
    grain=["ST_CD", "ARTICLE_NUMBER", "DT"],
    first_dims=[("DAY_LBL", "Day"), ("ST_CD", "Store"), ("ST_NM", "Store name")] + STORE_AREA_DIMS + [("MAJ_CAT", "Maj-cat"),
                ("GEN_ART_NUMBER", "Generic article"), ("GEN_ART_DESC", "Generic article description"), ("ARTICLE_NUMBER", "Article"),
                ("SAP_COLOR", "Colour description (SAP)"), ("NEW_COLOR_DESC", "New colour description"), ("SAP_SIZE", "Size (SAP)"),
                ("NEW_SIZE_DESC", "New size description"), ("MRP", "MRP"), ("MC_DESC", "MC description"), ("MERGE_VENDOR_NAME", "Vendor name (merge)")],
    search=["ST", "GEN_ART", "ART", "MAJ_CAT", "VENDOR", "MON", "WK", "DAY", "FEST", "SSN_W"], rank_sql="SUM(SALE_V)",
    sort_re=r"^SALE_V$", file_stem="DAY_TREND", rebuild=_rebuild, unique_grain=True,
    level_extras={"ST": STORE_AREA_DIMS})
router = ENGINE.router


# ── the admin's festival and season calendar ──
class CalRow(BaseModel):
    name: str
    from_dt: date
    to_dt: date


class CalReq(BaseModel):
    festivals: list[CalRow] = []
    seasons: list[CalRow] = []


def _cal_rows(t):
    try:
        _n, rows = _read(f"SELECT NAME, FROM_DT, TO_DT FROM {t} ORDER BY FROM_DT, NAME")
    except Exception:  # noqa: BLE001
        return []
    return [{"name": r[0], "from_dt": r[1].isoformat() if r[1] else None, "to_dt": r[2].isoformat() if r[2] else None} for r in rows]


@router.get("/calendar")
def get_calendar(ctx: Ctx = Depends(require(VIEW))):
    return {"festivals": _cal_rows(T_FEST), "seasons": _cal_rows(T_SSN)}


@router.put("/calendar")
def set_calendar(req: CalReq, ctx: Ctx = Depends(require(ADMIN))):
    """Replace the festival and season lists (mis.admin). A name and a from / to date per row; a year is its own row."""
    def clean(rows, what):
        out = []
        for r in rows[:400]:
            name = " ".join(str(r.name or "").split())[:60]
            if not name:
                continue
            if r.to_dt < r.from_dt:
                raise HTTPException(422, f"{what} “{name}”: the to date is before the from date.")
            if (r.to_dt - r.from_dt).days > 366:
                raise HTTPException(422, f"{what} “{name}”: longer than a year.")
            out.append((name, r.from_dt.isoformat(), r.to_dt.isoformat()))
        return out
    fest, ssn = clean(req.festivals, "Festival"), clean(req.seasons, "Season")
    conn = _connect(compute=False)
    try:
        cur = conn.cursor()
        _ensure_calendar(cur)
        for t, rows in ((T_FEST, fest), (T_SSN, ssn)):
            cur.execute(f"DELETE FROM {t}")
            if rows:
                cur.executemany(f"INSERT INTO {t} (NAME, FROM_DT, TO_DT, UPDATED_BY, UPDATED_AT) VALUES (%s, %s, %s, %s, {NOW_IST})",
                                [(n, a, b, ctx.emp_code) for n, a, b in rows])
    finally:
        conn.close()
    _META_CACHE["val"] = None
    return {"festivals": _cal_rows(T_FEST), "seasons": _cal_rows(T_SSN)}
