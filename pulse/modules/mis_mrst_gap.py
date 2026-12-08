"""DISPLAY GAP and SALES GAP (23-Nov-2026, user: "like we have developed the ST-MJ GAP DASHBOARD, develop these two reports with
proper formatting" - DISPLAY GAP RAM SIR FORMAT.xlsb / SALES GAP RAM SIR FORMAT.xlsb, sheet 06-ST-MJ; "refer ST-MJ Explorer").

Two MIS explorers on the shared engine, one row per store x maj-cat x as-at day, the template's column blocks as the
admin layout (two heading tiers). Both read ONE build table, PULSE.MRST_GAP_ROWS, made once per ST-MJ Explorer build:

  ST-MJ Explorer (PULSE.STMJ_EXP, the as-at day)    store / hierarchy, sales TD / MTD / L-7D / L-4WK / LYSP month,
                                                     0001 stock, SIT, floor GP-PSF + ACH % + H/V (DFS), and DFS's Plan
                                                     Store Live of the as-at month: GANDOLA (current GND), DISPLAY (disp
                                                     MBQ), SALE_BGT_V (month target), AUTO_FIX_L7D / L30D; DFS auto sale
  BRONZE.ST_FLR_MAJ_CAT_AUTO_GANDOLA_MO              DFS gondola plan of the month (this FY / last FY): REV_NAT_FIX_ROUNDOFF
                                                     (ST model GND), last year's FINAL_FIX_ROUNDOFF (LYSP GND), FLR,
                                                     FINAL_DENSITY, BK_FLD_STATUS
  BRONZE.MIS_DT_ST_MJ_TR_WIN                         DFS ST-MJ windows: GM and area per day (ST-MJ GP-PSF TD / L-7D / L-30D)

The template's own formulas: AUTO GND L-7D / L-4WK = the maj-cat's share of the store's L-7D / L-4WK sale x the store's
current GND; MDL MBQ = ST model GND x density; L-7D AUTO STK = L-7D auto GND x density; GND gaps = ratios; ACH % =
ST-MJ GP-PSF / floor GP-PSF; GP-GAP = L-7D ACH > 150% or < -70%; BGT TILL DATE = month target x day / days of month;
MTD ACH = MTD / BGT TILL DATE; SALE-GAP = MTD ACH > 130% or < 80% (budget > 0); FILL RATE = (0001 + SIT) / DISP MBQ;
SHORT / EXCESS = DISP MBQ vs 0001 + SIT. AVG L-7D = L-7D / 7, AVG L-4WK = L-4WK / 30 (as the template).
API: /api/v1/mis/display-gap, /api/v1/mis/sales-gap (explorer routes).
"""
import collections as _co
import re
import logging
import threading
import time
from calendar import monthrange
from datetime import date, datetime

from .mis_dfs_rpt_explorers import STORE_JOIN, TIME_COLS, TIME_LEVELS, TIME_SQL, V_CAL
from .mis_explorer_engine import Explorer, make_reader
from .mis_var_explorer import IST, NOW_IST

log = logging.getLogger("pulse.mrst_gap")
SCH = "V2RETAIL.PULSE"
T_ROWS, T_META = f"{SCH}.MRST_GAP_ROWS", f"{SCH}.MRST_GAP_META"
T_STMJ, T_STMJ_META = f"{SCH}.STMJ_EXP", f"{SCH}.STMJ_EXP_META"
GND_T, WIN_T = "V2RETAIL.BRONZE.ST_FLR_MAJ_CAT_AUTO_GANDOLA_MO", "V2RETAIL.BRONZE.MIS_DT_ST_MJ_TR_WIN"
# 05-Dec-2026 AUTO SALE (DFS) (user: "add the final density then last 7d fixture auto fix then the 2 columns and then mtd and
# last month"): DFS Auto Sale Plan (Ajay)'s base-month row (MONTH_NO 0) of its latest DONE, unscoped run, per store x maj-cat -
# FINAL DENSITY and, per L-7D / MTD / L-30D, AUTO-FIX, AUTO-QTY (= AUTO-FIX x FINAL DENSITY) and AUTO-VAL (= QTY x ACP, rupees).
# DFS computes all ten (routes/akash/autoSaleAjay.js); Pulse only copies them. PULSE_MIS_ROLE needs SELECT on both tables.
ASP_T, ASP_RUN_T = "V2RETAIL.AKS_GOLD.AUTO_SALE_AJAY_PLAN", "V2RETAIL.AKS_OPS.AUTO_SALE_AJAY_RUN"
ASP_COLS = [("ASP_DENSITY", "FINAL_DENSITY")] + [(f"ASP_{b}_{k}", f"{b}_AUTO_{v}") for b in ("L7", "MTD", "L30")
                                                for k, v in (("FIX", "FIX"), ("QTY", "QTY"), ("VAL", "VAL"))]
# 02-Dec-2026 RANGE SEGMENT (user: "check why grid not showing under product hierarchy" -> "do option 2"): SALES GAP only.
# MRST_GAP_RNG = the as-at day's sale / stock of each store x maj-cat split by range segment (ST-ARTICLE REG_SEG, its sums
# equal ST-MJ's exactly); Sales Gap reads MRST_GAP_ROWS LEFT JOIN it -> one row per store x maj-cat x range segment. Plan /
# GND / MBQ / budget / GP-PSF stay maj-cat values: each range-segment row shows the maj-cat's figure, totals count each
# store x maj-cat once (distinct sums over GK). Display Gap and the linked-column tables are untouched.
T_RNG, T_ART, T_ART_META = f"{SCH}.MRST_GAP_RNG", f"{SCH}.ST_ART_EXP", f"{SCH}.ST_ART_EXP_META"
RNG_SPLIT = ["SALE_TD", "SALE_MTD", "SALE_L7D", "SALE_L4W", "SALE_LYSP_M", "STK_0001", "SIT_Q"]
# 02-Dec-2026 (user: "range seg, fabric-mvgr1, 2, merge vnd, mrp, fit, pattern, size, new colour code add these too also think
# before develop"): all nine crossed = 3.1 Cr rows a day (ST-ARTICLE's own size) - so ONE GRID at a time (the engine's
# pick, as ALL-GRID), each kept with range segment (RNG SEG V x Fit SLIM works). MRST_GAP_RNG keeps every grid's slice;
# a query reads one (colour, the biggest: 55 L rows, totals in ~2.5 s on X-Small).
GRIDS = [("RNG", "Range segment only", None), ("FAB1", "Fabric (MVGR 1)", "M_FAB_MAIN_MVGR_1"), ("FAB2", "Fabric (MVGR 2)", "M_FAB_MAIN_MVGR_2"),
         ("VND", "Vendor (merge)", "MERGE_VENDOR_CODE"), ("MRP", "MRP", "TO_VARCHAR(MRP)"), ("FIT", "Fit", "M_FIT"),
         ("PATTERN", "Pattern", "M_PATTERN"), ("SIZE", "Size (new)", "NEW_SIZE_DESC"), ("CLR", "New colour code", "NEW_COLOR_CODE")]
KEEP_DAYS = 10
STALE_MIN = 30
MON3 = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_read, _connect = make_reader("mis-mrst-gap")
_lock = threading.Lock()
_MC = {"val": None, "at": 0.0}

DDL = f"""CREATE TABLE IF NOT EXISTS {T_META} (AS_OF DATE, STATUS VARCHAR, STARTED_AT TIMESTAMP_NTZ, FINISHED_AT TIMESTAMP_NTZ,
 ROWS_N NUMBER, SECONDS NUMBER, ERROR VARCHAR, BY_WHO VARCHAR, SRC_BUILD NUMBER)"""


def _q(c):
    return '"' + c + '"'


def _asp_sql():
    return (f"SELECT UPPER(TRIM(ST_CD)) AS A_ST, UPPER(TRIM(MAJ_CAT)) AS A_MJ, {', '.join(f'MAX({src}) AS {c}' for c, src in ASP_COLS)}"
            f" FROM {ASP_T} WHERE MONTH_NO = 0 AND RUN_ID = (SELECT MAX(RUN_ID) FROM {ASP_RUN_T}"
            f" WHERE STATUS = 'DONE' AND PARAMS:scope IS NULL) GROUP BY 1, 2")


def _asp_none():
    """No access to the DFS tables (yet): the ten columns stay empty, the rest of the build is unchanged."""
    return f"SELECT NULL::VARCHAR AS A_ST, NULL::VARCHAR AS A_MJ, {', '.join(f'NULL::FLOAT AS {c}' for c, _s in ASP_COLS)}"


def _asp_ok(cur) -> bool:
    try:
        cur.execute(f"SELECT 1 FROM {ASP_T} WHERE FALSE UNION ALL SELECT 1 FROM {ASP_RUN_T} WHERE FALSE")
        return True
    except Exception:  # noqa: BLE001
        log.warning("MRST gap: no access to %s / %s - AUTO SALE (DFS) columns left empty", ASP_T, ASP_RUN_T)
        return False


def _build_sql(as_of: date, have: set, asp_ok: bool = True) -> str:
    ym = f"{as_of.year}{as_of.month:02d}"
    fy0 = as_of.year if as_of.month >= 4 else as_of.year - 1
    fy, ly = f"{fy0}-{fy0 + 1}", f"{fy0 - 1}-{fy0}"
    mon = MON3[as_of.month - 1]
    dim = monthrange(as_of.year, as_of.month)[1]

    def col(c, alias, default="NULL"):
        return f"e.{_q(c)} AS {alias}" if c in have else f"{default}::FLOAT AS {alias}"
    def txt(c, alias):
        return f"e.{_q(c)} AS {alias}" if c in have else f"NULL::VARCHAR AS {alias}"
    L = lambda m: f"L_{ym}__{m}"   # noqa: E731
    cur_gnd = f"NVL(e.{_q(L('GANDOLA'))}, 0)" if L("GANDOLA") in have else "0"
    return f"""INSERT INTO {T_ROWS}
WITH e AS (SELECT * FROM {T_STMJ}),
g AS (SELECT TRIM(ST_CD) AS ST_CD, MAJ_CAT,
        MAX(IFF(FY_YEAR = '{fy}', FLR, NULL)) AS FLR, MAX(IFF(FY_YEAR = '{fy}', BK_FLD_STATUS, NULL)) AS BK_FLD,
        SUM(IFF(FY_YEAR = '{fy}', REV_NAT_FIX_ROUNDOFF, 0)) AS MDL_GND,
        SUM(IFF(FY_YEAR = '{ly}', FINAL_FIX_ROUNDOFF, 0)) AS LYSP_GND,
        MAX(IFF(FY_YEAR = '{fy}', FINAL_DENSITY, NULL)) AS DENSITY
      FROM {GND_T} WHERE FY_MONTH = '{mon}' AND FY_YEAR IN ('{fy}', '{ly}') GROUP BY 1, 2),
w AS (SELECT TRIM(ST_CD) AS ST_CD, MAJ_CAT, TD__AVG_GM_V AS GM_TD, TD__AVG_AREA AS AR_TD, L7D__AVG_GM_V AS GM_L7D,
        L7D__AVG_AREA AS AR_L7D, L30D__AVG_GM_V AS GM_L30D, L30D__AVG_AREA AS AR_L30D
      FROM {WIN_T} QUALIFY ROW_NUMBER() OVER (PARTITION BY ST_CD, MAJ_CAT ORDER BY AS_OF DESC) = 1),
asp AS ({_asp_sql() if asp_ok else _asp_none()}),
s AS (SELECT ST_CD, SUM(NVL(S_LAST_7DAYS__SALE_V, 0)) AS ST_L7D, SUM(NVL(S_LAST_4WEEK__SALE_V, 0)) AS ST_L4W,
        SUM({cur_gnd}) AS ST_GND FROM e GROUP BY 1),
r AS (
SELECT '{as_of.isoformat()}'::DATE AS AS_OF, e.ZONE, e.REG, e.STATE, e.RDC_CD, e.RDC_NM, e.OLD_NEW AS ST_STATUS, e.ST_STAT, e.ST_CD, e.ST_NM,
  e.SEG, e.DIV, e.SUB_DIV, e.MAJ_CAT, e.SSN, NVL(g.FLR, 'NA') AS FLR, NVL(g.BK_FLD, 'NA') AS BK_FLD,
  {f"e.{_q(f'D_{ym}__MODEL_FIX')}" if f"D_{ym}__MODEL_FIX" in have else "g.MDL_GND"} AS MDL_GND, {cur_gnd} AS CUR_GND,
  IFF(s.ST_L7D > 0, NVL(e.S_LAST_7DAYS__SALE_V, 0) / s.ST_L7D * s.ST_GND, 0) AS AUTO_GND_L7D,
  IFF(s.ST_L4W > 0, NVL(e.S_LAST_4WEEK__SALE_V, 0) / s.ST_L4W * s.ST_GND, 0) AS AUTO_GND_L4W,
  g.LYSP_GND, g.DENSITY,
  {col(L('AUTO_FIX_L7D'), 'DFS_AUTO_FIX_L7D')}, {col(f'D_{ym}__AUTO_FIX', 'DFS_AUTO_FIX_L30D')},
  {col(L('DISPLAY'), 'DISP_MBQ')}, e.K_0001__STOCK_Q AS STK_0001, {col('V_PV__STORE-HUB-SIT-QTY', 'SIT_Q')},
  w.GM_TD, w.AR_TD, w.GM_L7D, w.AR_L7D, w.GM_L30D, w.AR_L30D,
  {col('Z_TD__GP_PSF', 'FLR_PSF_TD')}, {col('Z_L7D__GP_PSF', 'FLR_PSF_L7D')}, {col('Z_L30D__GP_PSF', 'FLR_PSF_L30D')},
  {txt('Z_TD_L7D__HV', 'HV_TD_L7D')}, {txt('Z_L7D_L30D__HV', 'HV_L7D_L30D')},
  e.S_TD__SALE_V AS SALE_TD, e.S_MTD__SALE_V AS SALE_MTD, e.S_LAST_7DAYS__SALE_V AS SALE_L7D, e.S_LAST_4WEEK__SALE_V AS SALE_L4W,
  {col('S_LYSP_MONTH__SALE_V', 'SALE_LYSP_M')}, {col(L('SALE_BGT_V'), 'BGT_V')}, {col(f'D_{ym}__AUTO_SALE_V', 'AUTO_SALE_V')},
  {as_of.day}::NUMBER AS DAY_N, {dim}::NUMBER AS DIM_N
FROM e LEFT JOIN g ON g.ST_CD = TRIM(e.ST_CD) AND g.MAJ_CAT = e.MAJ_CAT
LEFT JOIN w ON w.ST_CD = TRIM(e.ST_CD) AND w.MAJ_CAT = e.MAJ_CAT
LEFT JOIN s ON s.ST_CD = e.ST_CD)
SELECT r.*,
  NVL(MDL_GND, 0) * NVL(DENSITY, 0) AS MDL_MBQ,
  AUTO_GND_L7D * NVL(DENSITY, 0) AS AUTO_STK_L7D,
  GREATEST(NVL(DISP_MBQ, 0) - (NVL(STK_0001, 0) + NVL(SIT_Q, 0)), 0) AS SHORT_Q,
  GREATEST((NVL(STK_0001, 0) + NVL(SIT_Q, 0)) - NVL(DISP_MBQ, 0), 0) AS EXCESS_Q,
  GM_TD / NULLIF(AR_TD, 0) AS PSF_TD, GM_L7D / NULLIF(AR_L7D, 0) AS PSF_L7D, GM_L30D / NULLIF(AR_L30D, 0) AS PSF_L30D,
  100 * (GM_TD / NULLIF(AR_TD, 0)) / NULLIF(FLR_PSF_TD, 0) AS ACH_TD,
  100 * (GM_L7D / NULLIF(AR_L7D, 0)) / NULLIF(FLR_PSF_L7D, 0) AS ACH_L7D,
  100 * (GM_L30D / NULLIF(AR_L30D, 0)) / NULLIF(FLR_PSF_L30D, 0) AS ACH_L30D,
  IFF(ACH_L7D > 150 OR ACH_L7D < -70, 'GP-GAP', '') AS GP_GAP,
  NVL(BGT_V, 0) * DAY_N / DIM_N AS BGT_TD_V,
  IFF(NVL(BGT_V, 0) > 0 AND (NVL(SALE_MTD, 0) / (BGT_V * DAY_N / DIM_N) > 1.3 OR NVL(SALE_MTD, 0) / (BGT_V * DAY_N / DIM_N) < 0.8),
      'SALE-GAP', '') AS SALE_GAP,
  -- 02-Dec-2026 (Sales Gap by range segment): GK = this row's key (day x row number), GRN = 1 on the row of a split
  -- store x maj-cat (same rule as the linked columns) that carries the range-segment split
  DATEDIFF(day, '2026-01-01'::DATE, AS_OF) * 1000000 + ROW_NUMBER() OVER (ORDER BY ST_CD, MAJ_CAT, DIV, SUB_DIV, SEG) AS GK,
  ROW_NUMBER() OVER (PARTITION BY ST_CD, MAJ_CAT ORDER BY DIV NULLS LAST, SUB_DIV NULLS LAST, SEG NULLS LAST) AS GRN,
  {", ".join(f"asp.{c}" for c, _s in ASP_COLS)}
FROM r LEFT JOIN asp ON asp.A_ST = UPPER(TRIM(r.ST_CD)) AND asp.A_MJ = UPPER(TRIM(r.MAJ_CAT))"""


ROW_DDL = f"""CREATE TABLE IF NOT EXISTS {T_ROWS} (AS_OF DATE, ZONE VARCHAR, REG VARCHAR, STATE VARCHAR, RDC_CD VARCHAR, RDC_NM VARCHAR,
 ST_STATUS VARCHAR, ST_STAT VARCHAR, ST_CD VARCHAR, ST_NM VARCHAR, SEG VARCHAR, DIV VARCHAR, SUB_DIV VARCHAR, MAJ_CAT VARCHAR, SSN VARCHAR,
 FLR VARCHAR, BK_FLD VARCHAR, MDL_GND FLOAT, CUR_GND FLOAT, AUTO_GND_L7D FLOAT, AUTO_GND_L4W FLOAT, LYSP_GND FLOAT, DENSITY FLOAT,
 DFS_AUTO_FIX_L7D FLOAT, DFS_AUTO_FIX_L30D FLOAT, DISP_MBQ FLOAT, STK_0001 FLOAT, SIT_Q FLOAT,
 GM_TD FLOAT, AR_TD FLOAT, GM_L7D FLOAT, AR_L7D FLOAT, GM_L30D FLOAT, AR_L30D FLOAT,
 FLR_PSF_TD FLOAT, FLR_PSF_L7D FLOAT, FLR_PSF_L30D FLOAT, HV_TD_L7D VARCHAR, HV_L7D_L30D VARCHAR,
 SALE_TD FLOAT, SALE_MTD FLOAT, SALE_L7D FLOAT, SALE_L4W FLOAT, SALE_LYSP_M FLOAT, BGT_V FLOAT, AUTO_SALE_V FLOAT, DAY_N NUMBER, DIM_N NUMBER,
 MDL_MBQ FLOAT, AUTO_STK_L7D FLOAT, SHORT_Q FLOAT, EXCESS_Q FLOAT, PSF_TD FLOAT, PSF_L7D FLOAT, PSF_L30D FLOAT,
 ACH_TD FLOAT, ACH_L7D FLOAT, ACH_L30D FLOAT, GP_GAP VARCHAR, BGT_TD_V FLOAT, SALE_GAP VARCHAR, GK NUMBER(18,0), GRN NUMBER(9,0),
 {", ".join(f"{c} FLOAT" for c, _s in ASP_COLS)})
 CLUSTER BY (AS_OF)"""


RNG_DDL = f"""CREATE TABLE IF NOT EXISTS {T_RNG} (AS_OF DATE, GK NUMBER(18,0), GRID VARCHAR, RNG_SEG VARCHAR, GRID_VAL VARCHAR,
 GRID_VAL_NM VARCHAR, SALE_TD FLOAT, SALE_MTD FLOAT, SALE_L7D FLOAT, SALE_L4W FLOAT, SALE_LYSP_M FLOAT, STK_0001 FLOAT, SIT_Q FLOAT)
 CLUSTER BY (AS_OF, GRID)"""


def _rng_sql(d):
    """One pass over ST-ARTICLE (GROUPING SETS): range segment alone + range segment x each grid attribute, per store x
    maj-cat, onto the GRN = 1 gap row of that day (its GK). Blank values read 'NA'."""
    nv = lambda e: f"NVL(NULLIF(TRIM({e}), ''), 'NA')"   # noqa: E731
    attrs = [(k, c) for k, _l, c in GRIDS if c]
    cols = ", ".join(f"{nv(c)} AS A_{k}" for k, c in attrs)
    sets = ", ".join(["(ST_CD, MAJ_CAT, RNG)"] + [f"(ST_CD, MAJ_CAT, RNG, A_{k})" for k, _c in attrs])
    grid = " ".join(f"WHEN GROUPING(A_{k}) = 0 THEN '{k}'" for k, _c in attrs)
    val = " ".join(f"WHEN GROUPING(A_{k}) = 0 THEN A_{k}" for k, _c in attrs)
    return f"""INSERT INTO {T_RNG}
WITH a AS (SELECT TRIM(ST_CD) AS ST_CD, MAJ_CAT, {nv('REG_SEG')} AS RNG, {cols}, MERGE_VENDOR_NAME AS VND_NM,
    S_TD__SALE_V, S_MTD__SALE_V, S_LAST_7DAYS__SALE_V, S_LAST_4WEEK__SALE_V, S_LYSP_MONTH__SALE_V, K_0001__STOCK_Q, V_PV__STORE_HUB_SIT_QTY
  FROM {T_ART}),
s AS (SELECT ST_CD, MAJ_CAT, RNG, CASE {grid} ELSE 'RNG' END AS GRID, CASE {val} ELSE 'ALL' END AS GV,
    IFF(GROUPING(A_VND) = 0, MAX(VND_NM), NULL) AS GV_NM,
    SUM(S_TD__SALE_V) A1, SUM(S_MTD__SALE_V) A2, SUM(S_LAST_7DAYS__SALE_V) A3, SUM(S_LAST_4WEEK__SALE_V) A4,
    SUM(S_LYSP_MONTH__SALE_V) A5, SUM(K_0001__STOCK_Q) A6, SUM(V_PV__STORE_HUB_SIT_QTY) A7
  FROM a GROUP BY GROUPING SETS ({sets}))
SELECT g.AS_OF, g.GK, s.GRID, s.RNG, s.GV, s.GV_NM, s.A1, s.A2, s.A3, s.A4, s.A5, s.A6, s.A7
FROM s JOIN {T_ROWS} g ON g.AS_OF = '{d}'::DATE AND g.GRN = 1 AND TRIM(g.ST_CD) = s.ST_CD AND g.MAJ_CAT = s.MAJ_CAT"""


def _ensure(cur):
    cur.execute(DDL)
    cur.execute(ROW_DDL)
    cur.execute(f"ALTER TABLE {T_ROWS} ADD COLUMN IF NOT EXISTS GK NUMBER(18,0)")   # 02-Dec-2026 (older tables)
    cur.execute(f"ALTER TABLE {T_ROWS} ADD COLUMN IF NOT EXISTS GRN NUMBER(9,0)")
    for c, _s in ASP_COLS:   # 05-Dec-2026 AUTO SALE (DFS), after GRN in this order (the build's INSERT is positional)
        cur.execute(f"ALTER TABLE {T_ROWS} ADD COLUMN IF NOT EXISTS {c} FLOAT")
    cur.execute(RNG_DDL)


def _rng_build(cur, as_of) -> bool:
    """02-Dec-2026: the as-at day's range-segment split from ST-ARTICLE - only when ST-ARTICLE holds that same day and is
    not mid-build; otherwise the day's rows stay one per store x maj-cat (RNG SEG 'NA') until a later tick."""
    cur.execute(f"SELECT MAX(AS_OF_DT) FROM {T_ART}")
    r = cur.fetchone()
    if not r or not r[0] or str(r[0])[:10] != str(as_of)[:10]:
        return False
    cur.execute(f"SELECT COUNT(*) FROM {T_ART_META} WHERE STATUS = 'BUILDING'")
    if (cur.fetchone() or [0])[0]:
        return False
    d = str(as_of)[:10]
    cur.execute("BEGIN")
    cur.execute(f"DELETE FROM {T_RNG} WHERE AS_OF = %s", (d,))
    cur.execute(_rng_sql(d))
    n = cur.rowcount
    cur.execute(f"DELETE FROM {T_RNG} WHERE AS_OF NOT IN (SELECT DISTINCT AS_OF FROM {T_ROWS})")
    cur.execute("COMMIT")
    log.info("MRST gap range-segment rows built %s: %s rows", d, n)
    return True


def _rng_tick():
    """The newest good gap day without its range-segment split yet (ST-ARTICLE finishes after ST-MJ): build it."""
    conn = _connect()
    try:
        cur = conn.cursor()
        _ensure(cur)
        cur.execute(f"SELECT MAX(AS_OF) FROM {T_META} WHERE STATUS = 'OK'")
        r = cur.fetchone()
        if not r or not r[0]:
            return None
        cur.execute(f"SELECT COUNT(*) FROM {T_RNG} WHERE AS_OF = %s", (str(r[0])[:10],))
        if (cur.fetchone() or [0])[0]:
            return None
        if _rng_build(cur, r[0]):
            _MC["val"] = None
            _MS["val"] = None
            return str(r[0])[:10]
        return None
    finally:
        conn.close()


def _src(cur):
    """The ST-MJ Explorer's newest good build: (build id, as-at day)."""
    cur.execute(f"SELECT BUILD_ID, AS_OF FROM {T_STMJ_META} WHERE STATUS = 'OK' ORDER BY BUILD_ID DESC LIMIT 1")
    r = cur.fetchone()
    return (r[0], r[1]) if r else (None, None)


def _status(cur):
    cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', ERROR = 'stopped answering (app restarted mid-build?)'"
                f" WHERE STATUS = 'BUILDING' AND DATEDIFF(minute, STARTED_AT, {NOW_IST}) > {STALE_MIN}")
    cur.execute(f"SELECT AS_OF, STATUS, TO_VARCHAR(FINISHED_AT, 'YYYY-MM-DD HH24:MI:SS'), SRC_BUILD FROM {T_META}"
                " ORDER BY STARTED_AT DESC LIMIT 40")
    return [{"as_of": r[0].isoformat() if r[0] else None, "status": r[1], "finished": r[2], "src": r[3]} for r in cur.fetchall()]


def _build(as_of: date, src_build, who: str):
    t0 = time.time()
    conn = _connect(compute=True)
    try:
        cur = conn.cursor()
        cur.execute("SELECT COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'PULSE' AND TABLE_NAME = 'STMJ_EXP'")
        have = {r[0] for r in cur.fetchall()}
        asp_ok = _asp_ok(cur)   # 05-Dec-2026: AUTO SALE (DFS) only when PULSE_MIS_ROLE can read the DFS tables
        cur.execute("BEGIN")
        cur.execute(f"DELETE FROM {T_ROWS} WHERE AS_OF = %s", (as_of.isoformat(),))
        cur.execute(_build_sql(as_of, have, asp_ok))
        n = cur.rowcount
        cur.execute("COMMIT")
        cur.execute(f"UPDATE {T_META} SET STATUS = 'OK', FINISHED_AT = {NOW_IST}, ROWS_N = %s, SECONDS = %s"
                    " WHERE AS_OF = %s AND STATUS = 'BUILDING'", (n, int(time.time() - t0), as_of.isoformat()))
        cur.execute(f"DELETE FROM {T_ROWS} WHERE AS_OF <> LAST_DAY(AS_OF) AND AS_OF NOT IN (SELECT AS_OF FROM {T_META}"
                    f" WHERE STATUS = 'OK' GROUP BY AS_OF ORDER BY AS_OF DESC LIMIT {KEEP_DAYS})")
        log.info("MRST gap rows built %s: %s rows in %ss by %s", as_of, n, int(time.time() - t0), who)
        try:   # 02-Dec-2026: the range-segment split of the same day (Sales Gap), when ST-ARTICLE has it
            _rng_build(cur, as_of)
        except Exception:  # noqa: BLE001
            log.exception("MRST gap range-segment rows not built %s", as_of)
            try:
                cur.execute("ROLLBACK")
            except Exception:  # noqa: BLE001
                pass
    except Exception as e:  # noqa: BLE001
        log.exception("MRST gap build failed %s", as_of)
        try:
            cur = conn.cursor()
            cur.execute("ROLLBACK")
            cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', FINISHED_AT = {NOW_IST}, SECONDS = %s, ERROR = %s"
                        " WHERE AS_OF = %s AND STATUS = 'BUILDING'", (int(time.time() - t0), str(e)[:2000], as_of.isoformat()))
        except Exception:  # noqa: BLE001
            pass
    finally:
        _MC["val"] = None
        _MS["val"] = None
        conn.close()


def _start(who: str, force: bool = False, wait: bool = False) -> dict:
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            _ensure(cur)
            src_build, as_of = _src(cur)
            if as_of is None:
                return {"no_source": True}
            st = _status(cur)
            if any(d["status"] == "BUILDING" for d in st):
                return {"building": True}
            ok = [d for d in st if d["status"] == "OK" and d["as_of"] == as_of.isoformat()]
            if ok and not force and (ok[0]["src"] or 0) >= (src_build or 0):
                return {"up_to_date": as_of.isoformat()}
            cur.execute(f"INSERT INTO {T_META} (AS_OF, STATUS, STARTED_AT, BY_WHO, SRC_BUILD) SELECT %s, 'BUILDING', {NOW_IST}, %s, %s",
                        (as_of.isoformat(), who, src_build))
        finally:
            conn.close()
    if wait:
        _build(as_of, src_build, who)
    else:
        threading.Thread(target=_build, args=(as_of, src_build, who), name="mrst-gap-build", daemon=True).start()
    return {"building": as_of.isoformat(), "started": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")}


def tick() -> dict:
    """Worker (rides on the ST-MJ Explorer job): build again whenever the ST-MJ Explorer has a newer good build."""
    out = _start("schedule (new ST-MJ build)")
    try:   # 02-Dec-2026: + the range-segment split once ST-ARTICLE has the gap's day
        d = _rng_tick()
        if d:
            out = dict(out, rng=d)
    except Exception:  # noqa: BLE001
        log.exception("MRST gap range-segment tick failed")
    return out


# ══ catalogue ══
def _mon(ready):
    try:
        d = date.fromisoformat(str((ready or {}).get("as_of"))[:10])
        return MON3[d.month - 1]
    except Exception:  # noqa: BLE001
        return "CM"


def _one(c):
    return f"COUNT({c}) = 1"


DS_M = "1000000000000"   # 1e12: GK * DS_M + value keeps every row's value apart (|value| < 5e11; GK < 1e10, no overflow)


def _ds(x):
    """02-Dec-2026 (Sales Gap by range segment): SUM of `x` counting each store x maj-cat (GK) once, however many range-
    segment rows it has - the rows of one store x maj-cat carry the same maj-cat value. On ONE row (the engine's _rowify)
    it reads back as the row's own value."""
    v = f"IFF(({x}) IS NULL, NULL, GK)"
    # 03-Dec-2026: marked /*DS{x}*/ ... /*SD*/ so the engine's weigh (_weigh) can turn it into SUM(x * _W) where it can
    return (f"/*DS{{{x}}}*/(SUM(DISTINCT IFF(({x}) IS NULL, NULL, GK * {DS_M} + ROUND(({x})::NUMBER(38, 4), 4)))"
            f" - SUM(DISTINCT {v}) * {DS_M})/*SD*/")


def _one_gk(c):
    """The column has one value in the group: exactly one store x maj-cat (GK) carries it. Marked for _weigh."""
    return f"/*DC{{{c}}}*/(COUNT(DISTINCT IFF({c} IS NULL, NULL, GK)) = 1)/*CD*/"


_DSRE = re.compile(r"/\*DS\{(.*?)\}\*/.*?/\*SD\*/", re.S)
_DCRE = re.compile(r"/\*DC\{(.*?)\}\*/.*?/\*CD\*/", re.S)


def _weigh(t):
    """03-Dec-2026 (Sales Gap 30-90 s): a marked distinct-sum -> SUM(x * _W), _W = 1 / rows of that GK in the group (the
    engine's weigh) - each store x maj-cat's maj-cat value counted once, in one pass instead of 36 DISTINCT aggregations."""
    t = _DSRE.sub(lambda mm: f"SUM(({mm.group(1)}) * _W)", t)
    return _DCRE.sub(lambda mm: f"(ROUND(SUM(IFF(({mm.group(1)}) IS NULL, 0, _W)), 6) = 1)", t)


def _catalogue(cols, mon, rng=False):
    # rng (Sales Gap): S = a maj-cat (plan) value, counted once per store x maj-cat; A = a value split by range segment
    S = (lambda c: _ds(c)) if rng else (lambda c: f"SUM({c})")   # noqa: E731
    A = lambda c: f"SUM({c})"   # noqa: E731
    one = _one_gk if rng else _one
    CNT = (lambda cond: _ds(f"IFF({cond}, 1, NULL)")) if rng else (lambda cond: f"SUM(IFF({cond}, 1, 0))")   # noqa: E731
    def ratio(n, d, k=100, sn=None, sd=None):
        return f"{k} * {(sn or S)(n)} / NULLIF({(sd or S)(d)}, 0)"
    gnd = [("V__MDL_GND", "ST MDL GND", "x", S("MDL_GND")), ("V__CUR_GND", "CURRENT GND", "x", S("CUR_GND")),
           ("V__AUTO_GND_L7D", "L-7D AUTO GND", "x", S("AUTO_GND_L7D")), ("V__AUTO_GND_L4W", "L-4WK AUTO GND", "x", S("AUTO_GND_L4W")),
           ("V__LYSP_GND", "LYSP GND (BGT)", "x", S("LYSP_GND")),
           ("V__DFS_AUTO_FIX_L7D", "DFS AUTO FIX L-7D", "x", S("DFS_AUTO_FIX_L7D")), ("V__DFS_AUTO_FIX_L30D", "DFS AUTO FIX (DISP VS SALE)", "x", S("DFS_AUTO_FIX_L30D"))]
    gap = [("G__CUR_MDL", "BGT VS MODEL GAP", "p", ratio("CUR_GND", "MDL_GND")),
           ("G__AUTO_CUR", "BGT VS AUTO GAP (AUTO / BGT)", "p", ratio("AUTO_GND_L7D", "CUR_GND")),
           ("G__CUR_AUTO", "BGT VS AUTO GAP (BGT / AUTO)", "p", ratio("CUR_GND", "AUTO_GND_L7D")),
           ("G__CUR_LYSP", "BGT VS LYSP GAP", "p", ratio("CUR_GND", "LYSP_GND"))]
    qty = [("V__MDL_MBQ", f"{mon} MDL MBQ", "q", S("MDL_MBQ")), ("V__DISP_MBQ", f"DISP MBQ (PUR) {mon}", "q", S("DISP_MBQ")),
           ("V__STK_0001", "0001 ACT STK-Q", "q", A("STK_0001")), ("V__SIT_Q", "SIT-Q", "q", A("SIT_Q")),
           # on a range-segment row: that segment's stock + SIT against the maj-cat's display MBQ (its share of the fill)
           ("G__FILL", "FILL RATE %", "p", f"100 * (SUM(NVL(STK_0001, 0)) + SUM(NVL(SIT_Q, 0))) / NULLIF({S('DISP_MBQ')}, 0)"),
           ("V__AUTO_STK_L7D", "L-7D AUTO STK-Q", "q", S("AUTO_STK_L7D")), ("V__SHORT_Q", "SHORT", "q", S("SHORT_Q")),
           ("V__EXCESS_Q", "EXCESS", "q", S("EXCESS_Q")),
           ("V__DENSITY", "AVG DENCT", "x", f"IFF({one('DENSITY')}, MAX(DENSITY), {S('DENSITY * CUR_GND')} / NULLIF({S('IFF(DENSITY IS NULL, NULL, CUR_GND)')}, 0))")]
    psf, flr, ach = [], [], []
    for w, wl in (("TD", "TD"), ("L7D", "L-7D"), ("L30D", "L-4WK")):
        psf.append((f"X__PSF_{w}", f"{wl} GP PSF", "x", f"{S(f'GM_{w}')} / NULLIF({S(f'IFF(GM_{w} IS NULL, NULL, AR_{w})')}, 0)"))
        flr.append((f"X__FLR_{w}", f"{wl} ST-FLR GP PSF", "x",
                    f"IFF({one(f'FLR_PSF_{w}')}, MAX(FLR_PSF_{w}), {S(f'FLR_PSF_{w} * AR_{w}')} / NULLIF({S(f'IFF(FLR_PSF_{w} IS NULL, NULL, AR_{w})')}, 0))"))
        ach.append((f"X__ACH_{w}", f"{wl} ACH %", "p", f"100 * {S(f'GM_{w}')} / NULLIF({S(f'IFF(GM_{w} IS NULL, NULL, FLR_PSF_{w} * AR_{w})')}, 0)"))
    hv = [(f"X__HV_{k}", f"H/V L7D-L30D · {k}", "q", CNT(f"HV_L7D_L30D = '{k}'")) for k in ("HH", "H", "V", "VV", "NA")]
    hv.append(("X__GP_GAP_N", "GP-GAP (ST-MJ count)", "q", CNT("GP_GAP = 'GP-GAP'")))
    bgt = [("V__PD_TGT", "PD SALE TGT", "v", S("BGT_V / NULLIF(DIM_N, 0)")),
           ("V__PD_REV", "MNTH PD AVG (REV)", "v", "SUM(SALE_MTD / NULLIF(DAY_N, 0))"),
           ("V__BGT_V", f"{mon} MTH TRG", "v", S("BGT_V"))]
    sale = [("V__SALE_TD", "TD", "v", A("SALE_TD")), ("V__SALE_MTD", "MTD", "v", A("SALE_MTD")),
            ("V__BGT_TD_V", "BGT TILL DATE", "v", S("BGT_TD_V")),
            ("V__AUTO_SALE_PD", "DFS-AUTO-SALE PD AUTO", "v", S("AUTO_SALE_V / NULLIF(DIM_N, 0)")),
            ("V__AUTO_SALE_V", f"DFS-AUTO-SALE {mon}", "v", S("AUTO_SALE_V")),
            ("V__AVG_L7D", "AVG L-7D", "v", "SUM(SALE_L7D) / 7"), ("V__AVG_L4W", "AVG L-4WK", "v", "SUM(SALE_L4W) / 30"),
            ("V__SALE_L7D", "L-7D SALE", "v", A("SALE_L7D")), ("V__SALE_L4W", "L-4WK SALE", "v", A("SALE_L4W")),
            ("V__SALE_LYSP", "LYSP MTH SALE", "v", A("SALE_LYSP_M")),
            # on a range-segment row: that segment's MTD against the maj-cat's budget till date (its share of the ACH)
            ("G__MTD_ACH", "MTD SALE ACH %", "p", ratio("SALE_MTD", "BGT_TD_V", sn=A)),
            ("G__LYSP_GR", "LYSP GR %", "p", "100 * (SUM(SALE_MTD) - SUM(SALE_LYSP_M)) / NULLIF(SUM(SALE_LYSP_M), 0)"),
            ("X__SALE_GAP_N", "SALE-GAP (ST-MJ count)", "q", CNT("SALE_GAP = 'SALE-GAP'"))]
    # 05-Dec-2026 AUTO SALE (DFS): maj-cat values (each store x maj-cat once); FINAL DENSITY one value, else weighted by CURRENT GND
    asp = [("V__ASP_DENSITY", "FINAL DENSITY", "x", f"IFF({one('ASP_DENSITY')}, MAX(ASP_DENSITY), {S('ASP_DENSITY * CUR_GND')}"
                                                       f" / NULLIF({S('IFF(ASP_DENSITY IS NULL, NULL, CUR_GND)')}, 0))")]
    for b, bl in (("L7", "L-7D"), ("MTD", "MTD"), ("L30", "L-30D")):
        asp += [(f"V__ASP_{b}_FIX", f"{bl} AUTO-FIX", "x", S(f"ASP_{b}_FIX")),
                (f"V__ASP_{b}_QTY", f"{bl} AUTO-QTY", "q", S(f"ASP_{b}_QTY")),
                (f"V__ASP_{b}_VAL", f"{bl} AUTO-VAL (ACP)", "v", S(f"ASP_{b}_VAL"))]
    cnt = [("X__ROWS", "ST-MJ rows", "q", _ds("1") if rng else "SUM(1)"), ("X__STORES", "Stores", "q", "COUNT(DISTINCT ST_CD)")]
    if rng:
        cnt.append(("X__RNG_ROWS", "ST-MJ x RNG SEG rows", "q", "SUM(1)"))
    fams = [("GND", gnd), ("GND GAP", gap), ("QTY", qty), ("GP-PSF", psf), ("ST-FLR GP-PSF", flr), ("ST-MJ ACH %", ach),
            ("GP-H/V STATUS", hv), ("BGT-V", bgt), ("SALE-V (REF-DATA)", sale), ("AUTO SALE (DFS)", asp), ("Counts", cnt)]
    groups = [{"group": g, "cols": [{"id": i, "label": l, "fmt": f, "sql": q} for i, l, f, q in items]} for g, items in fams]
    return {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": list(cols)}


def _meta(refresh=False):
    if not refresh and _MC["val"] is not None and time.time() - _MC["at"] < 60:
        return _MC["val"]
    # 24-Nov-2026 (user: "click on a report - blank screen"): tables once per process, the auto-build check in the background,
    # columns via LIMIT 0 - this answer used to take 4-7 s every minute and the page stayed blank meanwhile
    if not _ENSURED["done"]:
        try:
            conn = _connect()
            try:
                _ensure(conn.cursor())
                _ENSURED["done"] = True
            finally:
                conn.close()
        except Exception:  # noqa: BLE001
            log.exception("MRST gap: tables not ensured")
    _n, rows = _read(f"SELECT TO_VARCHAR(AS_OF), STATUS, TO_VARCHAR(STARTED_AT), TO_VARCHAR(FINISHED_AT), ROWS_N, SECONDS, ERROR, BY_WHO,"
                     f" DATE_PART(epoch_second, FINISHED_AT) FROM {T_META} ORDER BY STARTED_AT DESC LIMIT 300", [])
    hist = [{"build_id": int(r[8] or 0), "as_of": r[0], "status": r[1], "started_at": r[2], "finished_at": r[3], "rows": r[4],
             "seconds": r[5], "error": r[6], "requested_by": r[7]} for r in rows]
    oks = [h for h in hist if h["status"] == "OK"]
    ready = dict(max(oks, key=lambda h: str(h["as_of"])), build_id=max(h["build_id"] for h in oks)) if oks else None
    if not any(h["status"] == "BUILDING" for h in hist):
        try:
            _auto_start()
        except Exception:  # noqa: BLE001
            log.exception("MRST gap: auto build not started")
    cat = None
    if ready:
        names, _r = _read(f"SELECT * FROM {T_ROWS} LIMIT 0", [])
        cat = _catalogue([str(x).upper() for x in names] + ["AS_OF_DT", "ST_OP_DT"] + TIME_COLS, _mon(ready))
    val = {"ready": ready, "latest": hist[0] if hist else None, "history": hist, "cat": cat}
    _MC.update(val=val, at=time.time())
    return val


_ENSURED = {"done": False}
_AUTO = {"busy": False}
_MS = {"val": None, "at": 0.0}


def _meta_sales(refresh=False):
    """02-Dec-2026: Sales Gap's meta - the shared build state, its own catalogue (range-segment rows: + RNG_SEG, GK)."""
    base = _meta(refresh)
    if not refresh and _MS["val"] is not None and _MS["src"] is base and time.time() - _MS["at"] < 60:
        return _MS["val"]
    cat = None
    if base.get("cat"):
        cat = _catalogue(list(base["cat"]["cols"]) + ["RNG_SEG", "GRID_VAL", "GRID_VAL_NM", "GRID"], _mon(base.get("ready")), rng=True)
    val = dict(base, cat=cat)
    _MS.update(val=val, at=time.time(), src=base)
    return val


def _auto_start():
    """24-Nov-2026: the page-open build check, off the request (it takes Snowflake round trips); one at a time per process."""
    if _AUTO["busy"]:
        return
    _AUTO["busy"] = True

    def run():
        try:
            _start("auto (page open)")
        except Exception:  # noqa: BLE001
            log.exception("MRST gap: auto build not started")
        finally:
            _AUTO["busy"] = False
    threading.Thread(target=run, name="auto-build-check", daemon=True).start()


def _rebuild(ctx):
    r = _start(f"{getattr(ctx, 'emp_code', '')} (Rebuild)", force=True)
    _MC["val"] = None
    return {"queued": True, "message": "Rebuild started - under a minute." if r.get("building") else str(r)}


LEVELS = _co.OrderedDict([(k, (lab, col, lc)) for k, lab, col, lc in TIME_LEVELS] + [
    ("ZONE", ("Zone", "ZONE", None)), ("REG", ("Region", "REG", None)), ("STATE", ("State", "STATE", None)),
    ("RDC", ("RDC", "RDC_CD", "RDC_NM")), ("ST", ("Store", "ST_CD", "ST_NM")),
    ("ST_STATUS", ("Store status (old / new)", "ST_STATUS", None)), ("BK_FLD", ("Book-fold status", "BK_FLD", None)),
    ("FLR", ("Floor", "FLR", None)),
    ("SEG", ("Segment", "SEG", None)), ("DIV", ("Division", "DIV", None)), ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MAJ_CAT", None)), ("SSN", ("Season", "SSN", None)),
    ("HV", ("GP-H/V status (L-7D-30D)", "HV_L7D_L30D", None)), ("GP_GAP", ("GP-GAP", "GP_GAP", None)),
    ("SALE_GAP", ("SALE-GAP", "SALE_GAP", None))])
SOURCE = (lambda ready: f"(SELECT t.*, {TIME_SQL} FROM (SELECT g.*, g.AS_OF AS AS_OF_DT, NULL::DATE AS ST_OP_DT FROM {T_ROWS} g) t"
          f" LEFT JOIN {V_CAL} c ON c.CAL_DATE = t.AS_OF_DT{STORE_JOIN})")
# 02-Dec-2026 SALES GAP by RANGE SEGMENT: the gap rows x their range-segment split (sale / stock / SIT from MRST_GAP_RNG;
# a store x maj-cat without a split - no ST-ARTICLE rows, or a day before the split existed - keeps one row, RNG SEG 'NA',
# with its ST-MJ values). GK = the store x maj-cat x day key the distinct sums count once.
# Every gap row x the nine grids (gd; the pick's GRID = '<grid>' keeps one), joined to that grid's slice on its GK. A day
# WITH a split: the split sits on the GRN = 1 row of the store x maj-cat; its other row (a split store x maj-cat, 81 of 3.1 L)
# and a store x maj-cat without ST-ARTICLE rows read NULL sale / stock (ST-ARTICLE's sums = ST-MJ's exactly). A day
# without a split (before 01-Dec-2026, or ST-ARTICLE not there yet): one row, RNG SEG / grid value 'NA', ST-MJ values.
_RSPLIT = ", ".join(f"CASE WHEN r.AS_OF IS NOT NULL THEN r.{c} WHEN dr.AS_OF IS NOT NULL THEN NULL ELSE g.{c} END AS {c}"
                    for c in RNG_SPLIT)
_GD = "(SELECT COLUMN1 AS GRID FROM VALUES " + ", ".join(f"('{k}')" for k, _l, _c in GRIDS) + ")"
SALES_SOURCE = (lambda ready: f"(SELECT t.*, {TIME_SQL} FROM (SELECT g.* EXCLUDE ({', '.join(RNG_SPLIT)}), {_RSPLIT}, gd.GRID,"
                f" NVL(r.RNG_SEG, 'NA') AS RNG_SEG, NVL(r.GRID_VAL, 'NA') AS GRID_VAL, r.GRID_VAL_NM,"
                f" g.AS_OF AS AS_OF_DT, NULL::DATE AS ST_OP_DT FROM {T_ROWS} g CROSS JOIN {_GD} gd"
                f" LEFT JOIN (SELECT DISTINCT AS_OF FROM {T_RNG}) dr ON dr.AS_OF = g.AS_OF"
                f" LEFT JOIN {T_RNG} r ON r.AS_OF = g.AS_OF AND r.GK = g.GK AND r.GRID = gd.GRID) t"
                f" LEFT JOIN {V_CAL} c ON c.CAL_DATE = t.AS_OF_DT{STORE_JOIN})")
SALES_LEVELS = _co.OrderedDict()
for _k, _v in LEVELS.items():   # Range segment right after Maj-cat (the product hierarchy)
    SALES_LEVELS[_k] = _v
    if _k == "MAJ_CAT":
        SALES_LEVELS["RNG_SEG"] = ("Range segment", "RNG_SEG", None)
        SALES_LEVELS["GV"] = ("Grid value", "GRID_VAL", "GRID_VAL_NM")   # the picked grid's values (the page renames it)
COMMON_DIMS = [("ST_NM", "ST NM"), ("ST_CD", "ST CD"), ("RDC_NM", "RDC"), ("STATE", "STATE NM"), ("ST_STATUS", "ST STATUS"),
               ("SEG", "SEG"), ("DIV", "DIV"), ("REG", "REGIONAL"), ("FLR", "FLR"), ("SUB_DIV", "S-DIV"), ("MAJ_CAT", "MJ"),
               ("SSN", "SSN"), ("BK_FLD", "BOOK FLD ST_STATUS")]

# the template's columns, in its order (Display: 06-ST-MJ V..AX; Sales: 06-ST-MJ V..BH)
DISPLAY_COLS = ["V__MDL_GND", "V__CUR_GND", "V__AUTO_GND_L7D", "V__AUTO_GND_L4W", "V__LYSP_GND", "G__CUR_MDL", "G__AUTO_CUR", "G__CUR_LYSP",
                "V__MDL_MBQ", "V__DISP_MBQ", "V__STK_0001", "V__AUTO_STK_L7D", "X__PSF_TD", "X__PSF_L7D", "X__PSF_L30D",
                "X__ACH_TD", "X__ACH_L7D", "X__ACH_L30D", "V__PD_TGT", "V__AUTO_SALE_V", "V__AVG_L7D", "V__AVG_L4W", "V__DENSITY"]
SALES_COLS = ["X__PSF_TD", "X__PSF_L7D", "X__PSF_L30D", "X__FLR_L7D", "X__FLR_L30D", "X__ACH_L7D", "X__ACH_L30D",
              "V__PD_TGT", "V__PD_REV", "V__BGT_V", "V__SALE_TD", "V__SALE_MTD", "V__BGT_TD_V", "V__AUTO_SALE_PD", "V__AUTO_SALE_V",
              "V__AVG_L7D", "V__AVG_L4W", "G__MTD_ACH", "G__LYSP_GR",
              "V__MDL_GND", "V__CUR_GND", "V__AUTO_GND_L7D", "V__LYSP_GND", "G__CUR_MDL", "G__CUR_AUTO", "G__CUR_LYSP",
              "V__MDL_MBQ", "V__DISP_MBQ", "V__STK_0001", "G__FILL", "V__AUTO_STK_L7D", "V__SHORT_Q", "V__EXCESS_Q"]


def _explorer(key, prefix, name, stem, cfg, cols, extra_dims, tiles, meta=_meta, source=SOURCE, levels=LEVELS,
              grain=("DAY_LBL", "ST_CD", "MAJ_CAT"), first=None, search_more=(), rank="", **link):
    return Explorer(
        key=key, prefix=prefix, name=name, read=_read, connect=_connect, meta=meta, source=source,
        source_label="ST-MJ Explorer + DFS gondola plan + DFS ST-MJ windows", levels=levels,
        presets={"store": ["ZONE", "REG", "ST"], "product": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]}, cfg_table=cfg,
        default_cols=cols, tile_sql=tiles, grain=list(grain),
        first_dims=(first or COMMON_DIMS) + extra_dims + [("DAY_LBL", "DATE")],
        search=["ZONE", "REG", "ST", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "DAY", "MON"] + list(search_more), rank_sql="SUM(1)", sort_re=r"^V__CUR_GND$|^V__SALE_MTD$",
        file_stem=stem, rebuild=_rebuild, unique_grain=True, rollup=True, detail_levels=[],
        level_extras={"ST": [("ZONE", "ZONE"), ("REG", "REG")]},
        # 23-Nov-2026 LINKED COLUMNS: every ST-ARTICLE and ST-MJ column, on each row's own as-at day (AS_OF_DT); the gaps
        # are not offered as sources. Their rows copy STMJ_EXP's, split store x maj-cats too - same guard as ST-MJ.
        # (02-Dec-2026 Sales Gap: a store x maj-cat's range-segment rows are such a split - the value sits on one of them)
        link_keys={"ST": "ST_CD", "MJ": "MAJ_CAT", "DATE": "AS_OF_DT"}, link_grain=["ST", "MJ"], link_source=False,
        link_rank="DIV NULLS LAST, SUB_DIV NULLS LAST, SEG NULLS LAST" + rank, link_gate=(T_META,), **link)


DISPLAY = _explorer("dispgap", "/api/v1/mis/display-gap", "Display Gap", "DISPLAY_GAP", f"{SCH}.DISP_GAP_X_CFG", DISPLAY_COLS,
                    [("HV_L7D_L30D", "GP-H/V STATUS (L-7D-30D)")],
                    {"T_CUR": "SUM(CUR_GND)", "T_MDL": "SUM(MDL_GND)", "T_STORES": "COUNT(DISTINCT ST_CD)"},
                    # 23-Nov-2026 PARENT LINKS: the ONE gap source (Display and Sales Gap share rows and catalogue) for finer
                    # explorers (ST-ARTICLE): its rows summed per store x maj-cat x day in PULSE.XLINK_DISPGAP_ST_MJ
                    link_parent=True, link_name="Display / Sales Gap")
SALES = _explorer("salegap", "/api/v1/mis/sales-gap", "Sales Gap", "SALES_GAP", f"{SCH}.SALE_GAP_X_CFG", SALES_COLS,
                  [("HV_L7D_L30D", "GP-H/V STATUS (L-7D-30D)"), ("GP_GAP", "GP-ACH% GAP"), ("SALE_GAP", "SALES GAP")],
                  # (02-Dec-2026: T_BGT dropped - the flat view sums tiles row by row, which would count a maj-cat's
                  # budget once per range segment; the page shows only the as-of / row-count tiles)
                  {"T_MTD": "SUM(SALE_MTD)", "T_STORES": "COUNT(DISTINCT ST_CD)"},
                  # 02-Dec-2026 (user: grid / range segment under the Product filter): one row per store x maj-cat x
                  # range segment - see SALES_SOURCE / _meta_sales; Display Gap stays store x maj-cat
                  meta=_meta_sales, source=SALES_SOURCE, levels=SALES_LEVELS, grain=("DAY_LBL", "ST_CD", "MAJ_CAT", "RNG_SEG", "GRID_VAL"),
                  first=[(c, lb) for c, lb in COMMON_DIMS if c != "SSN" and c != "BK_FLD"] + [("RNG_SEG", "RNG SEG"), ("GRID_VAL", "GRID VALUE"),
                                                                                              ("SSN", "SSN"), ("BK_FLD", "BOOK FLD ST_STATUS")],
                  search_more=("RNG_SEG", "GV"), rank=", RNG_SEG, GRID_VAL",
                  link_part=["GRID"], weigh=("GK", _weigh),   # linked columns: one row per store x maj-cat in EACH grid (engine split guard)
                  pick={"key": "GRID", "col": "GRID", "label": "Grid", "default": "RNG",
                        "options": [{"value": k, "label": lab} for k, lab, _c in GRIDS]})
