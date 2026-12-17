"""STORE PRD-0005 dashboard: DELIVERY GAP (user 10-12-2026: "give the delivery list which is made from 0001 only, as we
do the regular store GRT from 0005 location").
Store-issued GRT / return deliveries (BRONZE.LIKP VSTEL = store, LFART ZUB1 / ZGST) whose article lines (LIPS PSTYV <> 'HUPM'; 10-12: also lines with BLANK sloc -> GAP_TYPE 'SLOC BLANK';
HUPM = crate / packing-material lines, always 0001) were issued from SLOC 0001 instead of 0005. Since 01-04-2026.
Cause is usually TVKOL picking-location config (RAUBE 01 -> 0001 at that store), see memory reference-store-return-sloc-tvkol.
Writes V2RETAIL.GOLD.STORE_DLV_0001_GAP (delivery x article); the Pulse BI view PULSE.V_WM_STORE_PRD_0005_BI exposes it as
ROW_TYPE 'DLV GAP'. Trading articles only (MTART exclusion list, 10-12-2026). Called at the end of build_store_hu_closing.py (task 07:30); can run alone."""
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")

TABLE = "V2RETAIL.GOLD.STORE_DLV_0001_GAP"
SQL = f"""CREATE OR REPLACE TABLE {TABLE} AS
WITH s AS (SELECT * FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2 QUALIFY ROW_NUMBER() OVER (PARTITION BY ST_CD ORDER BY ST_CD) = 1),
st AS (SELECT ST_CD FROM s WHERE ST_TYP = 'STORE'),
w AS (SELECT WERKS, MAX(NAME1) NAME1 FROM V2RETAIL.BRONZE.T001W GROUP BY 1),
k AS (SELECT VBELN, VSTEL, LTRIM(KUNNR, '0') TO_PLANT, LFART, ERNAM, TRY_TO_DATE(ERDAT, 'YYYYMMDD') DLV_DATE, ERZET,
             TRY_TO_DATE(NULLIF(WADAT_IST, '00000000'), 'YYYYMMDD') PGI_DT, FKSTK
        FROM V2RETAIL.BRONZE.LIKP
       WHERE ERDAT >= '20260401' AND LFART IN ('ZUB1', 'ZGST') AND VSTEL IN (SELECT ST_CD FROM st)
     QUALIFY ROW_NUMBER() OVER (PARTITION BY VBELN ORDER BY ERDAT DESC) = 1),
p AS (SELECT VBELN, LTRIM(MATNR, '0') ARTICLE, COALESCE(NULLIF(TRIM(LGORT), ''), 'BLANK') LGORT, SUM(LFIMG::NUMBER(18, 3)) QTY
        FROM V2RETAIL.BRONZE.LIPS
       WHERE VBELN IN (SELECT VBELN FROM k) AND PSTYV <> 'HUPM' AND COALESCE(TRIM(LGORT), '') IN ('0001', '')   -- 10-12: blank SLOC added (user)
       GROUP BY 1, 2, 3 HAVING SUM(LFIMG::NUMBER(18, 3)) <> 0),
-- 10-12-2026 user "only trading stock": drop non-merchandise MTART (memory reference-trading-article-definition):
-- 1510-1519 FA/consumables/non-valuated, 1710/1720/1721 scrap, VERP packaging, 1810/1811/1820/1821 techpack, 1233 stationery, 2xxx RM/WIP
mt AS (SELECT LTRIM(MATNR, '0') ART, MAX(MTART) MTART FROM V2RETAIL.BRONZE.MARA
        WHERE LTRIM(MATNR, '0') IN (SELECT ARTICLE FROM p) GROUP BY 1),
v AS (SELECT TO_VARCHAR(VAR_ARTICLE) AS ART, * FROM V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
      QUALIFY ROW_NUMBER() OVER (PARTITION BY VAR_ARTICLE ORDER BY MODIFY_DATE DESC NULLS LAST) = 1)
SELECT k.VSTEL STORE_CODE, s.ST_NM STORE_NAME, s.ZONE AS ZONE, s.REG AS REGION, s.STATE, COALESCE(s.ST_STAT, 'UPC') STORE_STATUS,
       k.VBELN DELIVERY, k.LFART DLV_TYPE, k.DLV_DATE, TO_VARCHAR(k.DLV_DATE, 'YYYY-MM-DD') DLV_DATE_TXT,
       k.ERNAM CREATED_BY, k.TO_PLANT, COALESCE(t.ST_NM, tw.NAME1) TO_PLANT_NAME,
       TO_VARCHAR(k.PGI_DT, 'YYYY-MM-DD') PGI_DATE,
       -- FKSTK is not usable: store ZUB1 deliveries stay 'A' in live SAP even when invoiced (store 0090.. invoices)
       IFF(k.PGI_DT IS NULL, 'PGI PENDING', 'PGI DONE') AS DISPATCH_STAGE,
       p.LGORT SLOC, IFF(p.LGORT = '0001', 'ISSUED FROM 0001', 'SLOC BLANK') AS GAP_TYPE, p.ARTICLE,
       COALESCE(NULLIF(v.ARTICLE_DESC, ''), a.ARTICLE_DESC) ARTICLE_DESC,
       COALESCE(NULLIF(v.SEG, ''), h.SEGMENT) AS SEG, COALESCE(NULLIF(v.DIV, ''), h.DIVISION) AS DIV,
       COALESCE(NULLIF(v.SUB_DIV, ''), h.SUB_DIVISION) AS SUB_DIV, COALESCE(NULLIF(v.MAJ_CAT, ''), h.MAJ_CATEGORY) AS MAJ_CAT,
       COALESCE(NULLIF(v.MC_DESC, ''), a.MATERIAL_GROUP_DESC, h.WGBEZ) AS MC_DESC, TO_VARCHAR(v.GEN_ART_NUMBER) AS GEN_ART,
       TO_VARCHAR(v.COLOR) AS COLOR, TO_VARCHAR(v.SIZE_1) AS SIZE, p.QTY::FLOAT AS QTY,
       CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ REFRESHED_AT
  FROM p JOIN k ON k.VBELN = p.VBELN
  JOIN mt ON mt.ART = p.ARTICLE
         AND mt.MTART NOT IN ('1510', '1511', '1512', '1513', '1516', '1517', '1518', '1519', '1710', '1720', '1721', 'VERP',
                              '1810', '1811', '1820', '1821', '1233')
         AND mt.MTART NOT LIKE '2%'
  LEFT JOIN s ON s.ST_CD = k.VSTEL
  LEFT JOIN s t ON t.ST_CD = k.TO_PLANT LEFT JOIN w tw ON tw.WERKS = k.TO_PLANT
  LEFT JOIN v ON v.ART = p.ARTICLE
  LEFT JOIN V2RETAIL.SILVER.DIM_ARTICLE_V2 a ON a.ARTICLE_CODE = p.ARTICLE
  LEFT JOIN V2RETAIL.SILVER.DIM_MERCH_HIERARCHY h ON h.MATKL = COALESCE(NULLIF(v.MC_CODE, ''), a.MATERIAL_GROUP)"""


def build(c):
    """c = Snowflake cursor (as in build_store_hu_closing.py) or connection."""
    cur = c.cursor() if hasattr(c, "cursor") else c
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("USE SECONDARY ROLES ALL")
    cur.execute(SQL)
    cur.execute(f"GRANT SELECT ON TABLE {TABLE} TO ROLE PULSE_SVC_ROLE")
    n = cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT DELIVERY), COUNT(DISTINCT STORE_CODE), SUM(QTY), MAX(DLV_DATE) FROM {TABLE}").fetchone()
    print("STORE_DLV_0001_GAP lines", n[0], "deliveries", n[1], "stores", n[2], "qty", n[3], "last dlv", n[4])


if __name__ == "__main__":
    from build_bin_art_report import connect
    conn = connect()
    try:
        build(conn)
    finally:
        conn.close()
