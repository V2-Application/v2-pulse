"""RDC HU CREATION (user 24-11-2026): daily HUs created at RDC DH24 / DW01 / DK04, split by packing material
(BORA = VHILM 11, CARTOON = 1512002250 + 22 (user 24-11: 22 counts as carton)), from Snowflake BRONZE.VEKP (ERDAT = created on).
RDC of a HU:
  - HU against a delivery (VPOBJ 01): delivery shipping point LIKP.VSTEL (VPOBJKEY = delivery no). Live SAP VEKP.VSTEL
    is NOT used: SAP re-points it to the hub (DH27 / DJ02 / DW02) when the hub re-assigns the HU.
  - non-assigned HU (VPOBJ 12 etc): VEPO.WERKS (for delivery HUs VEPO.WERKS = receiving store).
Creates dynamic table GOLD.DT_RDC_HU_CREATION (1 h lag) + view PULSE.V_WM_RDC_HU_CREATION. Re-runnable."""
import sys
import time

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

ROLE = "PROGRAMMER_DEV_ROLE"
DT = "V2RETAIL.GOLD.DT_RDC_HU_CREATION"
VIEW = "V2RETAIL.PULSE.V_WM_RDC_HU_CREATION"
FROM_DT = "20250401"

DT_SQL = f"""
CREATE OR REPLACE DYNAMIC TABLE {DT} TARGET_LAG = '1 hour' WAREHOUSE = V2_WH AS
WITH h AS (
  SELECT VENUM, ERDAT, VPOBJ, VPOBJKEY, VHILM FROM V2RETAIL.BRONZE.VEKP
  WHERE ERDAT >= '{FROM_DT}'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY VENUM ORDER BY _LOADED_AT DESC) = 1),
p AS (SELECT VENUM, MAX(WERKS) AS WERKS, SUM(VEMNG) AS QTY, COUNT(DISTINCT MATNR) AS ARTS
      FROM V2RETAIL.BRONZE.VEPO WHERE VENUM IN (SELECT VENUM FROM h) GROUP BY 1),
l AS (SELECT VBELN, MAX(VSTEL) AS VSTEL FROM V2RETAIL.BRONZE.LIKP
      WHERE VBELN IN (SELECT VPOBJKEY FROM h WHERE VPOBJ = '01') GROUP BY 1),
x AS (
  SELECT h.VENUM, TRY_TO_DATE(h.ERDAT, 'YYYYMMDD') AS HU_DT,
         IFF(h.VPOBJ = '01', l.VSTEL, p.WERKS) AS RDC,
         IFF(h.VPOBJ = '01', p.WERKS, NULL) AS TO_STORE,
         IFF(h.VPOBJ = '01', 'AGAINST DELIVERY', 'NON-ASSIGNED (NO DELIVERY)') AS HU_TYPE,
         LTRIM(h.VHILM, '0') AS PM_CD, p.QTY, p.ARTS
  FROM h LEFT JOIN p ON p.VENUM = h.VENUM LEFT JOIN l ON l.VBELN = h.VPOBJKEY AND h.VPOBJ = '01')
SELECT HU_DT, RDC, HU_TYPE, TO_STORE, PM_CD,
       CASE WHEN PM_CD = '11' THEN 'BORA' WHEN PM_CD IN ('1512002250', '22') THEN 'CARTOON' ELSE 'OTHER' END AS PM_TYPE,
       COUNT(*) AS HU_CNT, SUM(QTY) AS QTY, SUM(ARTS) AS ART_LINES
FROM x WHERE RDC IN ('DH24', 'DW01', 'DK04')
GROUP BY 1, 2, 3, 4, 5, 6
"""

DUP_FROM = "2026-11-01"
DUP_COLS = ["EXT_HU", "INT_HU", "HU_SEQ", "DUP_EXT_HU", "DUP_INT_HU", "DUP_EXTRA_HU", "DUP_OPEN_HU", "DUP_OPEN_QTY",
            "DUP_QTY", "DUP_REASON", "DUP_PGI_STATUS", "DUP_HU_PGI", "DUP_DLV_STO", "DUP_TO_PLANT", "DUP_DLV_TIME", "DUP_CREATED_BY", "DUP_HU_PLANT", "DUP_REASON_DETAIL", "DUP_GAP",
            "DUP_CORR_STATUS", "DUP_STO_STATUS", "DUP_CORR_DONE", "DUP_CORR_PEND", "DUP_STO_OPEN", "DUP_DEL_HU", "DUP_PEND_ROW", "DUP_STO_ROW"]
DUP_MEAS = ("DUP_EXT_HU", "DUP_INT_HU", "DUP_EXTRA_HU", "DUP_OPEN_HU", "DUP_OPEN_QTY", "DUP_QTY",
            "DUP_CORR_DONE", "DUP_CORR_PEND", "DUP_STO_OPEN", "DUP_DEL_HU", "DUP_PEND_ROW", "DUP_STO_ROW")
DUP_NULLS = ", ".join(f"NULL AS {c}" if c in ("EXT_HU", "INT_HU") or c.startswith("DUP_") and c not in
                      DUP_MEAS
                      else f"NULL::NUMBER(18,3) AS {c}" if c == "HU_SEQ" else f"0 AS {c}" for c in DUP_COLS)

VIEW_SQL = f"""
CREATE OR REPLACE VIEW {VIEW} COPY GRANTS AS
SELECT d.RDC, d.RDC || ' - ' || COALESCE(r.NAME1, '') AS RDC_NM,
       d.HU_DT, TO_CHAR(d.HU_DT, 'YYYY-MM-DD') AS HU_DAY, TO_CHAR(d.HU_DT, 'YYYY-MM') AS HU_MONTH,
       TO_CHAR(d.HU_DT, 'YYYY') AS HU_YEAR, d.HU_TYPE,
       d.TO_STORE, COALESCE(d.TO_STORE || ' - ' || s.NAME1, d.TO_STORE) AS TO_STORE_NM,
       d.PM_CD, d.PM_TYPE, d.PM_CD || ' - ' || IFF(d.PM_CD = '22', 'CARTOON (VENDOR 22)', d.PM_TYPE) || ' PACKING MATERIAL' AS PACKING_MATERIAL,
       d.HU_CNT, IFF(d.PM_TYPE = 'BORA', d.HU_CNT, 0) AS BORA_HU, IFF(d.PM_TYPE = 'CARTOON', d.HU_CNT, 0) AS CARTOON_HU,
       IFF(d.PM_TYPE = 'VENDOR', d.HU_CNT, 0) AS VENDOR_HU, IFF(d.PM_TYPE = 'OTHER', d.HU_CNT, 0) AS OTHER_HU,
       d.QTY, IFF(d.PM_TYPE = 'BORA', d.QTY, 0) AS BORA_QTY, IFF(d.PM_TYPE = 'CARTOON', d.QTY, 0) AS CARTOON_QTY,
       d.ART_LINES,
       TO_CHAR(CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', (SELECT MAX(_LOADED_AT) FROM V2RETAIL.BRONZE.VEKP)), 'DD-MM-YYYY HH24:MI') AS LAST_REFRESHED,
       'CREATION' AS ROW_SRC, {DUP_NULLS}
FROM {DT} d
LEFT JOIN V2RETAIL.BRONZE.T001W r ON r.WERKS = d.RDC
LEFT JOIN V2RETAIL.BRONZE.T001W s ON s.WERKS = d.TO_STORE
UNION ALL
-- 26-11-2026 DUPLICATE HU tab: one row per internal HU of an external HU (EXIDV2) that has 2+ internal HUs
-- (GOLD.RDC_HU_DUP, built by dup/load_rdc_hu_dup.py from live SAP). Creation measures are 0 on these rows.
SELECT x.GRP_RDC, x.GRP_RDC || ' - ' || COALESCE(r.NAME1, ''), x.HU_DT, TO_CHAR(x.HU_DT, 'YYYY-MM-DD'), TO_CHAR(x.HU_DT, 'YYYY-MM'),
       TO_CHAR(x.HU_DT, 'YYYY'), IFF(x.VPOBJ = '01', 'AGAINST DELIVERY', 'NON-ASSIGNED (NO DELIVERY)'),
       NULL, NULL, x.PM_CD, NULL, NULL, 0, 0, 0, 0, 0, 0, 0, 0, 0,
       TO_CHAR(CONVERT_TIMEZONE('Asia/Kolkata', x.REFRESHED_AT), 'DD-MM-YYYY HH24:MI'),
       'DUP', LTRIM(x.EXIDV2, '0'), LTRIM(x.EXIDV, '0'), x.HU_SEQ, IFF(x.HU_SEQ = x.INT_HU_CNT, 1, 0), 1, IFF(x.HU_SEQ > 1, 1, 0),
       IFF(x.PGI_DT IS NULL AND x.HU_DELETED_AT IS NULL, 1, 0), IFF(x.PGI_DT IS NULL AND x.HU_DELETED_AT IS NULL, x.QTY, 0), x.QTY, x.REASON_TYPE, x.PGI_STATUS, x.HU_PGI,
       x.DLV || COALESCE(' / STO ' || x.STO, ''), COALESCE(x.TO_PLANT || ' - ' || t.NAME1, x.TO_PLANT),
       TO_CHAR(x.DLV_TS, 'DD-MM-YYYY HH24:MI:SS'), x.ERNAM,
       COALESCE(x.RDC || ' - ' || c.NAME1, x.RDC), x.REASON_DETAIL, x.GAP_TXT,
       -- 30-11 correction tracking (loader re-reads SAP: extra HU deleted = correction done; STO of it still open = to close)
       x.CORR_STATUS, x.STO_STATUS,
       IFF(x.HU_SEQ = x.INT_HU_CNT AND LEFT(x.CORR_STATUS, 2) IN ('2.', '3.'), 1, 0),
       IFF(x.HU_SEQ = x.INT_HU_CNT AND LEFT(x.CORR_STATUS, 2) = '1.', 1, 0),
       IFF(x.HU_SEQ = x.INT_HU_CNT AND LEFT(x.CORR_STATUS, 2) = '2.', 1, 0),
       IFF(x.HU_DELETED_AT IS NOT NULL, 1, 0),
       IFF(LEFT(x.CORR_STATUS, 2) = '1.', 1, 0), IFF(x.STO_STATUS LIKE 'STO OPEN%', 1, 0)   -- per-row flags (coloured in detail)
FROM V2RETAIL.GOLD.RDC_HU_DUP x
LEFT JOIN V2RETAIL.BRONZE.T001W r ON r.WERKS = x.GRP_RDC
LEFT JOIN V2RETAIL.BRONZE.T001W c ON c.WERKS = x.RDC
LEFT JOIN V2RETAIL.BRONZE.T001W t ON t.WERKS = x.TO_PLANT
WHERE x.GRP_RDC IN ('DH24', 'DW01', 'DK04')
  AND x.LAST_DT >= '{DUP_FROM}'   -- user 26-11: duplicate tab for November only (duplicate created in/after this month)
"""


def main():
    t0 = time.time()
    cur = connect().cursor()
    cur.execute(f"USE ROLE {ROLE}")
    cur.execute("USE WAREHOUSE V2_WH")
    cur.execute(DT_SQL)
    cur.execute(f"ALTER DYNAMIC TABLE {DT} REFRESH")
    cur.execute(VIEW_SQL)
    cur.execute(f"GRANT SELECT ON VIEW {VIEW} TO ROLE PULSE_SVC_ROLE")
    cur.execute(f"GRANT SELECT ON DYNAMIC TABLE {DT} TO ROLE PULSE_SVC_ROLE")
    cur.execute(f"""SELECT COUNT(*), SUM(HU_CNT), SUM(BORA_HU), SUM(CARTOON_HU), SUM(VENDOR_HU), SUM(OTHER_HU),
                    MIN(HU_DT), MAX(HU_DT) FROM {VIEW}""")
    print("rows/hu/bora/cartoon/vendor/other/min/max", cur.fetchone())
    cur.execute(f"""SELECT HU_DAY, RDC, HU_TYPE, SUM(HU_CNT), SUM(BORA_HU), SUM(CARTOON_HU), SUM(VENDOR_HU)
                    FROM {VIEW} WHERE HU_DT >= '2026-11-18' GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")
    for r in cur.fetchall():
        print(r)
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
