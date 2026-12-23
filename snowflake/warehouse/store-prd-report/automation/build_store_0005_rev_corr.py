"""STORE PRD-0005: 0005 -> 0001 stock corrections that were REVERSED (user 19-11-2026, after HH15 / 1123131999001:
311 0005 -> 0001 posted and reversed by 312 the same day, so the stock is still in 0005 without HU).
Per store x article since 01-04-2026 from BRONZE.MATDOC (LGORT 0005, UMLGO 0001):
  correction = 311 issue leg (SHKZG H); reversal = 312 leg posted back into 0005 (SHKZG S).
Only store x article with a reversal are kept. Writes V2RETAIL.GOLD.STORE_0005_REV_CORR; the Pulse BI view
PULSE.V_WM_STORE_PRD_0005_BI joins it to the CLOSING rows (REV_CORR_* columns).
Called at the end of build_store_hu_closing.py (task 07:30); can run alone."""
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")

TABLE = "V2RETAIL.GOLD.STORE_0005_REV_CORR"
LASTIN = "V2RETAIL.GOLD.STORE_0005_LAST_IN"
# 19-11-2026 (user: date wise + month wise filter on the "0005 stock without HU" tab): last date stock entered store
# sloc 0005 (311 receiving leg SHKZG S from any sloc, or 312 reversal posted back into 0005), per store x article.
SQL_LASTIN = f"""CREATE OR REPLACE TABLE {LASTIN} AS
SELECT WERKS STORE, LTRIM(MATNR, '0') ART, MAX(TRY_TO_DATE(BUDAT, 'YYYYMMDD')) LAST_IN_DATE,
       MAX_BY(UMLGO, BUDAT || MBLNR) LAST_IN_FROM
FROM V2RETAIL.BRONZE.MATDOC
WHERE BUDAT >= '20260101' AND BUDAT < TO_CHAR(CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE, 'YYYYMMDD')   -- up to D-1 = closing date
  AND LGORT = '0005' AND SHKZG = 'S' AND BWART IN ('311', '312')
  AND WERKS IN (SELECT ST_CD FROM V2RETAIL.BRONZE.STORE_PLANT_MASTER_DV2)
GROUP BY 1, 2"""
SQL = f"""CREATE OR REPLACE TABLE {TABLE} AS
WITH m AS (
  SELECT WERKS STORE, LTRIM(MATNR, '0') ART, BWART, MENGE, TRY_TO_DATE(BUDAT, 'YYYYMMDD') DT, MBLNR, USNAM
  FROM V2RETAIL.BRONZE.MATDOC
  WHERE BUDAT >= '20260401' AND LGORT = '0005' AND UMLGO = '0001'
    AND ((BWART = '311' AND SHKZG = 'H') OR (BWART = '312' AND SHKZG = 'S')))
SELECT STORE, ART,
       SUM(IFF(BWART = '311', MENGE, 0)) CORR_QTY,
       SUM(IFF(BWART = '312', MENGE, 0)) REV_QTY,
       MAX(IFF(BWART = '311', DT, NULL)) LAST_CORR_DATE,
       MAX(IFF(BWART = '312', DT, NULL)) LAST_REV_DATE,
       MAX_BY(IFF(BWART = '312', MBLNR, NULL), IFF(BWART = '312', TO_VARCHAR(DT, 'YYYYMMDD') || MBLNR, NULL)) LAST_REV_DOC,
       MAX_BY(IFF(BWART = '312', USNAM, NULL), IFF(BWART = '312', TO_VARCHAR(DT, 'YYYYMMDD') || MBLNR, NULL)) REV_BY,
       CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ BUILT_AT
FROM m GROUP BY 1, 2 HAVING SUM(IFF(BWART = '312', MENGE, 0)) > 0"""


def build(c):
    """c = Snowflake cursor (as in build_store_hu_closing.py) or connection."""
    cur = c.cursor() if hasattr(c, "cursor") else c
    cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    cur.execute("USE SECONDARY ROLES ALL")
    cur.execute(SQL)
    cur.execute(f"GRANT SELECT ON TABLE {TABLE} TO ROLE PULSE_SVC_ROLE")
    cur.execute(SQL_LASTIN)
    cur.execute(f"GRANT SELECT ON TABLE {LASTIN} TO ROLE PULSE_SVC_ROLE")
    print("STORE_0005_LAST_IN rows", cur.execute(f"SELECT COUNT(*), MAX(LAST_IN_DATE) FROM {LASTIN}").fetchone())
    n = cur.execute(f"SELECT COUNT(*), SUM(REV_QTY) FROM {TABLE}").fetchone()
    print("STORE_0005_REV_CORR rows", n[0], "reversed qty", n[1])


if __name__ == "__main__":
    from build_bin_art_report import connect
    conn = connect()
    try:
        build(conn)
    finally:
        conn.close()
