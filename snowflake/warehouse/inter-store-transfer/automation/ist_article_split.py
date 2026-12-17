"""Inter Store Transfer at ARTICLE level (user 22-10-2026): every store x major category line of PULSE.IST_NEAREST_FIRST
(built 14:20 IST by ist_nearest_first.py) is split into the sending store's articles.
Article stock = BRONZE.DAY_WISE_ST_VAR_STOCK SLoc 0001 + 0002 (latest stock date, negatives clipped to 0; 0006 / 0017
left out 23-10-2026 by the user, their columns kept for info only).
Sale = generic article sale qty last 30 days (PULSE.V_IST_GENART_SALE_L30D over SILVER.HERO_SALE_DAILY).
Per sending store x major category the receiving lines are taken nearest first (NEAREST_RANK) and each takes articles
from what is left at the sending store, in this order:
  1. generic article NOT sold at the sending store in 30 days but sold at the receiving store
  2. generic article not sold at the sending store
  3. the rest, slowest first at the sending store (highest generic article stock / 30-day sale)
  inside a tier: best seller at the receiving store first, then biggest article stock.
An article is sent whole (all its pieces) unless the line needs less. If the article stock is less than the line qty
the gap is kept as ART_SHORT on the line (article stock date can differ from the fill-rate stock).
Writes PULSE.IST_NEAREST_FIRST_ART (one row per line x article). Usage: python ist_article_split.py"""
import collections
import csv
import json
import math
import os
import tempfile

import snowflake.connector

AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
SRC = "V2RETAIL.PULSE.IST_NEAREST_FIRST"
STK = "V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK"
SALE = "V2RETAIL.PULSE.V_IST_GENART_SALE_L30D"
TABLE = "V2RETAIL.PULSE.IST_NEAREST_FIRST_ART"
SIZE_ALIAS = {"XXL": "2XL", "XXXL": "3XL", "XXXXL": "4XL", "XXXXXL": "5XL"}   # same as the size input (13-11-2026)
TIER = {1: "NO SALE HERE, SELLS THERE", 2: "NO SALE HERE", 3: "SLOW HERE"}
COLS = ["AS_OF_DT", "STOCK_DT", "NEAREST_RANK", "FROM_ST_CD", "TO_ST_CD", "MAJ_CAT", "KM", "LINE_QTY", "LINE_ART_QTY",
        "ART_SHORT", "PICK_SEQ", "GEN_ART", "ARTICLE", "ARTICLE_DESC", "COLOR", "SIZE", "QTY", "VALUE",
        "FROM_ART_STOCK", "FROM_ART_0001", "FROM_ART_0002", "FROM_ART_0006", "FROM_ART_0017",
        "FROM_GENART_STOCK", "FROM_GENART_SALE_L30D", "TO_GENART_STOCK", "TO_GENART_SALE_L30D", "PICK_RULE"]
TYPES = ["DATE", "DATE", "NUMBER", "VARCHAR", "VARCHAR", "VARCHAR", "FLOAT", "NUMBER", "NUMBER", "NUMBER", "NUMBER",
         "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR", "NUMBER", "FLOAT", "NUMBER", "NUMBER", "NUMBER",
         "NUMBER", "NUMBER", "NUMBER", "NUMBER", "NUMBER", "NUMBER", "VARCHAR"]


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        authenticator="SNOWFLAKE_JWT", private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"))


def write(cur, table, cols, types, rows, comment):
    cur.execute(f"CREATE OR REPLACE TABLE {table}_NEW ({', '.join(f'{c} {t}' for c, t in zip(cols, types))}) "
                f"COMMENT = '{comment}'")
    stage = f"@{'.'.join(table.split('.')[:-1])}.%{table.split('.')[-1]}_NEW"
    with tempfile.TemporaryDirectory() as tmp:   # bulk PUT + COPY: row inserts take minutes
        f = os.path.join(tmp, "rows.csv")
        with open(f, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
        cur.execute(f"PUT 'file://{f.replace(os.sep, '/')}' {stage} AUTO_COMPRESS = TRUE")
        n = cur.execute(f"COPY INTO {table}_NEW FROM {stage} FILE_FORMAT = (TYPE = CSV "
                        f"FIELD_OPTIONALLY_ENCLOSED_BY = '\"' EMPTY_FIELD_AS_NULL = TRUE) PURGE = TRUE").fetchall()
    loaded = sum(r[3] for r in n)
    assert loaded == len(rows), f"{table}: loaded {loaded} of {len(rows)} rows"
    cur.execute(f"CREATE TABLE IF NOT EXISTS {table} LIKE {table}_NEW")
    cur.execute(f"ALTER TABLE {table} SWAP WITH {table}_NEW")
    cur.execute(f"DROP TABLE {table}_NEW")
    cur.execute(f"GRANT SELECT ON TABLE {table} TO ROLE PULSE_SVC_ROLE")


conn = connect()
try:
    cur = conn.cursor()
    lines = cur.execute(f"SELECT AS_OF_DT, NEAREST_RANK, FROM_ST_CD, TO_ST_CD, MAJ_CAT, KM, UNITS, SZ FROM {SRC} "
                        f"WHERE UNITS > 0 ORDER BY NEAREST_RANK").fetchall()
    sd = cur.execute(f"SELECT MAX(DT) FROM {STK} WHERE KPI = '0001'").fetchone()[0]
    # sending store articles of the categories it sends
    pool = collections.defaultdict(list)     # (from, cat) -> [article dict]
    cur.execute(f"""
        WITH l AS (SELECT DISTINCT FROM_ST_CD, MAJ_CAT FROM {SRC} WHERE UNITS > 0)
        SELECT s.ST_CD, s.MAJ_CAT, s.GEN_ART_NUMBER, s.ARTICLE_NUMBER, MAX(s.GEN_ART_DESC), MAX(s.COLOR), MAX(s.SIZE_1),
               GREATEST(SUM(IFF(KPI = '0001', STOCK_Q, 0)), 0), GREATEST(SUM(IFF(KPI = '0002', STOCK_Q, 0)), 0),
               GREATEST(SUM(IFF(KPI = '0006', STOCK_Q, 0)), 0), GREATEST(SUM(IFF(KPI = '0017', STOCK_Q, 0)), 0),
               GREATEST(SUM(STOCK_V), 0)
        FROM {STK} s JOIN l ON l.FROM_ST_CD = s.ST_CD AND l.MAJ_CAT = s.MAJ_CAT
        WHERE s.DT = %s AND s.KPI IN ('0001', '0002', '0006', '0017')
        GROUP BY 1, 2, 3, 4""", (sd,))
    for st, cat, ga, art, desc, col, size, q1, q2, q6, q17, v in cur:
        q = [math.floor(float(x)) for x in (q1, q2, q6, q17)]
        use = q[0] + q[1]   # only SLoc 0001 + 0002 is sent
        if use >= 1:
            szn = str(size or "").strip().upper()
            szn = SIZE_ALIAS.get(szn, szn) or "NO SIZE"
            pool[(st, cat)].append({"GA": str(ga), "ART": str(art), "DESC": desc, "COLOR": col, "SIZE": size, "SZN": szn,
                                    "Q": q, "STOCK": use, "LEFT": use, "UV": float(v) / max(sum(q), 1)})
    # generic article sale + stock at both ends, only for the generic articles being sent
    sale, gstk = {}, collections.defaultdict(float)
    cur.execute(f"""
        WITH l AS (SELECT DISTINCT FROM_ST_CD, TO_ST_CD, MAJ_CAT FROM {SRC} WHERE UNITS > 0),
        ga AS (SELECT DISTINCT ST_CD, MAJ_CAT, GEN_ART_NUMBER FROM {STK} s
               WHERE DT = %s AND KPI IN ('0001', '0002') AND STOCK_Q > 0
                 AND (ST_CD, MAJ_CAT) IN (SELECT FROM_ST_CD, MAJ_CAT FROM l)),
        k AS (SELECT l.FROM_ST_CD ST_CD, ga.GEN_ART_NUMBER FROM l JOIN ga ON ga.ST_CD = l.FROM_ST_CD AND ga.MAJ_CAT = l.MAJ_CAT
              UNION SELECT l.TO_ST_CD, ga.GEN_ART_NUMBER FROM l JOIN ga ON ga.ST_CD = l.FROM_ST_CD AND ga.MAJ_CAT = l.MAJ_CAT),
        gs AS (SELECT x.ST_CD, x.GEN_ART_NUMBER, SUM(GREATEST(x.STOCK_Q, 0)) Q FROM {STK} x
               JOIN k ON k.ST_CD = x.ST_CD AND k.GEN_ART_NUMBER = x.GEN_ART_NUMBER
               WHERE x.DT = %s AND x.KPI IN ('0001', '0002') GROUP BY 1, 2)
        SELECT k.ST_CD, k.GEN_ART_NUMBER, s.SALE_Q_L30D, gs.Q
        FROM k LEFT JOIN {SALE} s ON s.ST_CD = k.ST_CD AND s.GEN_ART_NUMBER = k.GEN_ART_NUMBER
        LEFT JOIN gs ON gs.ST_CD = k.ST_CD AND gs.GEN_ART_NUMBER = k.GEN_ART_NUMBER""", (sd, sd))
    for st, ga, sq, gq in cur:
        sale[(st, str(ga))] = float(sq or 0)
        gstk[(st, str(ga))] = float(gq or 0)

    out, short_lines = [], 0
    for as_of, rank, fr, to, cat, km, units, sz in lines:
        need, arts, seq, took = int(units), pool.get((fr, cat), []), 0, []
        if sz:   # size-level line (13-11-2026): only articles of that size
            arts = [a for a in arts if a["SZN"] == sz]

        def key(a):
            s_here, s_there = sale.get((fr, a["GA"]), 0), sale.get((to, a["GA"]), 0)
            tier = 1 if s_here == 0 and s_there > 0 else 2 if s_here == 0 else 3
            cover = gstk.get((fr, a["GA"]), 0) / s_here if s_here else 0
            return tier, -cover, -s_there, -a["LEFT"], a["ART"]
        for a in sorted((a for a in arts if a["LEFT"] > 0), key=key):
            if need <= 0:
                break
            q = min(a["LEFT"], need)
            a["LEFT"] -= q
            need -= q
            seq += 1
            took.append((seq, a, q, key(a)[0]))
        got = int(units) - need
        short_lines += need > 0
        for seq, a, q, tier in took:
            out.append([as_of, sd, rank, fr, to, cat, km, int(units), got, need, seq, a["GA"], a["ART"], a["DESC"],
                        a["COLOR"], a["SIZE"], q, round(q * a["UV"], 2), a["STOCK"], *a["Q"],
                        round(gstk.get((fr, a["GA"]), 0)), round(sale.get((fr, a["GA"]), 0)),
                        round(gstk.get((to, a["GA"]), 0)), round(sale.get((to, a["GA"]), 0)), TIER[tier]])
        if not took:   # no article stock at all: keep the line visible
            out.append([as_of, sd, rank, fr, to, cat, km, int(units), 0, need, 0, None, None, "NO ARTICLE STOCK", None,
                        None, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, None])
    write(cur, TABLE, COLS, TYPES, out, "Inter Store Transfer line x article split of PULSE.IST_NEAREST_FIRST - "
          "Desktop\\\\INTER STORE TRANSFER\\\\automation\\\\ist_article_split.py")
    print(f"stock date {sd}: {len(lines)} lines -> {len(out)} article rows, {sum(r[16] for r in out):,.0f} of "
          f"{sum(int(l[6]) for l in lines):,.0f} pc; {short_lines} lines short of article stock")
finally:
    conn.close()
