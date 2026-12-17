"""STORE PRD-0005: HUs DELETED at stores + stock transfer 0005 -> 0001 (user 16-11-2026: "add a tab of HU deleted from
PRD 0005 - HU wise and summary (stock transfer from 0005 to 0001, HU count and HU article)").
  HU DELETED  = store-packed HU with live SAP VEKP STATUS 0060 (GOLD.STORE_HU_DISPATCHED, load_store_hu_dispatched.py
                06:40 / 12:40), deleted date = VEKP AEDAT, contents = BRONZE.VEPO (as packed), created = BRONZE.VEKP ERDAT.
  TRANSFER    = BRONZE.MATDOC store sloc 0005 issue to 0001 (311 SHKZG H, minus 312 reversals), store x article x day.
  Each deleted HU line is matched to the same-day 0005 -> 0001 transfer of that store x article (HU number order).
Writes V2RETAIL.GOLD.STORE_HU_DELETED_DETAIL. Called at the end of build_store_hu_closing.py (task 07:30); can run alone.
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = "V2RETAIL.GOLD.STORE_HU_DELETED_DETAIL"
SQL = f"""CREATE OR REPLACE TABLE {TABLE} AS
WITH st AS (SELECT * FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 QUALIFY ROW_NUMBER() OVER (PARTITION BY ST_CD ORDER BY ST_CD) = 1),
d AS (SELECT VENUM, MAX(AEDAT) AEDAT FROM V2RETAIL.GOLD.STORE_HU_DISPATCHED WHERE STATUS = '0060' GROUP BY 1),
k AS (SELECT VENUM, MAX(EXIDV) EXIDV, MAX(ERDAT) ERDAT FROM V2RETAIL.BRONZE.VEKP WHERE VENUM IN (SELECT VENUM FROM d) GROUP BY 1),
p AS (SELECT VENUM, MAX(WERKS) WERKS, LTRIM(MATNR, '0') ART, SUM(VEMNG) Q FROM V2RETAIL.BRONZE.VEPO
      WHERE VENUM IN (SELECT VENUM FROM d) AND COALESCE(MATNR, '') <> '' GROUP BY VENUM, LTRIM(MATNR, '0')),
hl AS (SELECT p.WERKS STORE, LTRIM(k.EXIDV, '0') HU, TRY_TO_DATE(k.ERDAT, 'YYYYMMDD') CR, TRY_TO_DATE(d.AEDAT, 'YYYYMMDD') DD,
              p.ART, p.Q
       FROM p JOIN d ON d.VENUM = p.VENUM LEFT JOIN k ON k.VENUM = p.VENUM),
t AS (SELECT WERKS STORE, LTRIM(MATNR, '0') ART, TRY_TO_DATE(BUDAT, 'YYYYMMDD') DT, SUM(IFF(BWART = '311', MENGE, -MENGE)) TQ   -- 19-11-2026: 312 reversal = leg posted back INTO 0005 (SHKZG S)
      FROM V2RETAIL.BRONZE.MATDOC
      WHERE BUDAT >= (SELECT MIN(AEDAT) FROM d) AND LGORT = '0005' AND UMLGO = '0001'
        AND ((BWART = '311' AND SHKZG = 'H') OR (BWART = '312' AND SHKZG = 'S')) AND WERKS IN (SELECT ST_CD FROM st)
      GROUP BY 1, 2, 3 HAVING SUM(IFF(BWART = '311', MENGE, -MENGE)) <> 0),
m AS (SELECT hl.*, t.TQ,
             COALESCE(SUM(hl.Q) OVER (PARTITION BY hl.STORE, hl.ART, hl.DD ORDER BY hl.HU
                                      ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) CUM
      FROM hl LEFT JOIN t ON t.STORE = hl.STORE AND t.ART = hl.ART AND t.DT = hl.DD),
x AS (SELECT 'HU DELETED' EVENT, DD EVENT_DATE, STORE, HU, CR HU_CREATED_DATE, ART, Q DELETED_QTY,
             GREATEST(0, LEAST(Q, COALESCE(TQ, 0) - CUM)) TR_MATCHED_QTY, NULL::NUMBER(18,3) TR_QTY FROM m
      UNION ALL
      SELECT 'TRANSFER 0005 TO 0001', DT, STORE, NULL, NULL, ART, NULL, NULL, TQ FROM t),
v AS (SELECT TO_VARCHAR(VAR_ARTICLE) AS A, * FROM V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
      QUALIFY ROW_NUMBER() OVER (PARTITION BY VAR_ARTICLE ORDER BY MODIFY_DATE DESC NULLS LAST) = 1)
SELECT x.EVENT, x.EVENT_DATE, x.STORE AS STORE_CODE, st.ST_NM AS STORE_NAME, st.ZONE, st.REG AS REGION, st.STATE,
       COALESCE(st.ST_STAT, 'UPC') AS STORE_STATUS, x.HU, x.HU_CREATED_DATE, x.ART AS ARTICLE,
       COALESCE(NULLIF(v.ARTICLE_DESC, ''), a.ARTICLE_DESC) AS ARTICLE_DESC,
       COALESCE(NULLIF(v.SEG, ''), h.SEGMENT) AS SEG, COALESCE(NULLIF(v.DIV, ''), h.DIVISION) AS DIV,
       COALESCE(NULLIF(v.SUB_DIV, ''), h.SUB_DIVISION) AS SUB_DIV, COALESCE(NULLIF(v.MAJ_CAT, ''), h.MAJ_CATEGORY) AS MAJ_CAT,
       COALESCE(NULLIF(v.MC_DESC, ''), a.MATERIAL_GROUP_DESC, h.WGBEZ) AS MC_DESC, TO_VARCHAR(v.GEN_ART_NUMBER) AS GEN_ART,
       TO_VARCHAR(v.COLOR) AS COLOR, TO_VARCHAR(v.SIZE_1) AS SIZE,
       x.DELETED_QTY::FLOAT DELETED_QTY, x.TR_MATCHED_QTY::FLOAT TR_MATCHED_QTY, x.TR_QTY::FLOAT TR_QTY,
       CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ REFRESHED_AT
FROM x LEFT JOIN st ON st.ST_CD = x.STORE
LEFT JOIN v ON v.A = x.ART
LEFT JOIN V2RETAIL.SILVER.DIM_ARTICLE_V2 a ON a.ARTICLE_CODE = x.ART
LEFT JOIN V2RETAIL.SILVER.DIM_MERCH_HIERARCHY h ON h.MATKL = COALESCE(NULLIF(v.MC_CODE, ''), a.MATERIAL_GROUP)"""


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} [deleted] {m}"
    print(line, flush=True)
    with open(os.path.join(HERE, "store_hu_closing_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def build(c):
    t0 = dt.datetime.now()
    c.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    c.execute("USE SECONDARY ROLES ALL")
    c.execute(SQL)
    c.execute(f"GRANT SELECT ON TABLE {TABLE} TO ROLE PULSE_SVC_ROLE")
    c.execute(f"""SELECT EVENT, COUNT(DISTINCT STORE_CODE), COUNT(DISTINCT HU), SUM(DELETED_QTY), SUM(TR_MATCHED_QTY), SUM(TR_QTY),
                         MIN(EVENT_DATE), MAX(EVENT_DATE) FROM {TABLE} GROUP BY 1""")
    for r in c.fetchall():
        log(f"{r[0]}: {r[1]} stores, {r[2]} HUs, deleted {r[3] or 0:.0f}, matched {r[4] or 0:.0f}, transfer {r[5] or 0:.0f}, "
            f"{r[6]} .. {r[7]}")
    log(f"done in {(dt.datetime.now() - t0).seconds}s")


if __name__ == "__main__":
    conn = connect()
    try:
        build(conn.cursor())
    finally:
        conn.close()
