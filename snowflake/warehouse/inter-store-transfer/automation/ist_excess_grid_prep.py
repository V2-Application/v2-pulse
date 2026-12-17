"""Inter Store Transfer - EXCESS (ALL STORES) AT GRID LEVEL (user 03-11-2026: "build the excess (all stores) at maj cat size
and other grid also"). Builds PULSE.IST_EXCESS_GRID, read by the portal /ist "Excess (all stores)" tab when a grid level
(Size, Range segment, Fit, Colour ...) is picked instead of Major category.

One row per store x major category x grid x grid value that has stock (SLoc 0001 + 0002) - EVERY store x category with
stock, not only those in the transfer list. Same rules as the category level excess (ist_excess.py), applied per value:
  stock     = SLoc 0001 + 0002 of the articles carrying that value (negatives clipped per article and SLoc)
  pipeline  = in transit (GOLD.CO_INTRANSIT_HU_ART) + RDC / hub pending + PTL of those articles (counted as own stock)
  contribution (CONT) = GOLD.ARS_CONT_MASTER_SNAP store row, else company ('CO') row of that grid; size = budget size
              contribution (BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_*), month column = first month with data from this month on
              (the same inputs as the grid plan, ist_grid_prep.py)
  keep sale = next 30 days plan sale of the category (MBQ 0 category: MAX(plan, actual last 30 days)), from IST_BGT_INPUT
  EXCESS_SALE   = MAX(MIN(stock + pipeline - (MBQ + keep sale) x CONT, stock), 0)
  EXCESS_NOSALE = MAX(MIN(stock + pipeline - MBQ x CONT, stock), 0)
  NOTE: 'NOT IN GRID'        the store x category has contributions for this grid but none for this value -> target 0,
                             whole stock of the value is excess
        'NO GRID CONT'       no contribution at all for this grid at the store x category (nor company) -> not judged, excess 0
        'NO VALUE'           the articles carry no value for this grid -> not judged, excess 0
        'MBQ 0, NO SALE 30D' MBQ 0 and no sale in 30 days -> whole stock (the portal shows it only when "dead" is ticked)
        'MBQ 0, SELLING'     MBQ 0 category with sale in 30 days (keeps MAX(plan, actual))
A value's excess is not offset by a short value, so the grid total of a category can be above its category excess.
Runs daily after PULSE.IST_BGT_INPUT (14:00 IST). Usage: python ist_excess_grid_prep.py"""
import datetime as dt
import json
import os
import time

import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
SRC = "V2RETAIL.PULSE.IST_BGT_INPUT"
OUT = "V2RETAIL.PULSE.IST_EXCESS_GRID"
ART = "V2RETAIL.PULSE.IST_EXCESS_ART"   # store x variant article (05-11-2026)
STK = "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK"
USE_SLOCS = ("0001", "0002")
PIPE_KPIS = ("DH24_PRD", "DW01_PRD", "F_HUBPRD", "G_HUBPRD", "PTL")
SIZE_ALIAS = {"XXL": "2XL", "XXXL": "3XL", "XXXXL": "4XL", "XXXXXL": "5XL"}
GRIDS = ["SZ", "RNG_SEG", "MERGE_RNG_SEG", "MERGE2_RNG_SEG", "FIT", "M_YARN_02", "WEAVE_2", "CLR", "FAB", "M_VND_CD"]


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"))


def sql_size(col):
    whens = " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in SIZE_ALIAS.items())
    return f"CASE UPPER(TRIM({col})) {whens} ELSE UPPER(TRIM({col})) END"


t0 = time.time()
conn = connect()
try:
    cur = conn.cursor()
    month = None
    for m in range(0, 6):
        d = (dt.date.today().replace(day=1) + dt.timedelta(days=32 * m)).replace(day=1).isoformat()
        try:
            if cur.execute(f'SELECT COUNT("{d}") FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_KIDS').fetchone()[0]:
                month = d
                break
        except snowflake.connector.errors.ProgrammingError:
            continue
    stock_dt = cur.execute(f"SELECT MAX(DT) FROM {STK} WHERE KPI = '0001' AND DT <= (SELECT MAX(AS_OF_DT) FROM {SRC})").fetchone()[0]
    print("stock date", stock_dt, "size contribution month", month)

    kpis = ", ".join(f"'{k}'" for k in USE_SLOCS + PIPE_KPIS)
    unpiv = " UNION ALL ".join(
        f"SELECT h.ST_CD, h.MAJ_CAT, '{g}' GRID, "
        + (sql_size("COALESCE(h.SIZE_1, at.VA_SIZE)") if g == "SZ" else f"at.{g}")
        + " VALUE, h.S0001, h.S0002, h.P_IT, h.P_RDC, h.P_HUB, h.P_PTL, h.STOCK_V FROM h JOIN at ON at.ART = h.ART" for g in GRIDS)
    ctes = f"""
    WITH b AS (SELECT ST_CD, MAJ_CAT, IFF(PLAN_SEASON IN ('W', 'PW'), 0, NVL(MBQ_BGT, 0)) MBQ,   -- 12-11-2026: W/PW sender MBQ 0
                      IFF(PLAN_SEASON IN ('W', 'PW'), 1, 0) WPW, NVL(PLAN_SALE_30D, 0) PLAN, NVL(SALE_Q_L30D, 0) S30,
                      NVL(SALE_LEVERAGE, 1) LEV   -- 12-11-2026: category leverage, also on the grid auto plan
               FROM {SRC} WHERE NVL(STOCK_Q_0001, 0) + NVL(STOCK_Q_0002, 0) > 0
                 AND UPPER(SEG) IN ('APP', 'GM', 'MKT')),   -- user 03-11-2026: only these segments
    sk AS (SELECT s.ST_CD, s.MAJ_CAT, s.ARTICLE_NUMBER ART, s.KPI, MAX(s.SIZE_1) SIZE_1, SUM(s.STOCK_Q) Q, SUM(s.STOCK_V) V
           FROM {STK} s JOIN b ON b.ST_CD = s.ST_CD AND b.MAJ_CAT = s.MAJ_CAT
           WHERE s.DT = '{stock_dt}' AND s.KPI IN ({kpis}) GROUP BY 1, 2, 3, 4),
    sa AS (SELECT ST_CD, MAJ_CAT, ART, MAX(SIZE_1) SIZE_1,
                  GREATEST(SUM(IFF(KPI = '0001', Q, 0)), 0) S0001, GREATEST(SUM(IFF(KPI = '0002', Q, 0)), 0) S0002,
                  SUM(IFF(KPI IN ('0001', '0002'), GREATEST(V, 0), 0)) STOCK_V,
                  SUM(IFF(KPI IN ('DH24_PRD', 'DW01_PRD'), GREATEST(Q, 0), 0)) P_RDC,
                  SUM(IFF(KPI IN ('F_HUBPRD', 'G_HUBPRD'), GREATEST(Q, 0), 0)) P_HUB,
                  SUM(IFF(KPI = 'PTL', GREATEST(Q, 0), 0)) P_PTL
           FROM sk GROUP BY 1, 2, 3),
    it AS (SELECT UPPER(TRIM(i.FINAL_DEST)) ST_CD, i.MAJ_CAT, TRY_TO_NUMBER(i.ARTICLE) ART, SUM(i.QTY) Q
           FROM V2RETAIL.GOLD.CO_INTRANSIT_HU_ART i JOIN b ON b.ST_CD = UPPER(TRIM(i.FINAL_DEST)) AND b.MAJ_CAT = i.MAJ_CAT
           WHERE i.FINAL_DEST_TYPE = 'STORE' GROUP BY 1, 2, 3),
    h AS (SELECT COALESCE(sa.ST_CD, it.ST_CD) ST_CD, COALESCE(sa.MAJ_CAT, it.MAJ_CAT) MAJ_CAT, COALESCE(sa.ART, it.ART) ART,
                 sa.SIZE_1, COALESCE(sa.S0001, 0) S0001, COALESCE(sa.S0002, 0) S0002, COALESCE(sa.STOCK_V, 0) STOCK_V,
                 COALESCE(it.Q, 0) P_IT, COALESCE(sa.P_RDC, 0) P_RDC, COALESCE(sa.P_HUB, 0) P_HUB, COALESCE(sa.P_PTL, 0) P_PTL
          FROM sa FULL JOIN it ON it.ST_CD = sa.ST_CD AND it.MAJ_CAT = sa.MAJ_CAT AND it.ART = sa.ART),
    arts AS (SELECT DISTINCT ART FROM h),
    va AS (SELECT VAR_ARTICLE ART, MAX(UPPER(TRIM(RNG_SEG))) RNG_SEG, MAX(GEN_ART_NUMBER) GA, MAX(SIZE_1) SIZE_1
           FROM V2RETAIL.GOLD.V_VAR_ARTICLE_MASTER WHERE VAR_ARTICLE IN (SELECT ART FROM arts) GROUP BY 1),
    mp AS (SELECT ARTICLE_NUMBER ART, MAX(UPPER(TRIM(CLR))) CLR, MAX(TO_VARCHAR(M_VND_CD::NUMBER)) M_VND_CD,
                  MAX(UPPER(TRIM(M_YARN_02))) M_YARN_02, MAX(UPPER(TRIM(WEAVE_2))) WEAVE_2, MAX(GEN_ART_NUMBER) GA
           FROM V2RETAIL.ARS_BRONZE.MASTER_PRODUCT WHERE ARTICLE_NUMBER IN (SELECT ART FROM arts) GROUP BY 1),
    dp AS (SELECT ARTICLE_NUMBER ART, MAX(UPPER(TRIM(FIT))) FIT FROM V2RETAIL.GOLD.DIM_PRODUCT_V2
           WHERE ARTICLE_NUMBER IN (SELECT ART FROM arts) GROUP BY 1),
    lf AS (SELECT GEN_ART_NUMBER GA, UPPER(TRIM(MAX_BY(FAB, PARKED_AT))) FAB FROM V2RETAIL.ARS_BRONZE.ARS_LISTING_HISTORY
           WHERE FAB IS NOT NULL GROUP BY 1),
    at AS (SELECT a.ART, va.RNG_SEG,
                  CASE va.RNG_SEG WHEN 'E' THEN 'EV' WHEN 'V' THEN 'EV' WHEN 'P' THEN 'PSP' WHEN 'SP' THEN 'PSP' END MERGE_RNG_SEG,
                  CASE va.RNG_SEG WHEN 'V' THEN 'VP' WHEN 'P' THEN 'VP' ELSE va.RNG_SEG END MERGE2_RNG_SEG,
                  dp.FIT, mp.M_YARN_02, mp.WEAVE_2, mp.CLR, lf.FAB, mp.M_VND_CD, va.SIZE_1 VA_SIZE
           FROM arts a LEFT JOIN va ON va.ART = a.ART LEFT JOIN mp ON mp.ART = a.ART LEFT JOIN dp ON dp.ART = a.ART
           LEFT JOIN lf ON lf.GA = COALESCE(va.GA, mp.GA)),
    """
    sql = ctes + f"""
    hv AS (SELECT ST_CD, MAJ_CAT, GRID, COALESCE(NULLIF(VALUE, ''), '(NO VALUE)') VALUE,
                  SUM(S0001) S0001, SUM(S0002) S0002, SUM(P_IT) P_IT, SUM(P_RDC) P_RDC, SUM(P_HUB) P_HUB, SUM(P_PTL) P_PTL,
                  SUM(P_IT + P_RDC + P_HUB + P_PTL) PIPE_Q, SUM(STOCK_V) STOCK_V
           FROM ({unpiv}) GROUP BY 1, 2, 3, 4),
    cs AS (SELECT c.ST_CD, c.MAJ_CAT, c.ARS_TABLE GRID, UPPER(TRIM(c.VALUE)) VALUE, c.CONT
           FROM V2RETAIL.GOLD.ARS_CONT_MASTER_SNAP c JOIN b ON b.ST_CD = c.ST_CD AND b.MAJ_CAT = c.MAJ_CAT
           WHERE c.ARS_TABLE <> 'SZ' AND c.ST_CD <> 'CO'),
    c AS (SELECT * FROM cs
          UNION ALL
          SELECT b.ST_CD, b.MAJ_CAT, c.ARS_TABLE, UPPER(TRIM(c.VALUE)), c.CONT   -- company level where the store has none
          FROM V2RETAIL.GOLD.ARS_CONT_MASTER_SNAP c JOIN b ON b.MAJ_CAT = c.MAJ_CAT
          WHERE c.ARS_TABLE <> 'SZ' AND c.ST_CD = 'CO'
            AND NOT EXISTS (SELECT 1 FROM cs x WHERE x.ST_CD = b.ST_CD AND x.MAJ_CAT = b.MAJ_CAT AND x.GRID = c.ARS_TABLE)
          UNION ALL
          SELECT z.ST_CD, z.MAJ_CAT, 'SZ', z.SZ, z.CONT
          FROM (SELECT ST_CD, MAJ_CAT_CD MAJ_CAT, {sql_size('SZ')} SZ, SUM(CONT) CONT FROM (
                  SELECT ST_CD, MAJ_CAT_CD, SZ, "{month}" CONT FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM
                  UNION ALL SELECT ST_CD, MAJ_CAT_CD, SZ, "{month}" FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_KIDS)
                WHERE CONT IS NOT NULL GROUP BY 1, 2, 3) z
          JOIN b ON b.ST_CD = z.ST_CD AND b.MAJ_CAT = z.MAJ_CAT),
    cv AS (SELECT ST_CD, MAJ_CAT, GRID, VALUE, SUM(CONT) CONT FROM c GROUP BY 1, 2, 3, 4),
    cg AS (SELECT DISTINCT ST_CD, MAJ_CAT, GRID FROM cv),
    x AS (SELECT hv.*, hv.S0001 + hv.S0002 STOCK_Q, b.MBQ, b.WPW, IFF(b.MBQ > 0 OR b.WPW = 1, b.PLAN, GREATEST(b.PLAN, b.S30)) KEEP_SALE, b.S30,
                 cv.CONT, cg.GRID IS NOT NULL HAS_GRID, NVL(ga.AUTO_Q, 0) AUTO_RAW, NVL(ga.AUTO_Q, 0) * b.LEV AUTO_GRID
          FROM hv JOIN b ON b.ST_CD = hv.ST_CD AND b.MAJ_CAT = hv.MAJ_CAT
          LEFT JOIN V2RETAIL.PULSE.IST_GRID_AUTO_SALE ga   -- 12-11-2026 user: auto sale plan at grid level
                 ON ga.ST_CD = hv.ST_CD AND ga.MAJ_CAT = hv.MAJ_CAT AND ga.GRID = hv.GRID AND ga.VALUE = hv.VALUE
          LEFT JOIN cv ON cv.ST_CD = hv.ST_CD AND cv.MAJ_CAT = hv.MAJ_CAT AND cv.GRID = hv.GRID AND cv.VALUE = hv.VALUE
          LEFT JOIN cg ON cg.ST_CD = hv.ST_CD AND cg.MAJ_CAT = hv.MAJ_CAT AND cg.GRID = hv.GRID
          WHERE hv.S0001 + hv.S0002 > 0)
    SELECT '{stock_dt}'::DATE STOCK_DT, '{month}'::DATE SZ_CONT_MONTH, ST_CD, MAJ_CAT, GRID, VALUE,
           ROUND(S0001, 3) S0001, ROUND(S0002, 3) S0002, ROUND(STOCK_Q, 3) STOCK_Q, ROUND(P_IT, 3) P_IT, ROUND(P_RDC, 3) P_RDC, ROUND(P_HUB, 3) P_HUB, ROUND(P_PTL, 3) P_PTL,
           ROUND(PIPE_Q, 3) PIPE_Q, ROUND(STOCK_V, 2) STOCK_V,
           MBQ, KEEP_SALE, S30 SALE_30D, CONT,
           CASE WHEN MBQ <= 0 AND S30 <= 0 AND WPW = 0 THEN 'MBQ 0, NO SALE 30D' WHEN VALUE = '(NO VALUE)' THEN 'NO VALUE'
                WHEN NOT HAS_GRID THEN 'NO GRID CONT' WHEN CONT IS NULL THEN 'NOT IN GRID'
                WHEN MBQ <= 0 AND WPW = 0 THEN 'MBQ 0, SELLING' ELSE '' END NOTE,
           CASE WHEN NOTE = 'MBQ 0, NO SALE 30D' THEN STOCK_Q WHEN NOTE IN ('NO VALUE', 'NO GRID CONT') THEN 0
                ELSE ROUND(GREATEST(LEAST(STOCK_Q + PIPE_Q - MBQ * NVL(CONT, 0)
                                          - GREATEST(KEEP_SALE * NVL(CONT, 0), AUTO_GRID), STOCK_Q), 0), 3) END EXCESS_SALE,
           CASE WHEN NOTE = 'MBQ 0, NO SALE 30D' THEN STOCK_Q WHEN NOTE IN ('NO VALUE', 'NO GRID CONT') THEN 0
                ELSE ROUND(GREATEST(LEAST(STOCK_Q + PIPE_Q - MBQ * NVL(CONT, 0), STOCK_Q), 0), 3) END EXCESS_NOSALE,
           ROUND(AUTO_RAW, 1) AUTO_SALE_GRID,                                           -- auto plan of this value (no leverage)
           ROUND(GREATEST(KEEP_SALE * NVL(CONT, 0), AUTO_GRID), 1) KEEP_SALE_GRID       -- sale kept for this value
    FROM x"""
    comment = ("Inter Store Transfer: excess of every store x major category x grid value (SZ, RNG_SEG, FIT, CLR ...), "
               "same rules as the category excess per value; read by the portal /ist Excess (all stores) tab. "
               "Built daily by Desktop/INTER STORE TRANSFER/automation/ist_excess_grid_prep.py")
    cur.execute(f"CREATE OR REPLACE TABLE {OUT}_NEW CLUSTER BY (GRID, ST_CD) COMMENT = '{comment}' AS {sql}")
    cur.execute(f"CREATE TABLE IF NOT EXISTS {OUT} LIKE {OUT}_NEW")
    cur.execute(f"ALTER TABLE {OUT} SWAP WITH {OUT}_NEW")
    cur.execute(f"DROP TABLE {OUT}_NEW")
    for r in cur.execute(f"""SELECT GRID, COUNT(*), COUNT(DISTINCT ST_CD), ROUND(SUM(STOCK_Q)), ROUND(SUM(EXCESS_SALE)),
                                    ROUND(SUM(IFF(NOTE IN ('NO VALUE', 'NO GRID CONT'), STOCK_Q, 0)))
                             FROM {OUT} GROUP BY 1 ORDER BY 1""").fetchall():
        print(r)
    # store x variant article rows (user 05-11-2026: "in store excess i also need store, maj cat, grid and variant article").
    # Every grid value of the article as it is used in IST_EXCESS_GRID + generic article stock / 30-day sale for the pick
    # order the portal uses to share a line's excess over its articles (PICK_ORD 1 = goes first).
    gv = ", ".join(("COALESCE(NULLIF(" + (sql_size("COALESCE(h.SIZE_1, at.VA_SIZE)") if g == "SZ" else f"at.{g}")
                    + f", ''), '(NO VALUE)') {g}") for g in GRIDS)
    art_sql = ctes + f"""
    d AS (SELECT ST_CD, ARTICLE_NUMBER ART, MAX(GEN_ART_NUMBER) GA, MAX(GEN_ART_DESC) GA_DESC, MAX(COLOR) COLOR
          FROM {STK} WHERE DT = '{stock_dt}' AND KPI IN ('0001', '0002') GROUP BY 1, 2),
    r AS (SELECT h.ST_CD, h.MAJ_CAT, h.ART, d.GA, d.GA_DESC, d.COLOR, {gv},
                 h.S0001, h.S0002, h.S0001 + h.S0002 STOCK_Q, h.P_IT + h.P_RDC + h.P_HUB + h.P_PTL PIPE_Q, h.STOCK_V
          FROM h JOIN at ON at.ART = h.ART LEFT JOIN d ON d.ST_CD = h.ST_CD AND d.ART = h.ART
          WHERE h.S0001 + h.S0002 > 0),
    r2 AS (SELECT r.*, SUM(r.STOCK_Q) OVER (PARTITION BY r.ST_CD, r.GA) GENART_STOCK, COALESCE(g.SALE_Q_L30D, 0) GENART_SALE_L30D
           FROM r LEFT JOIN V2RETAIL.PULSE.V_IST_GENART_SALE_L30D g ON g.ST_CD = r.ST_CD AND g.GEN_ART_NUMBER = r.GA)
    SELECT '{stock_dt}'::DATE STOCK_DT, ST_CD, MAJ_CAT, ART VAR_ARTICLE, GA GEN_ART_NUMBER, GA_DESC GEN_ART_DESC, COLOR,
           {", ".join(GRIDS)}, ROUND(S0001, 3) S0001, ROUND(S0002, 3) S0002, ROUND(STOCK_Q, 3) STOCK_Q, ROUND(PIPE_Q, 3) PIPE_Q,
           ROUND(STOCK_V, 2) STOCK_V, ROUND(GENART_STOCK, 3) GENART_STOCK, ROUND(GENART_SALE_L30D, 3) GENART_SALE_L30D,
           ROW_NUMBER() OVER (PARTITION BY ST_CD, MAJ_CAT ORDER BY IFF(GENART_SALE_L30D <= 0, 0, 1),
                              GENART_STOCK / NULLIF(GENART_SALE_L30D, 0) DESC NULLS FIRST, STOCK_Q DESC, ART) PICK_ORD
    FROM r2"""
    acomment = ("Inter Store Transfer: store x variant article stock (SLoc 0001 + 0002) with every grid value, for the portal /ist "
                "Excess (all stores) article view; PICK_ORD = order the excess is given to articles (no generic article sale, "
                "then slowest, then biggest stock). Built daily by ist_excess_grid_prep.py")
    cur.execute(f"CREATE OR REPLACE TABLE {ART}_NEW CLUSTER BY (ST_CD) COMMENT = '{acomment}' AS {art_sql}")
    cur.execute(f"CREATE TABLE IF NOT EXISTS {ART} LIKE {ART}_NEW")
    cur.execute(f"ALTER TABLE {ART} SWAP WITH {ART}_NEW")
    cur.execute(f"DROP TABLE {ART}_NEW")
    print("article rows", cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ST_CD), ROUND(SUM(STOCK_Q)) FROM {ART}").fetchone())
    print(f"done in {time.time() - t0:.0f}s")
finally:
    conn.close()
