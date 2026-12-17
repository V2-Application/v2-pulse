"""Inter Store Transfer - GRID LEVEL inputs (user 22-10-2026). Builds the tables the portal /ist "Grid plan" engine reads,
so a transfer plan can be made on the portal for any chosen set of grids:
  PULSE.IST_GRID_POOL  one row per SENDING store x article (store x major category with excess, see ist_nearest_first.py
                       rules) with stock (SLoc 0001 + 0002; 0006 / 0017 columns info only, user 23-10-2026), value, sender generic article 30-day sale and
                       the article's grid values
  PULSE.IST_GRID_NEED  one row per store x major category x grid x grid value that has a contribution: CONT and HAVE_Q
                       (receiving store: stock + pipeline at that grid value; sending store: stock)
Grid contribution: GOLD.ARS_CONT_MASTER_SNAP (ARS master, snapshot 30-09-2026; CLR / FAB / M_VND_CD exist only at company
level ST_CD 'CO' and apply to every store; ARS SZ is NOT used). Size contribution: BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM
+ _KIDS, month column CONT_MONTH (first month with data from the current month on).
Article grid values: RNG_SEG GOLD.V_VAR_ARTICLE_MASTER; MERGE_RNG_SEG (E,V=EV  P,SP=PSP) and MERGE2_RNG_SEG (V,P=VP) from it;
FIT GOLD.DIM_PRODUCT_V2; M_YARN_02 / WEAVE_2 / CLR / M_VND_CD ARS_BRONZE.MASTER_PRODUCT; FAB ARS_BRONZE.ARS_LISTING_HISTORY
(latest per generic article); SZ = SIZE_1 (XXL read as 2XL ...).
Only store x categories that can take part are kept: senders (MBQ > 0, or MBQ 0 + sold in last 30 days with keep = MAX(plan, L30D sale) since 24-10-2026; stock - MBQ - 30D sale >= MIN_QTY) and operating
receivers (MBQ - stock - pipeline >= MIN_QTY) of a category that has a sender (no km limit since 23-10-2026).
Runs daily after ist_nearest_first.py (14:20). Usage: python ist_grid_prep.py"""
import collections
import csv
import datetime as dt
import json
import math
import os
import tempfile

import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
MIN_QTY = 4        # user 23-10-2026 (was 10)
MAX_KM = None      # no distance limit (user 23-10-2026, was 150)
SRC = "V2RETAIL.PULSE.IST_BGT_INPUT"
KEYS = "V2RETAIL.PULSE.IST_GRID_KEYS"
POOL = "V2RETAIL.PULSE.IST_GRID_POOL"
NEED = "V2RETAIL.PULSE.IST_GRID_NEED"
STK = "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK"
SLOCS = ("0001", "0002", "0006", "0017")   # columns carried
USE_SLOCS = ("0001", "0002")              # stock that counts / is sent (user 23-10-2026)
PIPE_KPIS = ("DH24_PRD", "DW01_PRD", "F_HUBPRD", "G_HUBPRD", "PTL")
SIZE_ALIAS = {"XXL": "2XL", "XXXL": "3XL", "XXXXL": "4XL", "XXXXXL": "5XL"}
# grid -> SQL expression over the attribute CTE (column name = grid name)
GRIDS = ["RNG_SEG", "MERGE_RNG_SEG", "MERGE2_RNG_SEG", "FIT", "M_YARN_02", "WEAVE_2", "CLR", "FAB", "M_VND_CD", "SZ"]


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"))


def km(a, b):
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def sql_size(col):
    whens = " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in SIZE_ALIAS.items())
    return f"CASE UPPER(TRIM({col})) {whens} ELSE UPPER(TRIM({col})) END"


def write(cur, table, cols, types, rows, comment):
    """Bulk load rows (PUT + COPY) into table_NEW and swap it in."""
    cur.execute(f"CREATE OR REPLACE TABLE {table}_NEW ({', '.join(f'{c} {t}' for c, t in zip(cols, types))}) "
                f"COMMENT = '{comment}'")
    stage = f"@{'.'.join(table.split('.')[:-1])}.%{table.split('.')[-1]}_NEW"
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "rows.csv")
        with open(f, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
        cur.execute(f"PUT 'file://{f.replace(os.sep, '/')}' {stage} AUTO_COMPRESS = TRUE")
        n = cur.execute(f"COPY INTO {table}_NEW FROM {stage} FILE_FORMAT = (TYPE = CSV "
                        f"FIELD_OPTIONALLY_ENCLOSED_BY = '\"' EMPTY_FIELD_AS_NULL = TRUE) PURGE = TRUE").fetchall()
    assert sum(r[3] for r in n) == len(rows), f"{table}: not all rows loaded"
    cur.execute(f"CREATE TABLE IF NOT EXISTS {table} LIKE {table}_NEW")
    cur.execute(f"ALTER TABLE {table} SWAP WITH {table}_NEW")
    cur.execute(f"DROP TABLE {table}_NEW")


def swap(cur, table, select_sql, comment):
    cur.execute(f"CREATE OR REPLACE TABLE {table}_NEW COMMENT = '{comment}' AS {select_sql}")
    cur.execute(f"CREATE TABLE IF NOT EXISTS {table} LIKE {table}_NEW")
    cur.execute(f"ALTER TABLE {table} SWAP WITH {table}_NEW")
    cur.execute(f"DROP TABLE {table}_NEW")
    return cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


conn = connect()
try:
    import ist_grid_auto_sale   # 12-11-2026: auto sale plan per grid value (PULSE.IST_GRID_AUTO_SALE), ~3 min
    ist_grid_auto_sale.build(conn)
    cur = conn.cursor()
    # 1. store x categories that can take part (same rules as ist_nearest_first.py)
    st_xy, snd, rcv = {}, collections.defaultdict(list), collections.defaultdict(list)
    for s, cat, lat, lon, mbq, stk, pipe, plan, op, s30, ssn in cur.execute(
            f"SELECT ST_CD, MAJ_CAT, LAT, LON, MBQ_BGT, STOCK_Q_0001 + STOCK_Q_0002, PIPE_Q, PLAN_SALE_30D, OPERATING_F, SALE_Q_L30D, PLAN_SEASON FROM {SRC}"
            f" WHERE LAT IS NOT NULL AND LON IS NOT NULL"):
        st_xy[s] = (float(lat), float(lon))
        mbq, stk, pipe, plan, s30 = (float(x or 0) for x in (mbq, stk, pipe, plan, s30))
        wpw = ssn in ("W", "PW")   # 12-11-2026: W / PW sender keeps only the sale plan (MBQ 0); receivers keep real MBQ
        smbq = 0.0 if wpw else mbq
        if mbq == 0 and not wpw:   # MBQ 0 but sold in the last 30 days: keeps MAX(plan, last 30 days sale), sends the rest (user 24-10-2026)
            plan = max(plan, s30)
        if (wpw or mbq > 0 or s30 > 0) and min(stk + pipe - smbq - plan, stk) >= MIN_QTY:   # sender pipeline counts (user 23-10-2026)
            snd[cat].append(s)
        elif op == 1 and mbq - stk - pipe >= MIN_QTY:
            rcv[cat].append(s)
    keys = []
    for cat, senders in snd.items():
        reach = {t for t in rcv.get(cat, []) for d in senders
                 if t != d and (MAX_KM is None or km(st_xy[d], st_xy[t]) <= MAX_KM)}
        if reach:
            keys += [(s, cat, "S") for s in senders] + [(t, cat, "R") for t in reach]
    print("keys", collections.Counter(k[2] for k in keys))
    write(cur, KEYS, ["ST_CD", "MAJ_CAT", "ROLE"], ["VARCHAR", "VARCHAR", "VARCHAR"], keys,
          "Inter Store Transfer grid level: store x major category taking part (S sender / R receiver) - ist_grid_prep.py")

    # size contribution month: first month column from the current month that has data
    month = None
    for m in range(0, 6):
        d = (dt.date.today().replace(day=1) + dt.timedelta(days=32 * m)).replace(day=1).isoformat()
        try:
            if cur.execute(f'SELECT COUNT("{d}") FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_KIDS').fetchone()[0]:
                month = d
                break
        except snowflake.connector.errors.ProgrammingError:
            continue
    print("size contribution month", month)

    stock_dt = cur.execute(f"SELECT MAX(DT) FROM {STK} WHERE KPI = '0001' AND DT <= (SELECT MAX(AS_OF_DT) FROM {SRC})").fetchone()[0]
    kpis = ", ".join(f"'{k}'" for k in SLOCS + PIPE_KPIS)
    base = f"""
        k AS (SELECT * FROM {KEYS}),
        sk AS (SELECT s.ST_CD, s.MAJ_CAT, s.ARTICLE_NUMBER ART, s.KPI, MAX(s.GEN_ART_NUMBER) GA, MAX(s.GEN_ART_DESC) DSC,
                      MAX(s.COLOR) COLOR, MAX(s.SIZE_1) SIZE_1, SUM(s.STOCK_Q) Q, SUM(s.STOCK_V) V
               FROM {STK} s JOIN k ON k.ST_CD = s.ST_CD AND k.MAJ_CAT = s.MAJ_CAT
               WHERE s.DT = '{stock_dt}' AND s.KPI IN ({kpis}) GROUP BY 1, 2, 3, 4),
        sa AS (SELECT ST_CD, MAJ_CAT, ART, MAX(GA) GA, MAX(DSC) DSC, MAX(COLOR) COLOR, MAX(SIZE_1) SIZE_1,
                      {", ".join(f"GREATEST(SUM(IFF(KPI = '{s}', Q, 0)), 0) S{s}" for s in SLOCS)},
                      SUM(IFF(KPI IN ('{"', '".join(SLOCS)}'), GREATEST(V, 0), 0)) STOCK_V,
                      SUM(IFF(KPI IN ('{"', '".join(PIPE_KPIS)}'), GREATEST(Q, 0), 0)) PIPE_K
               FROM sk GROUP BY 1, 2, 3),
        it AS (SELECT i.FINAL_DEST ST_CD, i.MAJ_CAT, TRY_TO_NUMBER(i.ARTICLE) ART, SUM(i.QTY) Q
               FROM V2RETAIL.GOLD.CO_INTRANSIT_HU_ART i JOIN k ON k.ST_CD = i.FINAL_DEST AND k.MAJ_CAT = i.MAJ_CAT AND k.ROLE = 'R'
               WHERE i.FINAL_DEST_TYPE = 'STORE' GROUP BY 1, 2, 3),
        arts AS (SELECT DISTINCT ART FROM sa UNION SELECT DISTINCT ART FROM it),
        va AS (SELECT VAR_ARTICLE ART, MAX(UPPER(TRIM(RNG_SEG))) RNG_SEG, MAX(GEN_ART_NUMBER) GA, MAX(SIZE_1) SIZE_1,
                      MAX(COLOR) COLOR, MAX(ARTICLE_DESC) DSC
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
               LEFT JOIN lf ON lf.GA = COALESCE(va.GA, mp.GA))"""

    # 2. sending store article pool
    n = swap(cur, POOL, f"""
        WITH {base},
        p AS (SELECT sa.*, {" + ".join(f"S{s}" for s in USE_SLOCS)} STOCK FROM sa JOIN k ON k.ST_CD = sa.ST_CD AND k.MAJ_CAT = sa.MAJ_CAT
              AND k.ROLE = 'S' WHERE FLOOR({" + ".join(f"S{s}" for s in USE_SLOCS)}) >= 1)
        SELECT '{stock_dt}'::DATE STOCK_DT, p.ST_CD, p.MAJ_CAT, p.GA GEN_ART, p.ART ARTICLE, p.DSC ARTICLE_DESC, p.COLOR,
               p.SIZE_1 SIZE, {sql_size('p.SIZE_1')} SZ, {", ".join(f"FLOOR(S{s}) S{s}" for s in SLOCS)},
               {" + ".join(f"FLOOR(S{s})" for s in USE_SLOCS)} STOCK, ROUND(p.STOCK_V, 2) STOCK_V,
               SUM(p.STOCK) OVER (PARTITION BY p.ST_CD, p.GA) GENART_STOCK, COALESCE(g.SALE_Q_L30D, 0) GENART_SALE_L30D,
               {", ".join(f"at.{g}" for g in GRIDS if g != "SZ")}
        FROM p JOIN at ON at.ART = p.ART
        LEFT JOIN V2RETAIL.PULSE.V_IST_GENART_SALE_L30D g ON g.ST_CD = p.ST_CD AND g.GEN_ART_NUMBER = p.GA""",
             "Inter Store Transfer grid level: sending store x article pool with grid values - ist_grid_prep.py")
    print("pool rows", n)

    # 3. contribution x have per store x category x grid value
    unpiv = " UNION ALL ".join(
        f"SELECT h.ST_CD, h.MAJ_CAT, '{g}' GRID, "
        + (f"{sql_size('COALESCE(h.SIZE_1, at.VA_SIZE)')}" if g == "SZ" else f"at.{g}")
        + " VALUE, h.Q FROM h JOIN at ON at.ART = h.ART" for g in GRIDS)
    n = swap(cur, NEED, f"""
        WITH {base},
        h AS (SELECT k.ST_CD, k.MAJ_CAT, k.ROLE, COALESCE(sa.ART, it.ART) ART, sa.SIZE_1,
                     COALESCE({" + ".join(f"sa.S{s}" for s in USE_SLOCS)}, 0)
                     + COALESCE(sa.PIPE_K, 0) + COALESCE(it.Q, 0) Q   -- pipeline counts at both ends (user 23-10-2026)
              FROM sa FULL JOIN it ON it.ST_CD = sa.ST_CD AND it.MAJ_CAT = sa.MAJ_CAT AND it.ART = sa.ART
              JOIN k ON k.ST_CD = COALESCE(sa.ST_CD, it.ST_CD) AND k.MAJ_CAT = COALESCE(sa.MAJ_CAT, it.MAJ_CAT)),
        hv AS (SELECT ST_CD, MAJ_CAT, GRID, VALUE, SUM(Q) HAVE_Q FROM ({unpiv}) WHERE VALUE IS NOT NULL GROUP BY 1, 2, 3, 4),
        c AS (SELECT k.ST_CD, k.MAJ_CAT, c.ARS_TABLE GRID, UPPER(TRIM(c.VALUE)) VALUE, c.CONT
              FROM V2RETAIL.GOLD.ARS_CONT_MASTER_SNAP c JOIN k ON k.ST_CD = c.ST_CD AND k.MAJ_CAT = c.MAJ_CAT
              WHERE c.ARS_TABLE <> 'SZ' AND c.ST_CD <> 'CO'
              UNION ALL
              SELECT k.ST_CD, k.MAJ_CAT, c.ARS_TABLE, UPPER(TRIM(c.VALUE)), c.CONT   -- company level only where the store has none
              FROM V2RETAIL.GOLD.ARS_CONT_MASTER_SNAP c JOIN k ON k.MAJ_CAT = c.MAJ_CAT
              WHERE c.ARS_TABLE <> 'SZ' AND c.ST_CD = 'CO'
                AND NOT EXISTS (SELECT 1 FROM V2RETAIL.GOLD.ARS_CONT_MASTER_SNAP x WHERE x.ST_CD = k.ST_CD
                                AND x.MAJ_CAT = k.MAJ_CAT AND x.ARS_TABLE = c.ARS_TABLE)
              UNION ALL
              SELECT k.ST_CD, k.MAJ_CAT, 'SZ', b.SZ, b.CONT
              FROM (SELECT ST_CD, MAJ_CAT_CD MAJ_CAT, {sql_size('SZ')} SZ, SUM(CONT) CONT FROM (
                      SELECT ST_CD, MAJ_CAT_CD, SZ, "{month}" CONT FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM
                      UNION ALL SELECT ST_CD, MAJ_CAT_CD, SZ, "{month}" FROM V2RETAIL.BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_KIDS)
                    WHERE CONT IS NOT NULL GROUP BY 1, 2, 3) b
              JOIN k ON k.ST_CD = b.ST_CD AND k.MAJ_CAT = b.MAJ_CAT)
        SELECT '{stock_dt}'::DATE STOCK_DT, '{month}'::DATE SZ_CONT_MONTH, c.ST_CD, c.MAJ_CAT, k.ROLE, c.GRID, c.VALUE,
               c.CONT, COALESCE(hv.HAVE_Q, 0) HAVE_Q, COALESCE(ga.AUTO_Q, 0) AUTO_Q   -- grid auto sale plan (12-11-2026)
        FROM c JOIN k ON k.ST_CD = c.ST_CD AND k.MAJ_CAT = c.MAJ_CAT
        LEFT JOIN hv ON hv.ST_CD = c.ST_CD AND hv.MAJ_CAT = c.MAJ_CAT AND hv.GRID = c.GRID AND hv.VALUE = c.VALUE
        LEFT JOIN V2RETAIL.PULSE.IST_GRID_AUTO_SALE ga
               ON ga.ST_CD = c.ST_CD AND ga.MAJ_CAT = c.MAJ_CAT AND ga.GRID = c.GRID AND ga.VALUE = c.VALUE""",
             f"Inter Store Transfer grid level: contribution (ARS_CONT_MASTER_SNAP, size = budget {month}) and have qty "
             f"(receiver stock + pipeline, sender stock) per store x category x grid value - ist_grid_prep.py")
    print("need rows", n)
    print(cur.execute(f"SELECT GRID, COUNT(*), COUNT(DISTINCT ST_CD || MAJ_CAT), ROUND(SUM(HAVE_Q)) FROM {NEED} GROUP BY 1 ORDER BY 1").fetchall())
finally:
    conn.close()
