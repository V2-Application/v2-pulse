-- V2Pulse Planning: BGT vs LYSP SALE GAP view (PULSE.V_PLN_SALE_MTH_RPT), store x maj-cat x month: MTD (Day Ref ACT),
-- BGT (Month Plan Live WITH STR FINAL) and LYSP sale, the gap % and <70% / 70-130% / >130% labels, maj-cats of the Product Master only.
-- 18-Dec-2026: this file had been overwritten with the word "ran" (commit 695da79 "update data"); rebuilt from the live definition
-- (GET_DDL) with one change: LYSP QTY (LYSP_SALE_Q) now comes from GLD_MONTH_PLAN_APPROVED.REV_LYSP_QTY2.
-- Read by pulse/modules/mis_pln_explorers.py report pln-sale-mth-gap and the pln_sale_gap_masters / counts views (same column names).
-- Safe to re-run (run as DATA_PLATFORM_ADMIN); COPY GRANTS keeps the existing grants.

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT COPY GRANTS
  COMMENT = 'V2Pulse Planning monthly sale report: MTD (Auto Sale, Day Ref ACT) / BGT (Month Plan Live WITH STR FINAL) / LYSP sale, store x maj-cat x month, maj-cats of the Product Master only'
AS
WITH sm AS (SELECT TRIM(ST_CD) AS K, STATE, ST_NM, OLD_NEW FROM V2RETAIL.SILVER.VW_MIS_STORE_MASTER
            QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1),
     ds AS (SELECT TRIM(ST_CD) AS K, ST_NM, STATE, STATUS, OP_DATE FROM V2RETAIL.AKS_SILVER.SLV_DIM_STORE
            QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1),
     pm AS (SELECT TRIM(MAJ_CAT) AS MAJ_CAT, SEG, DIV, SUB_DIV, SSN, BOOK_FOLD_CAT FROM V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT
            WHERE MAJ_CAT IS NOT NULL QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(MAJ_CAT) ORDER BY UPDATED_AT DESC NULLS LAST) = 1),
     bg AS (SELECT TO_DATE(MONTH_YEAR, 'Mon-YYYY') AS MONTH_DATE, TRIM(ST_CD) AS ST_CD, ST_NM, TRIM(MAJ_CAT) AS MAJ_CAT,
                   COALESCE(WITH_STR_FINAL_Q, 0) AS BGT_SALE_Q, COALESCE(WITH_STR_FINAL_V, 0) AS BGT_SALE_V,
                   -- 14-Dec-2026 (user: "if the lysp value is negative treat it as 0"): returns-heavy months gave a negative
                   -- LYSP V (HW48 M_K_SHIRT_HS Nov-27: -47.62 -> DIFF V -8,989.87%); clamped per store x maj-cat x month
                   -- 18-Dec-2026 (user: "for the LYSP quantity column use revised LYSP quantity 2 instead"): LYSP QTY = REV_LYSP_QTY2
                   -- (was LYSP_SALE_Q); LYSP V unchanged. Negative still counts as 0.
                   GREATEST(COALESCE(REV_LYSP_QTY2, 0), 0) AS LYSP_SALE_Q, GREATEST(COALESCE(LYSP_SALE_V, 0), 0) AS LYSP_SALE_V
              FROM V2RETAIL.AKS_GOLD.GLD_MONTH_PLAN_APPROVED),
     -- 14-Dec-2026: MTD up to the last day with sale (as V_PLN_SALE_ACT_GAP), not CURRENT_DATE - 1 (the Snowflake clock is not IST, so
     -- before ~05:30 IST "yesterday" was the day before and the last loaded day was left out)
     ld AS (SELECT MAX(CAL_DATE) AS LD FROM V2RETAIL.AKS_SILVER.SLV_FCT_DAY_REF
             WHERE CAL_DATE BETWEEN DATEADD(day, -60, CURRENT_DATE()) AND CURRENT_DATE() AND ACT_SALE_V <> 0),
     rng AS (SELECT MIN(MONTH_DATE) AS D0, LEAST((SELECT LD FROM ld), LAST_DAY(MAX(MONTH_DATE))) AS D1 FROM bg),
     act AS (SELECT DATE_TRUNC('month', d.CAL_DATE) AS MONTH_DATE, TRIM(d.ST_CD) AS ST_CD, TRIM(d.MAJ_CAT) AS MAJ_CAT,
                    GREATEST(SUM(d.ACT_SALE_Q), 0) AS MTD_SALE_Q, GREATEST(SUM(d.ACT_SALE_V), 0) AS MTD_SALE_V
               FROM V2RETAIL.AKS_SILVER.SLV_FCT_DAY_REF d, rng
              WHERE d.CAL_DATE BETWEEN rng.D0 AND rng.D1
              GROUP BY 1, 2, 3)
SELECT MONTHNAME(b.MONTH_DATE) AS MONTH, YEAR(b.MONTH_DATE) AS YEAR,
       b.ST_CD, COALESCE(b.ST_NM, sm.ST_NM, ds.ST_NM) AS STORE_NAME,
       COALESCE(sm.STATE, ds.STATE) AS STATE, COALESCE(sm.OLD_NEW, ds.STATUS) AS STATUS,
       ds.OP_DATE AS ST_OPEN_DATE,   -- 15-Dec-2026 (user: "create a column of store opening date"): SLV_DIM_STORE, as LFL_STORE uses
       pm.SEG, pm.DIV, pm.SUB_DIV, b.MAJ_CAT, pm.SSN, COALESCE(pm.BOOK_FOLD_CAT, 'NO') AS BOOKFOLD_STATUS,
       COALESCE(a.MTD_SALE_Q, 0) AS MTD_SALE_Q, b.BGT_SALE_Q, b.LYSP_SALE_Q,
       b.BGT_SALE_V, b.LYSP_SALE_V, COALESCE(a.MTD_SALE_V, 0) AS MTD_SALE_V,
       ROUND(COALESCE(COALESCE(a.MTD_SALE_V, 0) / NULLIF(b.BGT_SALE_V, 0), 0) * 100, 2) AS MTD_ACH_V_PCT,
       ROUND(COALESCE(COALESCE(a.MTD_SALE_Q, 0) / NULLIF(b.BGT_SALE_Q, 0), 0) * 100, 2) AS MTD_ACH_Q_PCT,
       -- 15-Dec-2026 (user: "if the store opened in the last 2 months before December 2025, October and November, the gap
       -- percentages become zero" / store opening date = SLV_DIM_STORE / "Yes, use NA" / "NA should appear only on stores opened
       -- in this specific time period"): LFL_STORE = 'N' when the store opened in the two months before the row's month last year
       -- (Dec-2026 row: 1-Oct-2025 to 30-Nov-2025) - its LYSP is a ramp-up period (DFS's festival-mapped LYSP of Dec-2026 starts
       -- 12-Nov-2025). For those rows both gap % are 0 and GAP_V / GAP_Q are 'NA', so the count / condition views leave them out.
       -- Stores opened before or after that window, or with no opening date (not in SLV_DIM_STORE): 'Y', computed as before.
       IFF(ds.OP_DATE >= DATEADD(month, -14, b.MONTH_DATE) AND ds.OP_DATE < DATEADD(month, -12, b.MONTH_DATE), 'N', 'Y') AS LFL_STORE,
       IFF(LFL_STORE = 'N', 0, ROUND(COALESCE(b.BGT_SALE_V / NULLIF(b.LYSP_SALE_V, 0) - 1, 0) * 100, 2)) AS DIFF_BGT_LYSP_V_PCT,
       IFF(LFL_STORE = 'N', 0, ROUND(COALESCE(b.BGT_SALE_Q / NULLIF(b.LYSP_SALE_Q, 0) - 1, 0) * 100, 2)) AS GAP_BGT_LYSP_Q_PCT,
       CASE WHEN LFL_STORE = 'N' THEN 'NA' WHEN DIFF_BGT_LYSP_V_PCT < 70 THEN '<70%' WHEN DIFF_BGT_LYSP_V_PCT > 130 THEN '>130%' ELSE '70-130%' END AS GAP_V,
       CASE WHEN LFL_STORE = 'N' THEN 'NA' WHEN GAP_BGT_LYSP_Q_PCT < 70 THEN '<70%' WHEN GAP_BGT_LYSP_Q_PCT > 130 THEN '>130%' ELSE '70-130%' END AS GAP_Q
  FROM bg b
  JOIN pm ON pm.MAJ_CAT = b.MAJ_CAT
  LEFT JOIN act a ON a.MONTH_DATE = b.MONTH_DATE AND a.ST_CD = b.ST_CD AND a.MAJ_CAT = b.MAJ_CAT
  LEFT JOIN sm ON sm.K = b.ST_CD
  LEFT JOIN ds ON ds.K = b.ST_CD;

GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT TO ROLE PULSE_SVC_ROLE;
