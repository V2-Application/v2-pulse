"""DC MAJ-CAT and DC GENERIC (23-Nov-2026: DC-MAJ-CAT-FORMAT-AS-PER-RAM SIR.xlsx sheet DC-MJ, DC-GEN-ART-ART-FORMAT-AS-PER-RAM SIR.xlsx
sheet DC-GEN-ART; header-only templates, row 7). "DC" = the company-wide planning view for the distribution centre: what the
whole store network needs (GND, display MBQ, budget) and sells against what the DCs hold.

Two MIS explorers on the shared engine, one row per hierarchy item per as-at day, built into two small tables after every new
Display / Sales Gap build (= ST-MJ Explorer build) AND ST-ARTICLE build of the SAME day, so they open in seconds:

  PULSE.DC_MJ_ROWS    as-at day x SEG x DIV x SUB_DIV x MAJ_CAT                                   (~1.3k rows a day)
  PULSE.DC_GEN_ROWS   as-at day x SEG x DIV x SUB_DIV x MAJ_CAT x generic article x new colour code x MRP x range segment
                      x merge vendor (the DFS DC-MJ-GEN-CLR grain)                                 (~3.5 lakh rows a day)
  PULSE.DC_RPT_META   one row per build (both tables): as-at day, sources used, rows, seconds

Sources (all of one as-at day):
  PULSE.MRST_GAP_ROWS (Display / Sales Gap, store x maj-cat)   GND (model / current / auto L-7D / auto L-4WK / LYSP), model MBQ,
                      display MBQ, month budget, budget till date, DFS auto sale, DFS H/V status (L-7D vs L-30D)
  PULSE.ST_ART_EXP (ST-ARTICLE, store x article)               sale TD / MTD / L-7D / L-4WK, 0001 stock, total store stock
  PULSE.ST_ART_X_DT (Day Trend per store x article)            STR and GP-PSF components per window (TD / MTD / L7D / L30D)
  AKS_SILVER.SLV_DC_STOCK_LOC_SNAP_<yyyymmdd> (DC x article)   the DCs' warehouse stock: DH24 / DW01 / DK04 Q_TOTAL / V_TOTAL and
                      the MSA V02 location of each DC (newest snapshot on or before the as-at day, from SLV_DC_STOCK_LOC_META)

Rules (sums first, divide last, so every group / total is right):
  - gap columns: DC Maj-cat = SUM over all stores (totals = the gap report's). DC Generic splits each store x maj-cat value over
    that pair's ST-ARTICLE rows by sale share - w = row L-7D sale / pair's (each clipped at 0), else L-4WK sale, else 0001 stock,
    else 1 / rows (FLOAT) - and sums the shares to the generic row; pairs without ST-ARTICLE rows go to one "(no article)" row
    per maj-cat, so a maj-cat's generic rows add up to its DC Maj-cat row exactly.
  - GND gaps = ratios of sums (as Display Gap): BGT VS MODEL = CUR / MDL, BGT VS AUTO = AUTO L-7D / CUR and CUR / AUTO L-7D,
    BGT VS LYSP = CUR / LYSP.
  - STR = stock value / cost of sale (sale - margin), GP-PSF = margin (area-weighted) / area-days - the ST-ARTICLE "Day Trend
    (article)" XD_K_<w>__STR / __GP_PSF formulas; L-WK = the L30D window. DIV-*-GP = the division's GP-PSF over the whole
    company (all its maj-cats), on every row of the division; DIV-*-GP-ACH = 100 x row GP-PSF / DIV GP-PSF; blank above one
    division.
  - DC stock: DH24 / DW01 / DK04 = the snapshot's Q_TOTAL / V_TOTAL per DC (NOT ST-ARTICLE's K_DH24_PRD / K_DW01_PRD: those are
    DC stock earmarked per store, ~40x smaller, and already inside total store stock). MSA-V02-Q = Q_DH24_MSA_V02 + Q_DW01_MSA_V02
    + Q_DK04_MSA_V02 (a location inside the DCs' totals). CO-STK-V = total store stock V (K_TOTAL_STORE_STOCK__STOCK_V, all store
    slocs incl. the store-earmarked DC / hub stock) + DH24 + DW01 + DK04 V_TOTAL. DC-only articles take the snapshot's own
    hierarchy (merge vendor = its VENDOR_NAME).
  - H-V: DC Maj-cat = stores per DFS H/V status (HV_L7D_L30D) as "HH n · H n · V n · VV n" + count columns; ST-ART-H-V-COUNT =
    store x maj-cat pairs in HH or H (the "hot" stores). DC Generic = the generic's own L-7D GP-ACH vs its division, banded by the
    HV_* thresholds below; ST-GEN-HH / H / V / VV-COUNT (22-Dec-2026) = rows of DFS's REPORTING.T_ST_MJ_GEN_CLR (store x generic
    x colour) of the row with that TR_NOW__HV_STATUS, newest DC day only (see _hvst_sql); a click opens that table so filtered.
  - TD-TGT = month budget / days of month, PD-AUTO-SALE = DFS auto sale / days of month, MTD-PD-SALE-V = MTD / day of month,
    SALE-ACH = 100 x MTD sale / budget till date, L-7D-AVG = L-7D / 7, L-4WK-AVG = L-4WK / 30 (the gap report's conventions).
API: /api/v1/mis/dc-mj, /api/v1/mis/dc-gen (explorer routes).
"""
import collections as _co
import json
import logging
import re
import threading
import time
import uuid
from calendar import monthrange
from datetime import date, datetime, timedelta

from .mis_dfs_rpt_explorers import TIME_COLS, TIME_LEVELS, TIME_SQL, V_CAL
from . import mis_article_photo as art_photo
from . import mis_ref_tables as ref_tr
from .mis_explorer_engine import Explorer, make_reader
from .mis_row_access import only_full as _only_full
from .mis_var_explorer import IST, NOW_IST

log = logging.getLogger("pulse.dc_rpt")
SCH = "V2RETAIL.PULSE"
T_MJ, T_GEN, T_META = f"{SCH}.DC_MJ_ROWS", f"{SCH}.DC_GEN_ROWS", f"{SCH}.DC_RPT_META"
CFG_MJ, CFG_GEN = f"{SCH}.DC_MJ_X_CFG", f"{SCH}.DC_GEN_X_CFG"
T_GAP, T_GAP_META = f"{SCH}.MRST_GAP_ROWS", f"{SCH}.MRST_GAP_META"
T_ART, T_ART_META, T_XDT = f"{SCH}.ST_ART_EXP", f"{SCH}.ST_ART_EXP_META", f"{SCH}.ST_ART_X_DT"
DC_SNAP_META, DC_SNAP_SCH = "V2RETAIL.AKS_SILVER.SLV_DC_STOCK_LOC_META", "V2RETAIL.AKS_SILVER"
DCS = ("DH24", "DW01", "DK04")
# 23-Nov-2026: DC Generic H-V band - the generic's L-7D GP-PSF as % of its division's (DIV-L-7D-GP-ACH)
HV_HH_MIN, HV_H_MIN, HV_V_MIN = 150, 100, 70      # HH >= 150 %, H 100-150, V 70-100, VV < 70, NA = no GP-PSF
KEEP_DAYS = 10
STALE_MIN = 90
MON3 = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
_read, _connect = make_reader("mis-dc-rpt")
_lock = threading.Lock()
_MC = {"mj": None, "gen": None, "at": 0.0}

# ── the measure columns of the build tables ──
SPLIT = ["MDL_GND", "CUR_GND", "AUTO_GND_L7D", "AUTO_GND_L4W", "LYSP_GND", "MDL_MBQ", "DISP_MBQ", "BGT_V", "BGT_TD_V", "AUTO_SALE_V"]
WINS = ["TD", "MTD", "L7D", "L30D"]
XD_PARTS = [("STK_V", "STK_V"), ("SALE_V", "SALE_V"), ("GM_V", "GM_V"), ("HGM", "HGM_V"), ("AREA", "AREA")]   # (our name, X_DT part)
XD = [f"XD_{p}_{w}" for w in WINS for p, _x in XD_PARTS]
ART = [("N_ROWS", "1"), ("SALE_TD", "e.S_TD__SALE_V"), ("SALE_MTD", "e.S_MTD__SALE_V"), ("SALE_L7D", "e.S_LAST_7DAYS__SALE_V"),
       ("SALE_L4W", "e.S_LAST_4WEEK__SALE_V"), ("STK_0001", "e.K_0001__STOCK_Q"), ("STK_0001_V", "e.K_0001__STOCK_V"),
       ("STORE_STK_Q", "e.K_TOTAL_STORE_STOCK__STOCK_Q"), ("STORE_STK_V", "e.K_TOTAL_STORE_STOCK__STOCK_V")]
DCM = ["DH24_Q", "DH24_V", "DW01_Q", "DW01_V", "DK04_Q", "DK04_V", "MSA_V02_Q", "MSA_V02_V"]
HV_N = ["HV_HH_N", "HV_H_N", "HV_V_N", "HV_VV_N", "HV_NA_N", "N_PAIRS"]
DIVC = [f"DIV_{p}_{w}" for w in WINS for p in ("HGM", "AREA")]
MEAS = SPLIT + [a for a, _e in ART] + XD + DCM
H_MJ = ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]
H_GEN = H_MJ + ["GEN_ART", "NEW_COLOR_CODE", "MRP", "REG_SEG", "MERGE_VENDOR_NAME"]
NO_ART = "(no article)"

META_DDL = (f"CREATE TABLE IF NOT EXISTS {T_META} (AS_OF DATE, STATUS VARCHAR, STARTED_AT TIMESTAMP_NTZ, FINISHED_AT TIMESTAMP_NTZ,"
            " ROWS_MJ NUMBER, ROWS_GEN NUMBER, SECONDS NUMBER, ERROR VARCHAR, BY_WHO VARCHAR, SRC_BUILD NUMBER, GAP_SRC NUMBER,"
            " XD_AS_OF DATE, DC_SNAP VARCHAR)")


from fastapi import Depends as _DepF   # noqa: E402
_Full = _DepF(_only_full)   # 30-Dec-2026: own SQL, cannot be limited to a person's stores / products


def _ddl(table, kind):
    keys = H_MJ + (["GEN_ART", "GEN_ART_DESC", "NEW_COLOR_CODE", "MRP", "REG_SEG", "MERGE_VENDOR_NAME"] if kind == "gen" else [])
    extra = (HV_N if kind == "mj" else ["N_STORES", "ACH_L7D_DIV"]) + DIVC
    return (f"CREATE TABLE IF NOT EXISTS {table} (AS_OF DATE, " + ", ".join(f"{k} VARCHAR" for k in keys) + ", SSN VARCHAR, "
            + ", ".join(f"{c} FLOAT" for c in MEAS + extra) + ", DAY_N NUMBER, DIM_N NUMBER, HV_STATUS VARCHAR, N_HART FLOAT, N_VART FLOAT, N_HHART FLOAT, N_VVART FLOAT) CLUSTER BY (AS_OF)")


def _cols(kind):
    """04-Dec-2026: the build INSERT's column list - the _ddl columns + the later fixed ones, in table order. The ALC columns
    (filled by UPDATEs after the INSERT) are left out, so a positional INSERT no longer breaks when columns are added
    ("Insert value list does not match column list expecting 82 but got 74")."""
    keys = H_MJ + (["GEN_ART", "GEN_ART_DESC", "NEW_COLOR_CODE", "MRP", "REG_SEG", "MERGE_VENDOR_NAME"] if kind == "gen" else [])
    extra = (HV_N if kind == "mj" else ["N_STORES", "ACH_L7D_DIV"]) + DIVC
    return (["AS_OF"] + keys + ["SSN"] + MEAS + extra + ["DAY_N", "DIM_N", "HV_STATUS", "N_HART", "N_VART", "N_HHART", "N_VVART"]
            + (["OLD_CLR"] if kind == "gen" else []))


def _ensure(cur, t_mj=T_MJ, t_gen=T_GEN):
    cur.execute(META_DDL)
    cur.execute(_ddl(t_mj, "mj"))
    cur.execute(_ddl(t_gen, "gen"))
    # 24-Nov-2026: ST-ART H / V counts (store-articles at / above vs below their division's L-7D GP-PSF) - last two columns
    for t in (t_mj, t_gen):
        cur.execute(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS N_HART FLOAT")
        cur.execute(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS N_VART FLOAT")
        cur.execute(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS N_HHART FLOAT")   # 24-Nov-2026: four bands HH / H / V / VV
        cur.execute(f"ALTER TABLE {t} ADD COLUMN IF NOT EXISTS N_VVART FLOAT")
    cur.execute(f"ALTER TABLE {t_gen} ADD COLUMN IF NOT EXISTS OLD_CLR VARCHAR")   # 24-Nov-2026: ST-ART COLOR_CODE (photo key)
    # 03-Dec-2026: ARS allocation per generic x colour (see alc_sql): ALC_<col> sums, ALC_<col>_S / _N for the averages
    # 04-Dec-2026: one column per ALTER - Snowflake's "ADD COLUMN IF NOT EXISTS a, b" applies IF NOT EXISTS to the first
    # column only and fails on any later column that already exists ("column 'ALC_OPT_MBQ' already exists")
    for c in ALC_DB:
        cur.execute(f"ALTER TABLE {t_gen} ADD COLUMN IF NOT EXISTS {c} FLOAT")
    cur.execute(f"ALTER TABLE {t_gen} ADD COLUMN IF NOT EXISTS ALC_SESSION VARCHAR")
    # 03-Dec-2026: DC Maj-cat ART TYPE counts = the maj-cat's DC Generic counts added up (see alc_mj_sql)
    for t in ALC_AT:
        cur.execute(f"ALTER TABLE {t_mj} ADD COLUMN IF NOT EXISTS ALC_N_{t} FLOAT")
    cur.execute(f"ALTER TABLE {t_gen} ADD COLUMN IF NOT EXISTS ALC_ART_TYPE VARCHAR")   # 03-Dec-2026: see alc_type_sql


# ══ ALC (03-Dec-2026, user: DFS added Q_ALC__OPT_MBQ / Q_ALC__ALLOC_Q_MACHINE to VW_MIS_DC_MJ_GEN_CLR - DFS fills them with
# NULL; then "in allocation you have picked two columns, pick all columns"): every value column of the ARS ST-GEN-CLR ALC
# report (SILVER.VW_ALC_ST_GEN_CLR_ALC, same names) from its source BRONZE.ARS_ST_GEN_CLR - the LAST ARS session of the
# as-at day (or the newest before it), summed over stores per generic x new colour and written on ONE row of that generic x
# colour (the one with the most stores), so every total adds each generic x colour once. The report's AVG columns are kept
# as sum + count of the ARS rows (ALC_<c>_S / _N), so any subtotal = the report's own average.
ARS_GC = "V2RETAIL.BRONZE.ARS_ST_GEN_CLR"
ALC_SUM = ["ROWS", "OPT_MBQ", "HOLD_MBQ_BU", "BEFORE_ST_TTL", "AFTER_STK_TTL_Q", "VAR_SHORT_BU", "PD_SALE", "OPT_REQ",
           "OPT_REQ_WH", "ALLOC_Q_MACHINE", "HOLD_QTY", "HOLD_Q_INIT", "HOLD_Q_CLS", "FROM_HOLD_QTY", "BGT_SZ_COUNT",
           "SZ_COUNT_WITH_MSA", "SZ_COUNT_AFTER_ALC"]
ALC_AVG = ["MRP", "ACC_DENSISTY", "ALC_DAYS", "FIRST_AGING", "MAX_I_ROD", "ALC_I_ROD", "BEFORE_FILL_RATE_PCT",
           "AFTER_FILL_RATE_PCT"]
# ART TYPE COUNTS (03-Dec-2026, user: "in dc report add column art_type count and on hyperlink open store report only those
# stores"): per generic x colour, the stores whose ARS article type (ART_TYPE of the same ARS session) is TBL / L / TBC /
# RL / MIX. A count opens those stores (POST /hv-stores with the type as the band - see _at_list).
# 04-Dec-2026 (user: "we have using art type alc, now use art type final alc"): ARS ART_TYPE_FINAL (UNQ / L / NL / RL / WRL /
# MIX) in place of ART_TYPE (TBL / L / TBC / RL / MIX); ARS fills ART_TYPE_FINAL from the 03-Dec-2026 session on - earlier
# days have no final type (counts 0, no ART_TYPE_FINAL text)
ALC_AT = ["UNQ", "L", "NL", "RL", "WRL", "MIX"]
ALC_AT_COL = "ART_TYPE_FINAL"
ALC_DB = ([f"ALC_{c}" for c in ALC_SUM] + [f"ALC_{c}_{x}" for c in ALC_AVG for x in ("S", "N")]
          + [f"ALC_N_{t}" for t in ALC_AT])


def alc_agg():
    """SELECT terms over ARS_ST_GEN_CLR rows -> the ALC_DB columns."""
    return ", ".join(["COUNT(*)::FLOAT AS ALC_ROWS"]
                     + [f"SUM(TRY_TO_DOUBLE({c})) AS ALC_{c}" for c in ALC_SUM if c != "ROWS"]
                     + [f"SUM(TRY_TO_DOUBLE({c})) AS ALC_{c}_S, COUNT(TRY_TO_DOUBLE({c}))::FLOAT AS ALC_{c}_N" for c in ALC_AVG]
                     + [f"COUNT(DISTINCT IFF(UPPER(TRIM({ALC_AT_COL})) = '{t}', TRIM(ST_CD), NULL))::FLOAT AS ALC_N_{t}" for t in ALC_AT])


def alc_mj_sql(days, t_mj=T_MJ, t_gen=T_GEN):
    """DC Maj-cat ART TYPE counts (03-Dec-2026, user: "add same art type count in DC Maj-cat also"): per maj-cat the sum of
    its DC Generic counts (store x generic x colour lines of each ARS article type), so both reports total the same."""
    vals = ", ".join(f"'{d}'::DATE" for d in days)
    n = [f"ALC_N_{t}" for t in ALC_AT]
    return f"""UPDATE {t_mj} t SET {', '.join(f'{c} = s.{c}' for c in n)} FROM (
SELECT AS_OF, {', '.join(H_MJ)}, {', '.join(f'SUM({c}) AS {c}' for c in n)} FROM {t_gen} WHERE AS_OF IN ({vals})
GROUP BY AS_OF, {', '.join(H_MJ)}) s
WHERE t.AS_OF = s.AS_OF AND {' AND '.join(f'EQUAL_NULL(t.{k}, s.{k})' for k in H_MJ)}"""


def alc_type_sql(days, t_gen=T_GEN):
    """ART_TYPE (03-Dec-2026, user: "I am taking the proper column name art_type, which is not there"): the ARS article types
    the generic x colour's stores have, in the order TBL / L / TBC / RL / MIX ("TBL", "TBL/RL" ...), on EVERY row of the
    generic x colour - a text column to filter / group by (the counts say how many stores of each)."""
    vals = ", ".join(f"'{d}'::DATE" for d in days)
    lst = ", ".join(f"IFF(ALC_N_{t} > 0, '{t}', NULL)" for t in ALC_AT)
    return f"""UPDATE {t_gen} t SET ALC_ART_TYPE = s.T FROM (
SELECT AS_OF, GEN_ART, NEW_COLOR_CODE, NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT({lst}), '/'), '') AS T
FROM {t_gen} WHERE AS_OF IN ({vals}) AND ALC_SESSION IS NOT NULL) s
WHERE t.AS_OF = s.AS_OF AND t.GEN_ART = s.GEN_ART AND EQUAL_NULL(t.NEW_COLOR_CODE, s.NEW_COLOR_CODE)"""


def alc_sql(days, t_gen=T_GEN):
    """UPDATE of the ALC columns for the as-at days `days` (ISO strings), each with its own ARS session."""
    vals = ", ".join(f"('{d}'::DATE)" for d in days)
    lo = (min(date.fromisoformat(d) for d in days) - timedelta(days=10)).strftime("%Y%m%d")
    return f"""UPDATE {t_gen} t SET {', '.join(f'{c} = s.{c}' for c in ALC_DB)}, ALC_SESSION = s.SID FROM (
WITH dd AS (SELECT COLUMN1 AS D FROM VALUES {vals}),
ses AS (SELECT DISTINCT SESSION_ID AS SID FROM {ARS_GC} WHERE SESSION_ID >= '{lo}'),
ss AS (SELECT dd.D, MAX(ses.SID) AS SID FROM dd JOIN ses ON ses.SID < TO_CHAR(DATEADD(day, 1, dd.D), 'YYYYMMDD') GROUP BY 1),
a AS (SELECT ss.D, ss.SID, TO_VARCHAR(TRY_TO_NUMBER(TRIM(g.GEN_ART))) AS G, TRIM(g.CLR) AS C, {alc_agg()}
      FROM {ARS_GC} g JOIN ss ON ss.SID = g.SESSION_ID GROUP BY 1, 2, 3, 4),
r AS (SELECT AS_OF, {', '.join(H_GEN)}, ROW_NUMBER() OVER (PARTITION BY AS_OF, GEN_ART, NEW_COLOR_CODE
                ORDER BY N_STORES DESC NULLS LAST, MRP, REG_SEG, MERGE_VENDOR_NAME, SEG, DIV, SUB_DIV, MAJ_CAT) AS RN
      FROM {t_gen} WHERE AS_OF IN (SELECT D FROM dd) AND GEN_ART <> '{NO_ART}')
SELECT r.*, a.SID, {', '.join('a.' + c for c in ALC_DB)}
FROM r JOIN a ON a.D = r.AS_OF AND a.G = r.GEN_ART AND a.C = r.NEW_COLOR_CODE WHERE r.RN = 1) s
WHERE t.AS_OF = s.AS_OF AND {' AND '.join(f'EQUAL_NULL(t.{k}, s.{k})' for k in H_GEN)}"""


# ══ the build ═══════════════════════════════════════════════════════════════════════════════════════
def _sum(cols, f="SUM({c})"):
    return ", ".join(f.format(c=c) + f" AS {c}" for c in cols)


def _nulls(cols):
    return ", ".join(f"NULL::FLOAT AS {c}" for c in cols)


def build_sqls(as_of: date, dc_snap: str | None, t_mj=T_MJ, t_gen=T_GEN, tmp=f"{SCH}.DC_RPT_TMP"):
    """The statements of one build, in order: temp tables (DDL, outside the transaction), then [DELETE + INSERT] x 2.
    dc_snap = the AKS_SILVER snapshot table name (None: the DC stock columns stay NULL)."""
    d = as_of.isoformat()
    dim = monthrange(as_of.year, as_of.month)[1]
    A, P, D = f"{tmp}_A", f"{tmp}_P", f"{tmp}_D"
    # 24-Nov-2026: a store x article's L-7D GP-PSF as % of its division's - HH >= 150, H 100-150, V 70-100, VV < 70
    _ok = "x.XD_L7D__AREA > 0 AND dv.DPSF > 0"
    _r = "(100 * (x.XD_L7D__HGM_V / x.XD_L7D__AREA) / dv.DPSF)"
    xd_sel = ", ".join(f"SUM(x.XD_{w}__{x})::FLOAT AS XD_{p}_{w}" for w in WINS for p, x in XD_PARTS)
    art_sel = ", ".join(f"SUM({e})::FLOAT AS {a}" for a, e in ART)
    pre = [
        # store x generic-row aggregates of ST-ARTICLE (+ its Day Trend components) and the three share bases (clipped at 0)
        # 24-Nov-2026 (user: "ST-ART H-V count - want separate H and V count"): each store x article is H when its own L-7D
        # GP-PSF is at / above HV_H_MIN % of its division's (company) L-7D GP-PSF, V below; no GP-PSF = not counted
        f"""CREATE OR REPLACE TEMPORARY TABLE {A} AS
WITH dv AS (SELECT e.DIV AS DV, SUM(x.XD_L7D__HGM_V) / NULLIF(SUM(x.XD_L7D__AREA), 0) AS DPSF
            FROM {T_ART} e JOIN {T_XDT} x ON x.XD_ST = TRIM(e.ST_CD) AND x.XD_ART = TO_VARCHAR(e.ARTICLE_NUMBER) AND x.XD_AS_OF = '{d}'::DATE
            WHERE e.AS_OF_DT = '{d}'::DATE GROUP BY 1)
SELECT TRIM(e.ST_CD) AS ST_CD, e.SEG, e.DIV, e.SUB_DIV, TRIM(e.MAJ_CAT) AS MAJ_CAT, TO_VARCHAR(e.GEN_ART_NUMBER) AS GEN_ART,
  MAX(e.GEN_ART_DESC) AS GEN_ART_DESC, e.NEW_COLOR_CODE, e.MRP, e.REG_SEG, e.MERGE_VENDOR_NAME, MAX(e.SSN) AS SSN, {art_sel}, {xd_sel},
  SUM(GREATEST(NVL(e.S_LAST_7DAYS__SALE_V, 0), 0))::FLOAT AS B7, SUM(GREATEST(NVL(e.S_LAST_4WEEK__SALE_V, 0), 0))::FLOAT AS B4,
  SUM(GREATEST(NVL(e.K_0001__STOCK_Q, 0), 0))::FLOAT AS BS,
  SUM(IFF({_ok} AND {_r} >= {HV_H_MIN} AND {_r} < {HV_HH_MIN}, 1, 0))::FLOAT AS N_HART,
  SUM(IFF({_ok} AND {_r} >= {HV_V_MIN} AND {_r} < {HV_H_MIN}, 1, 0))::FLOAT AS N_VART,
  SUM(IFF({_ok} AND {_r} >= {HV_HH_MIN}, 1, 0))::FLOAT AS N_HHART,
  SUM(IFF({_ok} AND {_r} < {HV_V_MIN}, 1, 0))::FLOAT AS N_VVART
FROM {T_ART} e LEFT JOIN {T_XDT} x ON x.XD_ST = TRIM(e.ST_CD) AND x.XD_ART = TO_VARCHAR(e.ARTICLE_NUMBER) AND x.XD_AS_OF = '{d}'::DATE
LEFT JOIN dv ON dv.DV = e.DIV
WHERE e.AS_OF_DT = '{d}'::DATE
GROUP BY TRIM(e.ST_CD), e.SEG, e.DIV, e.SUB_DIV, TRIM(e.MAJ_CAT), TO_VARCHAR(e.GEN_ART_NUMBER), e.NEW_COLOR_CODE, e.MRP, e.REG_SEG, e.MERGE_VENDOR_NAME""",
        # the gap's store x maj-cat pairs (82 pairs sit on two rows - always summed)
        f"""CREATE OR REPLACE TEMPORARY TABLE {P} AS
SELECT TRIM(ST_CD) AS ST_CD, TRIM(MAJ_CAT) AS MAJ_CAT, {_sum(SPLIT, 'SUM({c})::FLOAT')}
FROM {T_GAP} WHERE AS_OF = '{d}'::DATE GROUP BY 1, 2"""]
    if dc_snap:
        dsum = ", ".join([f"SUM(IFF(s.DC_CD = '{dc}', s.Q_TOTAL, 0))::FLOAT AS {dc}_Q, SUM(IFF(s.DC_CD = '{dc}', s.V_TOTAL, 0))::FLOAT AS {dc}_V"
                          for dc in DCS])
        msa_q = " + ".join(f"NVL(s.Q_{dc}_MSA_V02, 0)" for dc in DCS)
        msa_v = " + ".join(f"NVL(s.V_{dc}_MSA_V02, 0)" for dc in DCS)
        pick = lambda c, f: f"IFF(am.AN IS NULL, {f}, am.{c})"   # noqa: E731 - the whole article's attributes from ONE source
        pre.append(f"""CREATE OR REPLACE TEMPORARY TABLE {D} AS
WITH am AS (SELECT TO_VARCHAR(ARTICLE_NUMBER) AS AN, MAX(SEG) AS SEG, MAX(DIV) AS DIV, MAX(SUB_DIV) AS SUB_DIV, MAX(TRIM(MAJ_CAT)) AS MAJ_CAT,
              MAX(TO_VARCHAR(GEN_ART_NUMBER)) AS GEN_ART, MAX(GEN_ART_DESC) AS GEN_ART_DESC, MAX(NEW_COLOR_CODE) AS NEW_COLOR_CODE, MAX(MRP) AS MRP,
              MAX(REG_SEG) AS REG_SEG, MAX(MERGE_VENDOR_NAME) AS MERGE_VENDOR_NAME, MAX(SSN) AS SSN
            FROM {T_ART} GROUP BY 1)
SELECT {pick('SEG', 's.SEG')} AS SEG, {pick('DIV', 's.DIV')} AS DIV, {pick('SUB_DIV', 's.SUB_DIV')} AS SUB_DIV,
  {pick('MAJ_CAT', 'TRIM(s.MAJ_CAT)')} AS MAJ_CAT, {pick('GEN_ART', 'NVL(TO_VARCHAR(TRY_TO_NUMBER(s.GEN_ART_NUMBER)), s.GEN_ART_NUMBER)')} AS GEN_ART,
  MAX({pick('GEN_ART_DESC', 's.GEN_ART_DESC')}) AS GEN_ART_DESC, {pick('NEW_COLOR_CODE', 's.NEW_COLOR_CODE')} AS NEW_COLOR_CODE,
  {pick('MRP', 's.MRP')} AS MRP, {pick('REG_SEG', 's.REG_SEG')} AS REG_SEG, {pick('MERGE_VENDOR_NAME', 's.VENDOR_NAME')} AS MERGE_VENDOR_NAME,
  MAX(am.SSN) AS SSN, {dsum}, SUM({msa_q})::FLOAT AS MSA_V02_Q, SUM({msa_v})::FLOAT AS MSA_V02_V
FROM {DC_SNAP_SCH}.{dc_snap} s LEFT JOIN am ON am.AN = NVL(TO_VARCHAR(TRY_TO_NUMBER(s.ARTICLE_NUMBER)), s.ARTICLE_NUMBER)
WHERE s._G = 0 AND s.DC_CD IN ({', '.join(f"'{x}'" for x in DCS)})
GROUP BY 1, 2, 3, 4, 5, 7, 8, 9, 10""")
    else:
        pre.append(f"CREATE OR REPLACE TEMPORARY TABLE {D} AS SELECT " + ", ".join(f"NULL::VARCHAR AS {k}" for k in H_GEN + ["GEN_ART_DESC", "SSN"])
                   + f", {_nulls(DCM)} WHERE 1 = 0")

    art_cols = [a for a, _e in ART] + XD
    div_win = ", ".join(f"SUM(XD_{p}_{w}) OVER (PARTITION BY DIV) AS DIV_{p}_{w}" for w in WINS for p in ("HGM", "AREA"))

    # ── DC Maj-cat ──
    hv_cnt = ", ".join(f"COUNT(DISTINCT IFF(HV_L7D_L30D = '{k}', TRIM(ST_CD), NULL))::FLOAT AS HV_{k}_N" for k in ("HH", "H", "V", "VV"))
    mj = f"""INSERT INTO {t_mj} ({', '.join(_cols('mj'))})
WITH u AS (
  SELECT SEG, DIV, SUB_DIV, TRIM(MAJ_CAT) AS MAJ_CAT, MAX(SSN) AS SSN, {_sum(SPLIT, 'SUM({c})::FLOAT')}, {_nulls(art_cols)}, {_nulls(DCM)},
    {hv_cnt}, COUNT(DISTINCT IFF(NVL(HV_L7D_L30D, 'NA') IN ('HH', 'H', 'V', 'VV'), NULL, TRIM(ST_CD)))::FLOAT AS HV_NA_N,
    COUNT(DISTINCT TRIM(ST_CD))::FLOAT AS N_PAIRS
  FROM {T_GAP} WHERE AS_OF = '{d}'::DATE GROUP BY 1, 2, 3, 4
  UNION ALL
  SELECT SEG, DIV, SUB_DIV, MAJ_CAT, MAX(SSN), {_nulls(SPLIT)}, {_sum(art_cols)}, {_nulls(DCM)}, {_nulls(HV_N)} FROM {A} GROUP BY 1, 2, 3, 4
  UNION ALL
  SELECT SEG, DIV, SUB_DIV, MAJ_CAT, MAX(SSN), {_nulls(SPLIT)}, {_nulls(art_cols)}, {_sum(DCM)}, {_nulls(HV_N)} FROM {D} GROUP BY 1, 2, 3, 4),
g AS (SELECT SEG, DIV, SUB_DIV, MAJ_CAT, MAX(SSN) AS SSN, {_sum(MEAS + HV_N)} FROM u GROUP BY 1, 2, 3, 4)
SELECT '{d}'::DATE, SEG, DIV, SUB_DIV, MAJ_CAT, SSN, {', '.join(MEAS + HV_N)}, {div_win}, {as_of.day}, {dim},
  -- 24-Nov-2026 (user: "H-V status column showing wrong"): the maj-cat's OWN status - its L-7D GP-PSF as % of its division's
  -- (= DIV-L-7D-GP-ACH): HH >= 150, H 100-150, V 70-100, VV < 70, NA = no GP-PSF. The DFS store counts stay as X__HV_* columns.
  CASE WHEN 100 * (XD_HGM_L7D / NULLIF(XD_AREA_L7D, 0))
            / NULLIF(SUM(XD_HGM_L7D) OVER (PARTITION BY DIV) / NULLIF(SUM(XD_AREA_L7D) OVER (PARTITION BY DIV), 0), 0) IS NULL THEN 'NA'
       WHEN 100 * (XD_HGM_L7D / NULLIF(XD_AREA_L7D, 0))
            / NULLIF(SUM(XD_HGM_L7D) OVER (PARTITION BY DIV) / NULLIF(SUM(XD_AREA_L7D) OVER (PARTITION BY DIV), 0), 0) >= {HV_HH_MIN} THEN 'HH'
       WHEN 100 * (XD_HGM_L7D / NULLIF(XD_AREA_L7D, 0))
            / NULLIF(SUM(XD_HGM_L7D) OVER (PARTITION BY DIV) / NULLIF(SUM(XD_AREA_L7D) OVER (PARTITION BY DIV), 0), 0) >= {HV_H_MIN} THEN 'H'
       WHEN 100 * (XD_HGM_L7D / NULLIF(XD_AREA_L7D, 0))
            / NULLIF(SUM(XD_HGM_L7D) OVER (PARTITION BY DIV) / NULLIF(SUM(XD_AREA_L7D) OVER (PARTITION BY DIV), 0), 0) >= {HV_V_MIN} THEN 'V'
       ELSE 'VV' END,
  hc.C_H, hc.C_V, hc.C_HH, hc.C_VV
-- 24-Nov-2026 (user: "in this count show maj-cat level, not article"): DC Maj-cat counts STORES (store x maj-cat) per band -
-- the store's own L-7D GP-PSF of the maj-cat as % of its division's company L-7D GP-PSF (the same yardstick as H-V-STATUS)
FROM g LEFT JOIN (
  WITH sm AS (SELECT SEG, DIV, SUB_DIV, MAJ_CAT, ST_CD, SUM(XD_HGM_L7D) AS SH, SUM(XD_AREA_L7D) AS SA FROM {A} GROUP BY 1, 2, 3, 4, 5),
  dp AS (SELECT DIV AS PDIV, SUM(SH) / NULLIF(SUM(SA), 0) AS DPSF FROM sm GROUP BY 1),
  sr AS (SELECT sm.*, IFF(SA > 0 AND dp.DPSF > 0, 100 * (SH / SA) / dp.DPSF, NULL) AS R FROM sm LEFT JOIN dp ON EQUAL_NULL(dp.PDIV, sm.DIV))
  SELECT SEG AS C_SEG, DIV AS C_DIV, SUB_DIV AS C_SUB, MAJ_CAT AS C_MJ,
    SUM(IFF(R >= {HV_H_MIN} AND R < {HV_HH_MIN}, 1, 0))::FLOAT AS C_H, SUM(IFF(R >= {HV_V_MIN} AND R < {HV_H_MIN}, 1, 0))::FLOAT AS C_V,
    SUM(IFF(R >= {HV_HH_MIN}, 1, 0))::FLOAT AS C_HH, SUM(IFF(R < {HV_V_MIN}, 1, 0))::FLOAT AS C_VV
  FROM sr GROUP BY 1, 2, 3, 4) hc
  ON EQUAL_NULL(hc.C_SEG, g.SEG) AND EQUAL_NULL(hc.C_DIV, g.DIV) AND EQUAL_NULL(hc.C_SUB, g.SUB_DIV) AND EQUAL_NULL(hc.C_MJ, g.MAJ_CAT)"""

    # ── DC Generic ──
    gkeys = ", ".join(H_GEN)
    wexpr = ("IFF(P7 > 0, B7 / P7, IFF(P4 > 0, B4 / P4, IFF(PS > 0, BS / PS, N_ROWS / NULLIF(PN, 0))))::FLOAT")
    psf = "XD_HGM_L7D / NULLIF(XD_AREA_L7D, 0)"
    dpsf = "DIV_HGM_L7D / NULLIF(DIV_AREA_L7D, 0)"
    gen = f"""INSERT INTO {t_gen} ({', '.join(_cols('gen'))})
WITH w AS (SELECT a.*, SUM(B7) OVER (PARTITION BY ST_CD, MAJ_CAT) AS P7, SUM(B4) OVER (PARTITION BY ST_CD, MAJ_CAT) AS P4,
             SUM(BS) OVER (PARTITION BY ST_CD, MAJ_CAT) AS PS, SUM(N_ROWS) OVER (PARTITION BY ST_CD, MAJ_CAT) AS PN FROM {A} a),
s AS (SELECT w.*, {wexpr} AS WT FROM w),
u AS (
  SELECT s.ST_CD, {', '.join('s.' + k for k in H_GEN)}, s.GEN_ART_DESC, s.SSN, {', '.join(f'p.{c} * s.WT AS {c}' for c in SPLIT)},
    {', '.join('s.' + c for c in art_cols)}, {_nulls(DCM)}
  FROM s LEFT JOIN {P} p ON p.ST_CD = s.ST_CD AND p.MAJ_CAT = s.MAJ_CAT
  UNION ALL
  SELECT TRIM(g.ST_CD), g.SEG, g.DIV, g.SUB_DIV, TRIM(g.MAJ_CAT), '{NO_ART}', NULL, NULL, NULL, NULL, '{NO_ART}', g.SSN,
    {', '.join(f'g.{c}::FLOAT' for c in SPLIT)}, {_nulls(art_cols)}, {_nulls(DCM)}
  FROM {T_GAP} g WHERE g.AS_OF = '{d}'::DATE
    AND NOT EXISTS (SELECT 1 FROM {A} a WHERE a.ST_CD = TRIM(g.ST_CD) AND a.MAJ_CAT = TRIM(g.MAJ_CAT))
  UNION ALL
  SELECT NULL, {gkeys}, GEN_ART_DESC, SSN, {_nulls(SPLIT)}, {_nulls(art_cols)}, {', '.join(DCM)} FROM {D}),
g AS (SELECT {gkeys}, MAX(GEN_ART_DESC) AS GEN_ART_DESC, MAX(SSN) AS SSN, {_sum(MEAS)}, COUNT(DISTINCT ST_CD)::FLOAT AS N_STORES
      FROM u GROUP BY {gkeys}),
v AS (SELECT g.*, {div_win} FROM g)
SELECT '{d}'::DATE, SEG, DIV, SUB_DIV, MAJ_CAT, GEN_ART, GEN_ART_DESC, NEW_COLOR_CODE, MRP, REG_SEG, MERGE_VENDOR_NAME, SSN,
  {', '.join(MEAS)}, N_STORES, 100 * ({psf}) / NULLIF({dpsf}, 0) AS ACH_L7D_DIV, {', '.join(DIVC)}, {as_of.day}, {dim},
  CASE WHEN ACH_L7D_DIV IS NULL THEN 'NA' WHEN ACH_L7D_DIV >= {HV_HH_MIN} THEN 'HH' WHEN ACH_L7D_DIV >= {HV_H_MIN} THEN 'H'
       WHEN ACH_L7D_DIV >= {HV_V_MIN} THEN 'V' ELSE 'VV' END,
  hc.C_H, hc.C_V, hc.C_HH, hc.C_VV, oc.OCLR
-- 24-Nov-2026 (user: "click VV count shows HH stores too"): DC Generic counts STORES carrying the generic x colour row whose
-- Sales Gap GP-H/V L-30D (DFS) status of that maj-cat is the band - exactly the stores the count's Sales Gap popup lists with that status
FROM v LEFT JOIN (
  WITH gs AS (SELECT TRIM(ST_CD) AS GST, TRIM(MAJ_CAT) AS GMJ, MAX(HV_L7D_L30D) AS HVS FROM {T_GAP} WHERE AS_OF = '{d}'::DATE GROUP BY 1, 2),
  sr AS (SELECT a.*, gs.HVS FROM {A} a JOIN gs ON gs.GST = a.ST_CD AND gs.GMJ = a.MAJ_CAT)
  SELECT {', '.join(f'{k} AS C_{k}' for k in H_GEN)},
    COUNT(DISTINCT IFF(HVS = 'H', ST_CD, NULL))::FLOAT AS C_H, COUNT(DISTINCT IFF(HVS = 'V', ST_CD, NULL))::FLOAT AS C_V,
    COUNT(DISTINCT IFF(HVS = 'HH', ST_CD, NULL))::FLOAT AS C_HH, COUNT(DISTINCT IFF(HVS = 'VV', ST_CD, NULL))::FLOAT AS C_VV
  FROM sr GROUP BY {', '.join(str(i + 1) for i in range(len(H_GEN)))}) hc
  ON {' AND '.join(f'EQUAL_NULL(hc.C_{k}, v.{k})' for k in H_GEN)}
LEFT JOIN (SELECT TO_VARCHAR(GEN_ART_NUMBER) AS OGEN, NEW_COLOR_CODE AS ONEW, MAX(NULLIF(TRIM(COLOR_CODE), '')) AS OCLR
           FROM {T_ART} WHERE AS_OF_DT = '{d}'::DATE GROUP BY 1, 2) oc ON oc.OGEN = v.GEN_ART AND EQUAL_NULL(oc.ONEW, v.NEW_COLOR_CODE)"""
    tx = [f"DELETE FROM {t_mj} WHERE AS_OF = '{d}'::DATE", mj, f"DELETE FROM {t_gen} WHERE AS_OF = '{d}'::DATE", gen,
          alc_sql([d], t_gen), alc_type_sql([d], t_gen), alc_mj_sql([d], t_mj, t_gen)]   # 03-Dec-2026: ARS allocation (ALC) + maj-cat ART TYPE counts
    return pre, tx


# ══ sources and the build run ══
def _sources(cur):
    """The newest good Display / Sales Gap build and ST-ARTICLE build, the Day Trend day and the DC snapshot to use."""
    cur.execute(f"SELECT AS_OF, SRC_BUILD FROM {T_GAP_META} WHERE STATUS = 'OK' ORDER BY AS_OF DESC, FINISHED_AT DESC LIMIT 1")
    g = cur.fetchone()
    cur.execute(f"SELECT AS_OF, BUILD_ID FROM {T_ART_META} WHERE STATUS = 'OK' ORDER BY STARTED_AT DESC, BUILD_ID DESC LIMIT 1")
    a = cur.fetchone()
    out = {"gap_as_of": g[0] if g else None, "gap_src": g[1] if g else None, "art_as_of": a[0] if a else None, "art_build": a[1] if a else None,
           "xd_as_of": None, "dc_snap": None}
    if not (g and a) or g[0] != a[0]:
        return out
    try:
        cur.execute(f"SELECT MAX(XD_AS_OF) FROM {T_XDT}")
        out["xd_as_of"] = cur.fetchone()[0]
    except Exception:  # noqa: BLE001 - no Day Trend table: STR / GP-PSF stay blank
        pass
    try:
        cur.execute(f"SELECT TBL FROM {DC_SNAP_META} WHERE AS_OF_DT <= %s AND TBL IS NOT NULL ORDER BY AS_OF_DT DESC, LOADED_AT DESC LIMIT 1",
                    (a[0].isoformat(),))
        r = cur.fetchone()
        if r and re.match(r"^SLV_DC_STOCK_LOC_SNAP_\d{8}$", str(r[0])):
            cur.execute(f"SHOW TABLES LIKE '{r[0]}' IN SCHEMA {DC_SNAP_SCH}")
            if cur.fetchone():
                out["dc_snap"] = r[0]
    except Exception:  # noqa: BLE001 - no snapshot: DC stock columns stay blank
        log.exception("DC reports: no DC stock snapshot")
    return out


def _build(as_of: date, src: dict, who: str):
    t0 = time.time()
    conn = _connect(compute=True)
    try:
        cur = conn.cursor()
        pre, tx = build_sqls(as_of, src.get("dc_snap"))
        for q in pre:
            cur.execute(q)
        cur.execute("BEGIN")
        n = []
        for q in tx:
            cur.execute(q)
            if q.startswith("INSERT"):
                n.append(cur.rowcount)
        cur.execute("COMMIT")
        cur.execute(f"UPDATE {T_META} SET STATUS = 'OK', FINISHED_AT = {NOW_IST}, ROWS_MJ = %s, ROWS_GEN = %s, SECONDS = %s"
                    " WHERE AS_OF = %s AND STATUS = 'BUILDING'", (n[0], n[1], int(time.time() - t0), as_of.isoformat()))
        keep = (f" AS_OF <> LAST_DAY(AS_OF) AND AS_OF NOT IN (SELECT AS_OF FROM {T_META} WHERE STATUS = 'OK' GROUP BY AS_OF"
                f" ORDER BY AS_OF DESC LIMIT {KEEP_DAYS})")
        cur.execute(f"DELETE FROM {T_MJ} WHERE{keep}")
        cur.execute(f"DELETE FROM {T_GEN} WHERE{keep}")
        log.info("DC reports built %s: %s / %s rows in %ss by %s", as_of, n[0], n[1], int(time.time() - t0), who)
    except Exception as e:  # noqa: BLE001
        log.exception("DC reports build failed %s", as_of)
        try:
            cur = conn.cursor()
            cur.execute("ROLLBACK")
            cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', FINISHED_AT = {NOW_IST}, SECONDS = %s, ERROR = %s"
                        " WHERE AS_OF = %s AND STATUS = 'BUILDING'", (int(time.time() - t0), str(e)[:2000], as_of.isoformat()))
        except Exception:  # noqa: BLE001
            pass
    finally:
        _MC.update(mj=None, gen=None)
        conn.close()


def _start(who: str, force: bool = False, wait: bool = False) -> dict:
    with _lock:
        conn = _connect()
        try:
            cur = conn.cursor()
            _ensure(cur)
            _seed_cfg(cur)
            src = _sources(cur)
            if src["gap_as_of"] is None or src["art_as_of"] is None:
                return {"no_source": True}
            if src["gap_as_of"] != src["art_as_of"]:
                # both must describe the same day - the next ST-MJ / ST-ARTICLE build tick tries again
                return {"waiting": f"gap {src['gap_as_of']} vs ST-ARTICLE {src['art_as_of']}"}
            as_of = src["art_as_of"]
            cur.execute(f"UPDATE {T_META} SET STATUS = 'FAILED', ERROR = 'stopped answering (app restarted mid-build?)'"
                        f" WHERE STATUS = 'BUILDING' AND DATEDIFF(minute, STARTED_AT, {NOW_IST}) > {STALE_MIN}")
            cur.execute(f"SELECT STATUS, SRC_BUILD, GAP_SRC, XD_AS_OF, DC_SNAP, AS_OF FROM {T_META} ORDER BY STARTED_AT DESC LIMIT 40")
            hist = cur.fetchall()
            if any(h[0] == "BUILDING" for h in hist):
                return {"building": True}
            ok = [h for h in hist if h[0] == "OK" and h[5] == as_of]
            if ok and not force and ((ok[0][1] or 0) >= (src["art_build"] or 0) and (ok[0][2] or 0) >= (src["gap_src"] or 0)
                                     and ok[0][3] == src["xd_as_of"] and ok[0][4] == src["dc_snap"]):
                return {"up_to_date": as_of.isoformat()}
            # 24-Nov-2026: ONE build at a time across processes. The two API processes and the worker each have their own
            # _lock, and on 24-Nov two builds started 10 ms apart: both cleared the day and both inserted, so every row
            # was there twice. Each start now tags its META row; after inserting it, the earliest BUILDING row wins and
            # any other start removes its own row and leaves.
            tok = f"{who} #{uuid.uuid4().hex[:8]}"
            cur.execute(f"INSERT INTO {T_META} (AS_OF, STATUS, STARTED_AT, BY_WHO, SRC_BUILD, GAP_SRC, XD_AS_OF, DC_SNAP)"
                        f" SELECT %s, 'BUILDING', {NOW_IST}, %s, %s, %s, %s, %s",
                        (as_of.isoformat(), tok, src["art_build"], src["gap_src"],
                         src["xd_as_of"].isoformat() if src["xd_as_of"] else None, src["dc_snap"]))
            cur.execute(f"SELECT BY_WHO FROM {T_META} WHERE STATUS = 'BUILDING' ORDER BY STARTED_AT, BY_WHO LIMIT 1")
            first = cur.fetchone()
            if first and first[0] != tok:
                cur.execute(f"DELETE FROM {T_META} WHERE STATUS = 'BUILDING' AND BY_WHO = %s", (tok,))
                return {"building": True}
        finally:
            conn.close()
    if wait:
        _build(as_of, src, who)
    else:
        threading.Thread(target=_build, args=(as_of, src, who), name="dc-rpt-build", daemon=True).start()
    return {"building": as_of.isoformat(), "started": datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")}


def tick() -> dict:
    """Worker: rides on the ST-MJ Explorer job (after the Display / Sales Gap rows) and the ST-ARTICLE job - builds when both
    have a good build of the same day that is newer than the last DC build (or the Day Trend day / DC snapshot moved)."""
    return _start("schedule (new ST-MJ / ST-ARTICLE build)")


# ══ catalogue ══
def _mon(ready):
    try:
        return MON3[date.fromisoformat(str((ready or {}).get("as_of"))[:10]).month - 1]
    except Exception:  # noqa: BLE001
        return "CM"


def _catalogue(cols, mon, kind):
    S = lambda c: f"SUM({c})"   # noqa: E731
    def ratio(n, dn, k=100):
        return f"{k} * SUM({n}) / NULLIF(SUM({dn}), 0)"
    one_div = "COUNT(DISTINCT DIV) = 1"
    wl = {"TD": "TD", "MTD": "MTD", "L7D": "L-7D", "L30D": "L-4WK"}
    gnd = [("V__MDL_GND", "ST-MDL-GND", "x", S("MDL_GND")), ("V__CUR_GND", "CURRENT-GNG", "x", S("CUR_GND")),
           ("V__AUTO_GND_L7D", "L-7D-AUTO-GND", "x", S("AUTO_GND_L7D")), ("V__AUTO_GND_L4W", "L-4WK-AUTO-GND", "x", S("AUTO_GND_L4W")),
           ("V__LYSP_GND", "LYSP-GND-BGT", "x", S("LYSP_GND"))]
    gap = [("G__CUR_MDL", "BGT-Vs-MDL-GAP", "p", ratio("CUR_GND", "MDL_GND")),
           ("G__AUTO_CUR", "BGT-Vs-AUTO-GAP (AUTO / BGT)", "p", ratio("AUTO_GND_L7D", "CUR_GND")),
           ("G__CUR_AUTO", "BGT-Vs-AUTO-GAP (BGT / AUTO)", "p", ratio("CUR_GND", "AUTO_GND_L7D")),
           ("G__CUR_LYSP", "BGT-Vs-LYSP-GAP", "p", ratio("CUR_GND", "LYSP_GND"))]
    strc, gp, dgp, dach = [], [], [], []
    for w in WINS:
        cogs = f"(NVL(SUM(XD_SALE_V_{w}), 0) - NVL(SUM(XD_GM_V_{w}), 0))"
        p = f"IFF(SUM(XD_AREA_{w}) > 0, NVL(SUM(XD_HGM_{w}), 0) / SUM(XD_AREA_{w}), NULL)"
        dp = f"MAX(DIV_HGM_{w}) / NULLIF(MAX(DIV_AREA_{w}), 0)"
        lw = "L-WK" if w == "L30D" else wl[w]
        strc.append((f"X__STR_{w}", f"{lw}-STR", "x", f"IFF({cogs} <> 0, NVL(SUM(XD_STK_V_{w}), 0) / NULLIF({cogs}, 0), NULL)"))
        gp.append((f"X__PSF_{w}", f"{wl[w]}-GP", "x", p))
        dgp.append((f"X__DIV_PSF_{w}", f"DIV-{wl[w]}-GP", "x", f"IFF({one_div}, {dp}, NULL)"))
        dach.append((f"X__DIV_ACH_{w}", f"DIV-{wl[w]}-GP-ACH", "p", f"IFF({one_div}, 100 * {p} / NULLIF({dp}, 0), NULL)"))
    qty = [("V__MDL_MBQ", f"{mon}-MDL-DISP-Q", "q", S("MDL_MBQ")), ("V__DISP_MBQ", "DISP-MBQ-PUR", "q", S("DISP_MBQ")),
           ("V__STK_0001", "0001-STK-Q", "q", S("STK_0001")), ("V__STK_0001_V", "0001-STK-V", "v", S("STK_0001_V")),
           ("V__STORE_STK_Q", "ST-STK-Q (ALL SLOC)", "q", S("STORE_STK_Q")), ("V__STORE_STK_V", "ST-STK-V (ALL SLOC)", "v", S("STORE_STK_V")),
           ("G__FILL", "FILL RATE % (0001 / DISP MBQ)", "p", ratio("STK_0001", "DISP_MBQ"))]
    dc_v = "NVL(SUM(DH24_V), 0) + NVL(SUM(DW01_V), 0) + NVL(SUM(DK04_V), 0)"
    dc = [("V__MSA_V02_Q", "MSA-V02-Q", "q", S("MSA_V02_Q")), ("V__DH24_Q", "DH24-STK-Q", "q", S("DH24_Q")),
          ("V__DW01_Q", "DW01-STK-Q", "q", S("DW01_Q")), ("V__DK04_Q", "DK04-STK-Q", "q", S("DK04_Q")),
          ("V__DH24_V", "DH24-STK-V", "v", S("DH24_V")), ("V__DW01_V", "DW01-STK-V", "v", S("DW01_V")), ("V__DK04_V", "DK04-STK-V", "v", S("DK04_V")),
          ("V__CO_STK_V", "CO-STK-V", "v", f"NVL(SUM(STORE_STK_V), 0) + {dc_v}"),
          ("V__MSA_V02_V", "MSA-V02-V", "v", S("MSA_V02_V")),
          ("V__DC_Q", "DC-STK-Q (DH24+DW01+DK04)", "q", "NVL(SUM(DH24_Q), 0) + NVL(SUM(DW01_Q), 0) + NVL(SUM(DK04_Q), 0)"),
          ("V__DC_V", "DC-STK-V (DH24+DW01+DK04)", "v", dc_v)]
    if kind == "mj":
        hv = [(f"X__HV_{k}", f"STORES H/V · {k}", "q", S(f"HV_{k}_N")) for k in ("HH", "H", "V", "VV", "NA")]
        hv.insert(0, ("X__HV_HOT", "Stores HH + H", "q", "SUM(NVL(HV_HH_N, 0) + NVL(HV_H_N, 0))"))
        # 24-Nov-2026 (user: "HH count 4 but status shows one HH"): the counts follow the Sales Gap's GP-H/V L-30D (DFS) status
        hv[0:0] = [("X__ART_HH", "ST-MJ-HH-COUNT", "q", S("HV_HH_N")), ("X__ART_H", "ST-MJ-H-COUNT", "q", S("HV_H_N")),   # 24-Nov-2026: stores
                   ("X__ART_V", "ST-MJ-V-COUNT", "q", S("HV_V_N")), ("X__ART_VV", "ST-MJ-VV-COUNT", "q", S("HV_VV_N"))]
        cnt = [("X__PAIRS", "ST-MJ pairs", "q", S("N_PAIRS")), ("X__ART_ROWS", "ST-ART rows", "q", S("N_ROWS")), ("X__ROWS", "Maj-cat rows", "q", "SUM(1)")]
    else:
        # 22-Dec-2026: the counts are T_ST_MJ_GEN_CLR rows by TR_NOW__HV_STATUS (see _hvst_sql) - same ids, so layouts keep them
        hv = [(f"X__ART_{b}", f"ST-GEN-{b}-COUNT", "q", S(f"TRH_{b}")) for b in HVST_BANDS]
        hv += [("X__ART_ROWS", "ST-ART rows", "q", S("N_ROWS"))]
        hv += [(f"X__BAND_{k}", f"GEN ROWS H/V · {k}", "q", f"SUM(IFF(HV_STATUS = '{k}', 1, 0))") for k in ("HH", "H", "V", "VV", "NA")]
        cnt = [("X__STORES", "Stores (with the generic)", "q", "MAX(N_STORES)"), ("X__ROWS", "Generic rows", "q", "SUM(1)")]
    bgt = [("V__PD_TGT", "TD-TGT", "v", "SUM(BGT_V / NULLIF(DIM_N, 0))"),
           ("V__AUTO_SALE_PD", "PD-AUTO-SALE", "v", "SUM(AUTO_SALE_V / NULLIF(DIM_N, 0))"),
           ("V__BGT_V", f"{mon} MTH TRG", "v", S("BGT_V")), ("V__BGT_TD_V", "BGT TILL DATE", "v", S("BGT_TD_V")),
           ("V__AUTO_SALE_V", f"DFS-AUTO-SALE {mon}", "v", S("AUTO_SALE_V"))]
    sale = [("V__SALE_TD", "TD-SALE-V", "v", S("SALE_TD")), ("V__PD_REV", "MTD-PD-SALE-V", "v", "SUM(SALE_MTD / NULLIF(DAY_N, 0))"),
            ("V__SALE_MTD", "MTD-SALE-V", "v", S("SALE_MTD")), ("G__MTD_ACH", "SALE-ACH", "p", ratio("SALE_MTD", "BGT_TD_V")),
            ("V__AVG_L7D", "L-7D-AVG-SALE", "v", "SUM(SALE_L7D) / 7"), ("V__AVG_L4W", "L-4WK-AVG-SALE", "v", "SUM(SALE_L4W) / 30"),
            ("V__SALE_L7D", "L-7D SALE", "v", S("SALE_L7D")), ("V__SALE_L4W", "L-4WK SALE", "v", S("SALE_L4W"))]
    fams = [("GND", gnd), ("GND GAP", gap), ("STR", strc), ("QTY", qty), ("DC STOCK", dc), ("GP", gp), ("DIV GP", dgp),
            ("DIV GP ACH", dach), ("H-V", hv), ("BGT-V", bgt), ("SALE-V", sale), ("Counts", cnt)]
    if kind == "gen":   # 03-Dec-2026: DFS's ALC family (Q_ALC__), filled from the ARS run - see alc_sql
        fams.append(("ALC", [(f"Q_ALC__{c}", c, "x" if c == "PD_SALE" else "q", S(f"ALC_{c}")) for c in ALC_SUM]
                     + [(f"Q_ALC__{c}", c, "x", f"SUM(ALC_{c}_S) / NULLIF(SUM(ALC_{c}_N), 0)") for c in ALC_AVG]))
    fams.append(("ART TYPE FINAL", [(f"X__AT_{t}", f"ART_TYPE_FINAL-{t}-COUNT", "q", S(f"ALC_N_{t}")) for t in ALC_AT]))   # both DC reports
    groups = [{"group": g, "cols": [{"id": i, "label": lab, "fmt": f, "sql": q} for i, lab, f, q in items]} for g, items in fams]
    return {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": list(cols)}


def _meta_for(kind, refresh=False):
    if not refresh and _MC[kind] is not None and time.time() - _MC["at"] < 60:
        return _MC[kind]
    # 24-Nov-2026 (user: "click on a report - blank screen"): the page waits for this answer, and it took 4-7 s (more with a
    # busy warehouse) because every refresh re-ran CREATE IF NOT EXISTS, the layout seed, the auto-build check and an
    # INFORMATION_SCHEMA read. Now: tables / seed once per process, the auto-build check in the background, columns via LIMIT 0.
    if not _ENSURED["done"]:
        try:
            conn = _connect()
            try:
                cur = conn.cursor()
                _ensure(cur)
                _seed_cfg(cur)
                _ENSURED["done"] = True
            finally:
                conn.close()
        except Exception:  # noqa: BLE001
            log.exception("DC reports: tables not ensured")
    _n, rows = _read(f"SELECT TO_VARCHAR(AS_OF), STATUS, TO_VARCHAR(STARTED_AT), TO_VARCHAR(FINISHED_AT), ROWS_MJ, ROWS_GEN, SECONDS, ERROR,"
                     f" BY_WHO, DATE_PART(epoch_second, FINISHED_AT), DC_SNAP, TO_VARCHAR(XD_AS_OF) FROM {T_META}"
                     " ORDER BY STARTED_AT DESC LIMIT 300", [])
    hist = [{"build_id": int(r[9] or 0), "as_of": r[0], "status": r[1], "started_at": r[2], "finished_at": r[3],
             "rows": r[4] if kind == "mj" else r[5], "seconds": r[6], "error": r[7], "requested_by": r[8], "dc_snapshot": r[10],
             "day_trend_as_of": r[11]} for r in rows]
    oks = [h for h in hist if h["status"] == "OK"]
    ready = dict(max(oks, key=lambda h: str(h["as_of"])), build_id=max(h["build_id"] for h in oks)) if oks else None
    if not any(h["status"] == "BUILDING" for h in hist):
        try:
            _auto_start()
        except Exception:  # noqa: BLE001
            log.exception("DC reports: auto build not started")
    cat = None
    if ready:
        tname = (T_MJ if kind == "mj" else T_GEN).split(".")[-1]
        names, _r = _read(f"SELECT * FROM {SCH}.{tname} LIMIT 0", [])
        cat = _catalogue([str(x).upper() for x in names] + ["AS_OF_DT", "ST_OP_DT"] + TIME_COLS + (["PIC_URL", "PIC_STATUS", "HV_STATUS_TR"] if kind == "gen" else []), _mon(ready), kind)
        if kind == "gen":
            _hvst_check()
        if kind == "gen" and ref_tr.hv_ok(ref_tr.DC_MJ_GEN_CLR_TR, _read):
            ref_tr.add_hv_column(cat, ref_tr.DC_MJ_GEN_CLR_TR)   # 22-Dec-2026: also a column (see add_hv_column)
    val = {"ready": ready, "latest": hist[0] if hist else None, "history": hist, "cat": cat}
    _MC.update({kind: val, "at": time.time()})
    return val


_ENSURED = {"done": False}
_AUTO = {"busy": False}


def _auto_start():
    """24-Nov-2026: the page-open build check, off the request (it takes Snowflake round trips); one at a time per process."""
    if _AUTO["busy"]:
        return
    _AUTO["busy"] = True

    def run():
        try:
            _start("auto (page open)")
        except Exception:  # noqa: BLE001
            log.exception("DC reports: auto build not started")
        finally:
            _AUTO["busy"] = False
    threading.Thread(target=run, name="auto-build-check", daemon=True).start()


def _rebuild(ctx):
    r = _start(f"{getattr(ctx, 'emp_code', '')} (Rebuild)", force=True)
    _MC.update(mj=None, gen=None)
    return {"queued": True, "message": "Rebuild started - a few minutes." if r.get("building") else str(r)}


# ══ the template's columns and the admin layout (heading tiers) ══
_TPL = [  # (heading block, [column ids]) in the template's order; "_d_HV_STATUS" is the H-V-STATUS text column
    ("GND", ["V__MDL_GND", "V__CUR_GND", "V__AUTO_GND_L7D", "V__AUTO_GND_L4W", "V__LYSP_GND"]),
    ("GND GAP", ["G__CUR_MDL", "G__AUTO_CUR", "G__CUR_AUTO", "G__CUR_LYSP"]),
    ("STR", ["X__STR_TD", "X__STR_MTD", "X__STR_L7D", "X__STR_L30D"]),
    ("QTY", ["V__MDL_MBQ", "V__DISP_MBQ", "V__STK_0001"]),
    ("DC STOCK", ["V__MSA_V02_Q", "V__DH24_Q", "V__DW01_Q", "V__DK04_Q", "V__DH24_V", "V__DW01_V", "V__DK04_V", "V__CO_STK_V"]),
    ("GP", ["X__PSF_TD", "X__PSF_MTD", "X__PSF_L7D", "X__PSF_L30D"]),
    ("DIV GP", ["X__DIV_PSF_TD", "X__DIV_PSF_MTD", "X__DIV_PSF_L7D", "X__DIV_PSF_L30D"]),
    ("DIV GP ACH", ["X__DIV_ACH_TD", "X__DIV_ACH_MTD", "X__DIV_ACH_L7D", "X__DIV_ACH_L30D"]),
    ("H-V", ["_d_HV_STATUS", "X__ART_HH", "X__ART_H", "X__ART_V", "X__ART_VV"]),
    ("BGT-V", ["V__PD_TGT", "V__AUTO_SALE_PD"]),
    ("SALE-V", ["V__SALE_TD", "V__PD_REV", "V__SALE_MTD", "G__MTD_ACH", "V__AVG_L7D", "V__AVG_L4W"])]
# labels exactly as the template's row-7 headers (the month MBQ column keeps the catalogue's <MON>-MDL-DISP-Q, so it follows the month)
_LAB = {"V__MDL_GND": "ST-MDL-GND", "V__CUR_GND": "CURRENT-GNG", "V__AUTO_GND_L7D": "L-7D-AUTO-GND", "V__AUTO_GND_L4W": "L-4WK-AUTO-GND",
        "V__LYSP_GND": "LYSP-GND-BGT", "G__CUR_MDL": "BGT-Vs-MDL-GAP", "G__AUTO_CUR": "BGT-Vs-AUTO-GAP", "G__CUR_AUTO": "BGT-Vs-AUTO-GAP",
        "G__CUR_LYSP": "BGT-Vs-LYSP-GAP", "X__STR_TD": "TD-STR", "X__STR_MTD": "MTD-STR", "X__STR_L7D": "L-7D-STR", "X__STR_L30D": "L-WK-STR",
        "V__DISP_MBQ": "DISP-MBQ-PUR", "V__STK_0001": "0001-STK-Q", "V__MSA_V02_Q": "MSA-V02-Q", "V__DH24_Q": "DH24-STK-Q",
        "V__DW01_Q": "DW01-STK-Q", "V__DK04_Q": "DK04-STK-Q", "V__DH24_V": "DH24-STK-V", "V__DW01_V": "DW01-STK-V", "V__DK04_V": "DK04-STK-V",
        "V__CO_STK_V": "CO-STK-V", "X__PSF_TD": "TD-GP", "X__PSF_MTD": "MTD-GP", "X__PSF_L7D": "L-7D-GP", "X__PSF_L30D": "L-4WK-GP",
        "X__DIV_PSF_TD": "DIV-TD-GP", "X__DIV_PSF_MTD": "DIV-MTD-GP", "X__DIV_PSF_L7D": "DIV-L-7D-GP", "X__DIV_PSF_L30D": "DIV-L-4WK-GP",
        "X__DIV_ACH_TD": "DIV-TD-GP-ACH", "X__DIV_ACH_MTD": "DIV-MTD-GP-ACH", "X__DIV_ACH_L7D": "DIV-L-7D-GP-ACH",
        "X__DIV_ACH_L30D": "DIV-L-4WK-GP-ACH", "_d_HV_STATUS": "H-V-STATUS", "X__ART_HH": "ST-ART-HH-COUNT", "X__ART_H": "ST-ART-H-COUNT", "X__ART_V": "ST-ART-V-COUNT", "X__ART_VV": "ST-ART-VV-COUNT",
        "V__PD_TGT": "TD-TGT", "V__AUTO_SALE_PD": "PD-AUTO-SALE", "V__SALE_TD": "TD-SALE-V", "V__PD_REV": "MTD-PD-SALE-V",
        "V__SALE_MTD": "MTD-SALE-V", "G__MTD_ACH": "SALE-ACH", "V__AVG_L7D": "L-7D-AVG-SALE", "V__AVG_L4W": "L-4WK-AVG-SALE",
        "_d_SEG": "SEG", "_d_DIV": "DIV", "_d_SUB_DIV": "SUB-DIV", "_d_MAJ_CAT": "MAJ", "_d_GEN_ART": "GEN-ART", "_d_GEN_ART_DESC": "GEN-ART-DESC",
        "_d_NEW_COLOR_CODE": "NEW-COLOR-CODE", "_d_MRP": "MRP", "_d_REG_SEG": "RNG-SEG", "_d_MERGE_VENDOR_NAME": "MERGE-VEND-NAME", "_d_PIC_URL": "PIC-URL"}
LEAD_MJ = ["_d_SEG", "_d_DIV", "_d_SUB_DIV", "_d_MAJ_CAT"]
LEAD_GEN = LEAD_MJ + ["_d_GEN_ART", "_d_GEN_ART_DESC", "_d_NEW_COLOR_CODE", "_d_MRP", "_d_REG_SEG", "_d_MERGE_VENDOR_NAME"]


def _tpl(kind):
    blocks = [(b, [("X__ART_ROWS" if (kind == "gen" and c == "X__HV_HOT") else c) for c in cs]) for b, cs in _TPL]
    cols = [c for _b, cs in blocks for c in cs if not c.startswith("_d_")]
    lead = LEAD_MJ if kind == "mj" else LEAD_GEN
    order = lead + [c for _b, cs in blocks for c in cs]
    labels = {k: (v.replace("ST-ART-", "ST-MJ-" if kind == "mj" else "ST-GEN-") if k.startswith("X__ART_") else v) for k, v in _LAB.items() if k in order}
    cfg = {"cols": cols, "labels": labels, "formats": {}, "calcs": [],
           "layout": {"order": order, "frozen": {lead[-1]: 1}, "widths": {}, "outline": {},
                      "groups": [{"name": b, "cols": cs} for b, cs in blocks]}}
    return cols, cfg


COLS_MJ, CFG_SEED_MJ = _tpl("mj")
COLS_GEN, CFG_SEED_GEN = _tpl("gen")


def _seed_cfg(cur):
    """First run only: the admin layout = the template (columns in its order, its headers as names, its blocks as headings).
    An admin's later save replaces it; this never overwrites a saved layout."""
    for tbl, cfg in ((CFG_MJ, CFG_SEED_MJ), (CFG_GEN, CFG_SEED_GEN)):
        cur.execute(f"CREATE TABLE IF NOT EXISTS {tbl} (ID NUMBER, CONFIG VARIANT, UPDATED_BY VARCHAR, UPDATED_AT TIMESTAMP_NTZ)")
        cur.execute(f"INSERT INTO {tbl} (ID, CONFIG, UPDATED_BY, UPDATED_AT) SELECT 1, PARSE_JSON(%s), 'template (seed)', {NOW_IST}"
                    f" WHERE NOT EXISTS (SELECT 1 FROM {tbl} WHERE ID = 1)", (json.dumps(cfg),))


# ══ the explorers ══
_HV_LV = ("HV", ("H-V status", "HV_STATUS", None))
LEVELS_MJ = _co.OrderedDict([(k, (lab, col, lc)) for k, lab, col, lc in TIME_LEVELS] + [
    ("SEG", ("Segment", "SEG", None)), ("DIV", ("Division", "DIV", None)), ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MAJ_CAT", None)), ("SSN", ("Season", "SSN", None))])
LEVELS_GEN = _co.OrderedDict(list(LEVELS_MJ.items()) + [
    ("GEN_ART", ("Generic article", "GEN_ART", "GEN_ART_DESC")), ("COLOR", ("New colour code", "NEW_COLOR_CODE", None)),
    ("MRP", ("MRP", "MRP", None)), ("REG_SEG", ("Range segment", "REG_SEG", None)), ("VENDOR", ("Vendor (merge)", "MERGE_VENDOR_NAME", None)),
    _HV_LV, ("HV_TR", ("H/V status (TR, vs maj-cat)", "HV_STATUS_TR", None)), ("ART_TYPE", ("ART_TYPE_FINAL", "ALC_ART_TYPE", None))])   # 03-Dec-2026: ARS article types of the generic x colour
# no store dimension: TIME_SQL's store-master columns (ZONE_RETAIL, OLD_NEW, CLUSTER, D_PUJA, ST_STATS) come out blank
_NOSTORE = (" CROSS JOIN (SELECT NULL::VARCHAR AS ZONE_RETAIL, NULL::VARCHAR AS OLD_NEW) sm"
            " CROSS JOIN (SELECT NULL::VARCHAR AS CLUSTER, NULL::VARCHAR AS D_PUJA) ds")


# 24-Nov-2026 (user): DC Generic PIC-URL = https://articlemaster.v2retail.net/<generic>-<colour code>.jpg (the article master photo)
# 24-Nov-2026: the photo site is keyed by the (old) COLOR_CODE, e.g. 1134116526-D_BEG (NEW_COLOR_CODE DP_BEG is 404);
# NEW_COLOR_CODE only for rows built before OLD_CLR existed. No fallback (user).
_PCLR = "COALESCE(NULLIF(TRIM(g.OLD_CLR), ''), NULLIF(TRIM(g.NEW_COLOR_CODE), ''))"
PIC_SQL = (f"IFF(TRY_TO_NUMBER(g.GEN_ART) IS NOT NULL AND {_PCLR} IS NOT NULL, 'https://articlemaster.v2retail.net/'"
           f" || TO_VARCHAR(TRY_TO_NUMBER(g.GEN_ART)) || '-' || REPLACE({_PCLR}, ' ', CHR(37) || '20') || '.jpg', NULL) AS PIC_URL")


# ══ H/V STATUS (TR) (22-Dec-2026, Nikhil: "I hope H/V status column is there, store and DC"): TR_NOW__HV_STATUS of DFS's
# VW_MIS_DC_MJ_GEN_CLR, the same rule - the generic x colour's GP-PSF as % of its maj-cat's (REPORTING.T_DC_MJ_GEN_CLR_TR /
# T_DC_MJ_TR); a band only when TD, L7D and L30D are all in it, else NA. Read live from the newest snapshot (nothing built), so
# older as-at days show today's status. NOT the same as HV_STATUS (L-7D GP-PSF vs the DIVISION, bands HV_*_MIN).
def hv_tr_sql():
    return ref_tr.hv_status(ref_tr.DC_MJ_GEN_CLR_TR, _read, "g", {"GEN_ART_NUMBER": "GEN_ART"}, ["DIV", "SUB_DIV", "MAJ_CAT", "SEG"])


# ══ ST-GEN H / HH / V / VV COUNTS FROM T_ST_MJ_GEN_CLR (22-Dec-2026, Nikhil: "in report store HH VV count are there - now count
# from this [T_ST_MJ_GEN_CLR] and on click open this filtered report [ST_GEN_CLR_TBL]"): a DC Generic row's ST-GEN-<band>-COUNT =
# the rows of DFS's store table REPORTING.T_ST_MJ_GEN_CLR (store x generic x colour) of the row's SEG / DIV / SUB_DIV / MAJ_CAT /
# generic / colour / MRP / range segment / vendor whose TR_NOW__HV_STATUS is that band - so the click, which opens that table
# filtered on the same keys + the band, lists exactly the count (checked 22-Dec: all 1,628 band rows match a DC row on all 9
# keys, one each). The table holds today's snapshot only, so the counts sit on the newest DC day; older days are blank.
# Counted once per new snapshot (LAST_ALTERED) into the small PULSE.DC_GEN_HV_ST (~1k rows), so the report reads no more than before.
SRC_ST_GC = "V2RETAIL.REPORTING.T_ST_MJ_GEN_CLR"
T_HVST = f"{SCH}.DC_GEN_HV_ST"
HVST_BANDS = ("HH", "H", "V", "VV")
_HVST = {"ok": False, "at": 0.0, "busy": False, "src": None}
_HVST_CHECK_S = 300


def _hvst_refresh():
    """Count again when T_ST_MJ_GEN_CLR changed since the last count (one INFORMATION_SCHEMA read otherwise)."""
    try:
        _n, r = _read("SELECT TO_VARCHAR(LAST_ALTERED) FROM V2RETAIL.INFORMATION_SCHEMA.TABLES"
                      " WHERE TABLE_SCHEMA = 'REPORTING' AND TABLE_NAME = 'T_ST_MJ_GEN_CLR'", [])
        src = r[0][0] if r else None
        if not src:
            log.warning("DC Generic: %s not readable - ST-GEN H/V counts left blank", SRC_ST_GC)
            return
        try:
            _n, r = _read(f"SELECT MAX(SRC_ALTERED) FROM {T_HVST}", [])
            have = r[0][0] if r else None
        except Exception:  # noqa: BLE001 - not made yet
            have = None
        if have != src:
            cnt = ", ".join(f"SUM(IFF(TR_NOW__HV_STATUS = '{b}', 1, 0))::FLOAT AS N_{b}" for b in HVST_BANDS)
            conn = _connect()
            try:
                conn.cursor().execute(
                    f"CREATE OR REPLACE TABLE {T_HVST} AS SELECT SEG, DIV, SUB_DIV, TRIM(MAJ_CAT) AS MAJ_CAT,"
                    f" TO_VARCHAR(GEN_ART_NUMBER) AS GEN_ART, NEW_COLOR_CODE, MRP, REG_SEG, MERGE_VENDOR_NAME, {cnt},"
                    f" %s AS SRC_ALTERED FROM {SRC_ST_GC}"
                    f" WHERE TR_NOW__HV_STATUS IN ({', '.join(repr(b) for b in HVST_BANDS)}) GROUP BY ALL", (src,))
            finally:
                conn.close()
            log.info("DC Generic: ST-GEN H/V counts taken from %s (%s)", SRC_ST_GC, src)
        _HVST.update(ok=True, src=src)
    except Exception:  # noqa: BLE001 - the report works on; the counts stay as they were
        log.exception("DC Generic: ST-GEN H/V counts not refreshed")
    finally:
        _HVST["busy"] = False


def _hvst_check():
    """From the DC Generic meta: the first time in a process (the table may be there from another process) a quick look, then
    the refresh in the background at most every _HVST_CHECK_S."""
    if not _HVST["ok"] and not _HVST["at"]:
        try:
            _read(f"SELECT 1 FROM {T_HVST} LIMIT 0", [])
            _HVST["ok"] = True
        except Exception:  # noqa: BLE001 - first count still to come
            pass
    if _HVST["busy"] or time.time() - _HVST["at"] < _HVST_CHECK_S:
        return
    _HVST.update(busy=True, at=time.time())
    threading.Thread(target=_hvst_refresh, name="dc-gen-hv-st", daemon=True).start()


def _hvst_sql(ready):
    """(select terms, join) for TRH_<band> on the rows of the newest DC day."""
    try:
        day = date.fromisoformat(str((ready or {}).get("as_of") or "")[:10]).isoformat()
    except ValueError:
        day = None
    if not _HVST["ok"] or not day:
        return ", " + ", ".join(f"NULL::FLOAT AS TRH_{b}" for b in HVST_BANDS), ""
    on = " AND ".join(f"EQUAL_NULL(hs.{k}, g.{k})" for k in H_GEN)
    return (", " + ", ".join(f"hs.N_{b} AS TRH_{b}" for b in HVST_BANDS),
            f" LEFT JOIN {T_HVST} hs ON g.AS_OF = '{day}'::DATE AND {on}")


def _source_gen(ready):
    term, joins = hv_tr_sql()
    hs_sel, hs_join = _hvst_sql(ready)
    # 23-Dec-2026: PIC_STATUS (GREEN / YELLOW / RED) - what the photo popup shows, by the row's own old code (as PIC_URL)
    ps_sel, ps_join = art_photo.status_sql("TO_VARCHAR(TRY_TO_NUMBER(g.GEN_ART))", f"COALESCE(NULLIF(TRIM(g.NEW_COLOR_CODE), ''), {_PCLR})", _PCLR)
    return _source(T_GEN, f", {PIC_SQL}, {ps_sel}, {term}{hs_sel}", joins + hs_join + ps_join)(ready)


def _source(table, extra="", joins=""):
    return (lambda ready: f"(SELECT t.*, {TIME_SQL} FROM (SELECT g.*, g.AS_OF AS AS_OF_DT, NULL::DATE AS ST_OP_DT{extra} FROM {table} g{joins}) t"
                          f" LEFT JOIN {V_CAL} c ON c.CAL_DATE = t.AS_OF_DT{_NOSTORE})")


DIMS_MJ = [("SEG", "SEG"), ("DIV", "DIV"), ("SUB_DIV", "SUB-DIV"), ("MAJ_CAT", "MAJ"), ("HV_STATUS", "H-V-STATUS"), ("SSN", "SSN")]
DIMS_GEN = DIMS_MJ[:4] + [("GEN_ART", "GEN-ART"), ("GEN_ART_DESC", "GEN-ART-DESC"), ("NEW_COLOR_CODE", "NEW-COLOR-CODE"), ("MRP", "MRP"),
                          ("REG_SEG", "RNG-SEG"), ("MERGE_VENDOR_NAME", "MERGE-VEND-NAME"), ("HV_STATUS", "H-V-STATUS"), ("SSN", "SSN"),
                          ("PIC_URL", "PIC-URL"), ("PIC_STATUS", "PIC STATUS"), ("HV_STATUS_TR", "TR-H/V-STATUS"), ("ALC_ART_TYPE", "ART_TYPE_FINAL")]
SRC_LABEL = "Display / Sales Gap + ST-ARTICLE (+ Day Trend) + DC stock snapshot (AKS_SILVER.SLV_DC_STOCK_LOC_SNAP)"

DC_MJ = Explorer(
    key="dcmj", prefix="/api/v1/mis/dc-mj", name="DC Maj-cat", read=_read, connect=_connect, meta=lambda refresh=False: _meta_for("mj", refresh),
    source=_source(T_MJ), source_label=SRC_LABEL, levels=LEVELS_MJ,
    presets={"store": ["DIV", "MAJ_CAT"], "product": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"]}, cfg_table=CFG_MJ, default_cols=COLS_MJ,
    tile_sql={"T_CUR": "SUM(CUR_GND)", "T_DISP": "SUM(DISP_MBQ)", "T_DC_Q": "SUM(NVL(DH24_Q, 0) + NVL(DW01_Q, 0) + NVL(DK04_Q, 0))",
              "T_MTD": "SUM(SALE_MTD)"},
    grain=["DAY_LBL", "SEG", "DIV", "SUB_DIV", "MAJ_CAT"], first_dims=DIMS_MJ + [("DAY_LBL", "DATE")],
    search=["SEG", "DIV", "SUB_DIV", "MAJ_CAT", "DAY", "MON"], rank_sql="SUM(NVL(SALE_MTD, 0))", sort_re=r"^V__CUR_GND$|^V__SALE_MTD$",
    file_stem="DC_MAJ_CAT", rebuild=_rebuild, unique_grain=True, rollup=True, detail_levels=[])
DC_GEN = Explorer(
    key="dcgen", prefix="/api/v1/mis/dc-gen", name="DC Generic", read=_read, connect=_connect, meta=lambda refresh=False: _meta_for("gen", refresh),
    source=_source_gen, source_label=SRC_LABEL, levels=LEVELS_GEN,
    presets={"store": ["MAJ_CAT", "GEN_ART"], "product": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT", "GEN_ART"]}, cfg_table=CFG_GEN,
    default_cols=COLS_GEN,
    tile_sql={"T_CUR": "SUM(CUR_GND)", "T_DISP": "SUM(DISP_MBQ)", "T_DC_Q": "SUM(NVL(DH24_Q, 0) + NVL(DW01_Q, 0) + NVL(DK04_Q, 0))",
              "T_MTD": "SUM(SALE_MTD)"},
    grain=["DAY_LBL", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "GEN_ART", "NEW_COLOR_CODE", "MRP", "REG_SEG", "MERGE_VENDOR_NAME"],
    first_dims=DIMS_GEN + [("DAY_LBL", "DATE")],
    search=["MAJ_CAT", "GEN_ART", "VENDOR", "SUB_DIV", "DIV", "COLOR", "MRP", "DAY", "MON"], rank_sql="SUM(NVL(SALE_MTD, 0))",
    sort_re=r"^V__SALE_MTD$|^V__CUR_GND$", file_stem="DC_GENERIC", rebuild=_rebuild, unique_grain=True, rollup=True, detail_levels=[])


# ══ COUNT -> STORES (24-Nov-2026, user: "hyperlink on the count to show those stores, on both reports") ═══════════════════
# The HH / H / V / VV counts open the list behind them. Worked out the SAME way as the build (same ST-ARTICLE day, same Day
# Trend L-7D GM / area, same company division L-7D GP-PSF taken from DC_MJ_ROWS), so the list length equals the count:
#   DC Maj-cat  one line per store x maj-cat (the store's own maj-cat L-7D GP-PSF vs the division)
#   DC Generic  one line per store x article (the article's own L-7D GP-PSF vs the division)
# The row's keys narrow it (a grouped row - Division, Generic without colour - lists everything inside it). Store detail
# exists for the newest ST-ARTICLE day only (ST_ART_EXP keeps one day) - the answer says which day it is.
from fastapi import Depends as _Dep, HTTPException as _HE   # noqa: E402
from pydantic import BaseModel as _BM   # noqa: E402

from ..iam.context import Ctx as _Ctx   # noqa: E402
from ..web import require as _req   # noqa: E402

_BANDS = {"HH": (HV_HH_MIN, None), "H": (HV_H_MIN, HV_HH_MIN), "V": (HV_V_MIN, HV_H_MIN), "VV": (None, HV_V_MIN)}
_KEYS_MJ = {"SEG": "e.SEG", "DIV": "e.DIV", "SUB_DIV": "e.SUB_DIV", "MAJ_CAT": "TRIM(e.MAJ_CAT)"}
_KEYS_GEN = dict(_KEYS_MJ, GEN_ART="TO_VARCHAR(e.GEN_ART_NUMBER)", NEW_COLOR_CODE="e.NEW_COLOR_CODE",
                 MRP="e.MRP", REG_SEG="e.REG_SEG", MERGE_VENDOR_NAME="e.MERGE_VENDOR_NAME")


class _HvReq(_BM):
    band: str
    keys: dict = {}


def _at_list(req: _HvReq, band: str):
    """The store x generic-colour pairs behind an ART TYPE count (DC Generic): the ARS session of the newest DC day, its
    rows of that article type, only generic x colours DC Generic carries (the count's own rows), narrowed by the clicked
    row's hierarchy / generic / colour. One line per store x generic x colour, so the list length = the count."""
    _n, r = _read(f"SELECT TO_VARCHAR(MAX(AS_OF)) FROM {T_GEN} WHERE ALC_SESSION IS NOT NULL", [])
    day = r[0][0] if r and r[0][0] else None
    if not day:
        raise _HE(409, "DC Generic has no ARS figures yet.")
    # the DC Generic row that carries the generic x colour's counts (g, one per generic x colour) gives the hierarchy, so a
    # DC Maj-cat / DC Generic subtotal lists exactly the lines its count adds up
    amap = {"SEG": "g.SEG", "DIV": "g.DIV", "SUB_DIV": "g.SUB_DIV", "MAJ_CAT": "TRIM(g.MAJ_CAT)",
            "GEN_ART": "g.GEN_ART", "NEW_COLOR_CODE": "g.NEW_COLOR_CODE"}
    conds, params = [], []
    for k, v in (req.keys or {}).items():
        if k in amap and v is not None and v != "":
            conds.append(f"{amap[k]} = %s")
            params.append(str(v).strip())
    nxt = (date.fromisoformat(day) + timedelta(days=1)).strftime("%Y%m%d")
    sql = f"""WITH ss AS (SELECT MAX(SESSION_ID) AS SID FROM {ARS_GC} WHERE SESSION_ID < '{nxt}'),
g AS (SELECT SEG, DIV, SUB_DIV, MAJ_CAT, GEN_ART, NEW_COLOR_CODE FROM {T_GEN} WHERE AS_OF = %s::DATE AND ALC_SESSION IS NOT NULL),
sm AS (SELECT TRIM(ST_CD) AS K, ANY_VALUE(ST_NM) AS ST_NM, ANY_VALUE(ZONE) AS ZONE, ANY_VALUE(REG) AS REG FROM {T_ART} GROUP BY 1)
SELECT TRIM(a.ST_CD) AS ST_CD, MAX(sm.ST_NM) AS ST_NM, MAX(sm.ZONE) AS ZONE, MAX(sm.REG) AS REG, MAX(TRIM(g.MAJ_CAT)) AS MAJ_CAT,
  TO_VARCHAR(TRY_TO_NUMBER(TRIM(a.GEN_ART))) AS GEN, MAX(TRIM(a.GEN_ART_DESC)) AS GDESC, TRIM(a.CLR) AS CLR,
  SUM(TRY_TO_DOUBLE(a.OPT_MBQ)) AS MBQ, SUM(TRY_TO_DOUBLE(a.BEFORE_ST_TTL)) AS BST, SUM(TRY_TO_DOUBLE(a.ALLOC_Q_MACHINE)) AS Q,
  SUM(TRY_TO_DOUBLE(a.AFTER_STK_TTL_Q)) AS AST, SUM(TRY_TO_DOUBLE(a.HOLD_QTY)) AS HQ, AVG(TRY_TO_DOUBLE(a.AFTER_FILL_RATE_PCT)) AS FR,
  MAX(sss.SID) AS SID
FROM {ARS_GC} a JOIN ss sss ON a.SESSION_ID = sss.SID
JOIN g ON g.GEN_ART = TO_VARCHAR(TRY_TO_NUMBER(TRIM(a.GEN_ART))) AND g.NEW_COLOR_CODE = TRIM(a.CLR)
LEFT JOIN sm ON sm.K = TRIM(a.ST_CD)
WHERE UPPER(TRIM(a.{ALC_AT_COL})) = %s{''.join(' AND ' + c for c in conds)}
GROUP BY TRIM(a.ST_CD), TO_VARCHAR(TRY_TO_NUMBER(TRIM(a.GEN_ART))), TRIM(a.CLR)
ORDER BY Q DESC NULLS LAST, MBQ DESC NULLS LAST, ST_CD LIMIT 20000"""
    cols = [("ST_CD", "ST CD"), ("ST_NM", "ST NM"), ("ZONE", "ZONE"), ("REG", "REGION"), ("MAJ_CAT", "MAJ"), ("GEN", "GEN-ART"),
            ("GDESC", "GEN-ART-DESC"), ("CLR", "COLOUR"), ("MBQ", "OPT_MBQ"), ("BST", "BEFORE_ST_TTL"), ("Q", "ALLOC_Q_MACHINE"),
            ("AST", "AFTER_STK_TTL_Q"), ("HQ", "HOLD_QTY"), ("FR", "AFTER_FILL_RATE_PCT")]
    t0 = time.time()
    _n, rows = _read(sql, [day, band] + params)
    sid = rows[0][-1] if rows else None
    out = [{c: (float(v) if isinstance(v, (int, float)) or type(v).__name__ == "Decimal" else v) for c, v in zip([c for c, _l in cols], rw)}
           for rw in rows]
    return {"as_of": day, "band": band, "level": "store x generic-colour", "columns": [{"k": c, "l": lbl} for c, lbl in cols],
            "rows": out, "n": len(out), "capped": len(out) >= 20000, "ms": int((time.time() - t0) * 1000), "src": "ars",
            "rule": f"ARS {ALC_AT_COL} = {band} (ARS session {sid or '-'})"}


def _hv_list(kind: str, req: _HvReq):
    band = str(req.band or "").upper()
    if band in ALC_AT:   # 03-Dec-2026: an ART TYPE count (DC Generic / DC Maj-cat)
        return _at_list(req, band)
    if band not in _BANDS:
        raise _HE(422, "Band must be HH, H, V or VV.")
    lo, hi = _BANDS[band]
    kmap = _KEYS_MJ if kind == "mj" else _KEYS_GEN
    conds, params = [], []
    for k, v in (req.keys or {}).items():
        if k not in kmap or v is None or v == "":
            continue
        if k == "MRP":
            conds.append("TRY_TO_DOUBLE(TO_VARCHAR(e.MRP)) = TRY_TO_DOUBLE(%s)")
        else:
            conds.append(f"TO_VARCHAR({kmap[k]}) = %s")
        params.append(str(v).strip() if k in ("MAJ_CAT",) else str(v))
    _n, r = _read(f"SELECT TO_VARCHAR(MAX(AS_OF_DT)) FROM {T_ART}", [])
    day = r[0][0] if r and r[0][0] else None
    if not day:
        raise _HE(409, "ST-ARTICLE has no day built yet.")
    _n, r = _read(f"SELECT COUNT(*) FROM {T_MJ} WHERE AS_OF = %s", [day])
    if not r or not r[0][0]:
        raise _HE(409, f"The DC reports are not built for {day} yet - the store list follows the newest DC build.")
    where = " AND ".join(["e.AS_OF_DT = %s::DATE"] + conds)
    dv = f"(SELECT DIV AS PDIV, MAX(DIV_HGM_L7D) / NULLIF(MAX(DIV_AREA_L7D), 0) AS DPSF FROM {T_MJ} WHERE AS_OF = %s::DATE GROUP BY 1)"
    xj = f"LEFT JOIN {T_XDT} x ON x.XD_ST = TRIM(e.ST_CD) AND x.XD_ART = TO_VARCHAR(e.ARTICLE_NUMBER) AND x.XD_AS_OF = e.AS_OF_DT"
    if kind == "mj":
        _n, r = _read(f"SELECT TO_VARCHAR(MAX(AS_OF)) FROM {T_MJ}", [])
        gday = r[0][0] if r and r[0][0] else day
        gwhere = " AND ".join(["e.AS_OF = %s::DATE", "e.HV_L7D_L30D = %s"] + conds)
        sql = f"""SELECT TRIM(e.ST_CD) AS ST_CD, MAX(e.ST_NM) AS ST_NM, MAX(e.ZONE) AS ZONE, MAX(e.REG) AS REG, TRIM(e.MAJ_CAT) AS MAJ_CAT,
  MAX(e.PSF_L7D) AS PSF, MAX(e.FLR_PSF_L7D) AS FPSF, MAX(e.ACH_L7D) AS R, MAX(e.ACH_L30D) AS R30, SUM(e.SALE_L7D) AS S7, SUM(e.STK_0001) AS K
FROM {T_GAP} e WHERE {gwhere}
GROUP BY TRIM(e.ST_CD), TRIM(e.MAJ_CAT)
ORDER BY R {'DESC' if band in ('HH', 'H') else 'ASC'} NULLS LAST, ST_CD LIMIT 20000"""
        cols = [("ST_CD", "ST CD"), ("ST_NM", "ST NM"), ("ZONE", "ZONE"), ("REG", "REGION"), ("MAJ_CAT", "MAJ"),
                ("PSF", "L-7D GP-PSF"), ("FPSF", "ST-FLR L-7D GP-PSF"), ("R", "L-7D ACH%"), ("R30", "L-4WK ACH%"), ("S7", "L-7D SALE-V"), ("K", "0001-STK-Q")]
        t0 = time.time()
        _n, rows = _read(sql, [gday, band] + params)
        out = [{c: (float(v) if isinstance(v, (int, float)) or type(v).__name__ == "Decimal" else v) for c, v in zip([c for c, _l in cols], rw)}
               for rw in rows]
        return {"as_of": gday, "band": band, "level": "store x maj-cat", "columns": [{"k": c, "l": lbl} for c, lbl in cols], "rows": out,
                "n": len(out), "capped": len(out) >= 20000, "ms": int((time.time() - t0) * 1000), "src": "gap",
                "rule": f"GP-H/V L-30D status (Sales Gap / DFS) = {band}"}
    else:
        sql = f"""WITH f AS (
  SELECT TRIM(e.ST_CD) AS ST_CD, MAX(e.ST_NM) AS ST_NM, MAX(e.ZONE) AS ZONE, MAX(e.REG) AS REG, e.DIV, TRIM(e.MAJ_CAT) AS MJ, MAX(e.NEW_COLOR_DESC) AS CLR,
    SUM(x.XD_L7D__HGM_V) AS SH, SUM(x.XD_L7D__AREA) AS SA, SUM(e.S_LAST_7DAYS__SALE_V) AS S7, SUM(e.K_0001__STOCK_Q) AS K, COUNT(*) AS N
  FROM {T_ART} e {xj} WHERE {where}
  GROUP BY TRIM(e.ST_CD), e.SEG, e.DIV, e.SUB_DIV, TRIM(e.MAJ_CAT), TO_VARCHAR(e.GEN_ART_NUMBER), e.NEW_COLOR_CODE, e.MRP, e.REG_SEG, e.MERGE_VENDOR_NAME),
gs AS (SELECT TRIM(ST_CD) AS GST, TRIM(MAJ_CAT) AS GMJ, MAX(HV_L7D_L30D) AS HVS, MAX(ACH_L7D) AS GR, MAX(ACH_L30D) AS GR30
       FROM {T_GAP} WHERE AS_OF = %s::DATE GROUP BY 1, 2),
s AS (SELECT f.*, SH / NULLIF(SA, 0) AS PSF, d.DPSF, 100 * (SH / NULLIF(SA, 0)) / NULLIF(d.DPSF, 0) AS R, gs.GR, gs.GR30
      FROM f JOIN gs ON gs.GST = f.ST_CD AND gs.GMJ = f.MJ AND gs.HVS = %s LEFT JOIN {dv} d ON EQUAL_NULL(d.PDIV, f.DIV))
SELECT ST_CD, ST_NM, ZONE, REG, CLR, PSF, DPSF, R, GR, GR30, S7, K, N FROM s
ORDER BY GR30 {'DESC' if band in ('HH', 'H') else 'ASC'} NULLS LAST, ST_CD LIMIT 20000"""
        cols = [("ST_CD", "ST CD"), ("ST_NM", "ST NM"), ("ZONE", "ZONE"), ("REG", "REGION"), ("CLR", "COLOUR"),
                ("PSF", "GEN-CLR L-7D GP-PSF"), ("DPSF", "DIV L-7D GP-PSF"), ("R", "GEN-CLR ACH % vs DIV"), ("GR", "MAJ L-7D ACH%"),
                ("GR30", "MAJ L-4WK ACH%"), ("S7", "L-7D SALE-V"), ("K", "0001-STK-Q"), ("N", "SIZES")]
    t0 = time.time()
    _n, rows = _read(sql, [day] + params + [day, band, day])
    out = [{c: (float(v) if isinstance(v, (int, float)) or type(v).__name__ == "Decimal" else v) for c, v in zip([c for c, _l in cols], rw)}
           for rw in rows]
    return {"as_of": day, "band": band, "level": "store x maj-cat" if kind == "mj" else "store x generic-colour",
            "columns": [{"k": c, "l": lbl} for c, lbl in cols], "rows": out, "n": len(out), "capped": len(out) >= 20000,
            "ms": int((time.time() - t0) * 1000), "rule": f"Stores of this generic-colour whose maj-cat GP-H/V L-30D status (Sales Gap / DFS) = {band}"}


@DC_MJ.router.post("/hv-stores", dependencies=[_Full])
def dc_mj_hv_stores(req: _HvReq, ctx: _Ctx = _Dep(_req("mis.view"))):
    return _hv_list("mj", req)


@DC_GEN.router.post("/hv-stores", dependencies=[_Full])
def dc_gen_hv_stores(req: _HvReq, ctx: _Ctx = _Dep(_req("mis.view"))):
    return _hv_list("gen", req)


# 04-Dec-2026 (user: PIC URL in a popup, the row's colour first, then the generic's other photos as a slideshow): the colours
# of a generic article from the product master - the page tries <generic>-<old colour>.jpg then <generic>-<new colour>.jpg
@DC_GEN.router.get("/pic-colours")
def dc_gen_pic_colours(gen: str = "", ctx: _Ctx = _Dep(_req("mis.view"))):
    g = re.sub(r"\D", "", str(gen or ""))[:20]
    if not g:
        raise _HE(400, "A generic article number is needed.")
    _n, rows = _read("SELECT TRIM(OLD_COLOR_CODE), TRIM(NEW_COLOR_CODE), MAX(TRIM(COLOR)), COUNT(*) FROM V2RETAIL.GOLD.DIM_PRODUCT_V2"
                     " WHERE GEN_ART_NUMBER_TXT = %s AND COALESCE(NULLIF(TRIM(OLD_COLOR_CODE), ''), NULLIF(TRIM(NEW_COLOR_CODE), '')) IS NOT NULL"
                     " GROUP BY 1, 2 ORDER BY 4 DESC, 1, 2", [g])
    return {"gen": g, "base": "https://articlemaster.v2retail.net/",
            "colours": [{"old": r[0] or None, "new": r[1] or None, "name": r[2]} for r in rows]}


# 23-Dec-2026: the photo links' colours for rows the nightly photo status has not reached yet (pulse/modules/mis_article_photo.py)
class _PicReq(_BM):
    items: list[list[str]] = []


@DC_GEN.router.post("/pic-status")
def dc_gen_pic_status(req: _PicReq, ctx: _Ctx = _Dep(_req("mis.view"))):
    items = [(x[0].strip(), x[1].strip()[:60], (x[2].strip()[:60] if len(x) == 3 else "") or None) for x in req.items if len(x) in (2, 3)]
    if len(items) != len(req.items) or len(items) > art_photo.PIC_MAX or any(not re.fullmatch(r"[0-9]{1,20}", g) or not c for g, c, _o in items):
        raise _HE(400, f"Up to {art_photo.PIC_MAX} pairs of generic article number and colour code are needed.")
    return {"states": art_photo.pic_states(items) if items else []}
