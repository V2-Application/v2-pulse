-- V2Pulse Planning monthly sale report (9-Dec-2026, user: "create a view in snowflake for pulse ... st_cd, store_name, rdc,
-- state, status old/new, seg, div, sub-div, maj-cat, ssn, bookfold status ... monthly report", modelled on
-- PULSE.V_PLN_GAP_BGT_LYSP / report pln-gap-lysp "BGT SALE vs LYSP GAP · ST-MJ"; "the product majcat should exist in the
-- product master").
-- Grain: store x maj-cat x month, the months of Month Plan Live (AKS_GOLD.GLD_MONTH_PLAN_APPROVED).
--   BGT SALE Q / V   = WITH_STR_FINAL_Q / _V of the approved month plan
--   LYSP SALE Q / V  = LYSP_SALE_Q / _V of the approved month plan (Month Ref, same figures as the gap view)
--   ACT SALE Q / V   = Day Ref (AKS_SILVER.SLV_FCT_DAY_REF) ACT_SALE_Q / _V summed over the month's days up to yesterday
--                      (SAP VBRP FP bills); the current month is MTD, future months 0
-- Product hierarchy (SEG / DIV / SUB_DIV / SSN / BOOK_FOLD_CAT) from the Product Master AKS_SILVER.SLV_DIM_PRODUCT;
-- INNER join: a maj-cat not in the Product Master is left out. Store from SILVER.VW_MIS_STORE_MASTER (state, OLD/NEW)
-- and AKS_SILVER.SLV_DIM_STORE (fallback name / state / status); RDC removed on user request.
-- 9-Dec-2026 (user: "many descr column which i did not ask for, keep it like this"): only the user's columns, in the user's
-- order: MONTH YEAR ST_CD STORE_NAME STATE STATUS SEG DIV SUB_DIV MAJ_CAT SSN BOOKFOLD_STATUS MTD_SALE_Q BGT_SALE_Q
-- LYSP_SALE_Q BGT_SALE_V LYSP_SALE_V MTD_SALE_V. STATUS = OLD / NEW / UPC (upcoming stores not in the MIS store master: DFS
-- store master STATUS). BOOKFOLD_STATUS = the maj-cat's Product Master BOOK_FOLD_CAT (BOOKFOLD / NO), not the store
-- flag SLV_DIM_STORE.BK_FLD_STATUS (user: "this is wrong" when lunch box / razor showed BOOK-FOLD). MTD = Auto Sale's MTD (Day Ref ACT_SALE, a negative total shown as 0).
-- 9-Dec-2026 (user's Book1.xlsx): + three % columns at the end, as the sheet's formulas, 0 when there is nothing to divide by:
--   MTD_ACH_PCT = MTD_SALE_V / BGT_SALE_V, DIFF_BGT_LYSP_V_PCT = BGT_SALE_V / LYSP_SALE_V - 1, GAP_BGT_LYSP_Q_PCT = BGT_SALE_Q / LYSP_SALE_Q - 1
--   (x 100, 2 decimals, like GAP_V_PCT of AKS_GOLD.VW_GAP_BGT_VS_LYSP). Row-level ratios: totals must be recomputed from the sums.
-- 9-Dec-2026 (user: "the previous ach% used value, now create another column of achievement which uses qty, add a suffix"):
--   MTD_ACH_PCT renamed MTD_ACH_V_PCT (MTD_SALE_V / BGT_SALE_V), + MTD_ACH_Q_PCT = MTD_SALE_Q / BGT_SALE_Q, right after it.
-- 9-Dec-2026 (user: "new columns GAP V, GAP Q ... if q column is below 70 or more than 130 denote as gap, same for v column",
--   reference = the DIFF-(BGT-LYSP)-V / GAP-(BGT-LYSP)-Q columns): GAP_V = 'GAP' when BGT_SALE_V / LYSP_SALE_V is below 70% or
--   above 130% (= DIFF % below -30 or above +30), GAP_Q the same on Q; blank otherwise and where LYSP is 0 (no base to compare).
-- 9-Dec-2026 later (user, with screenshots: "gap q should be gap when q column is less than 70 or more than 130 ... gap v is GAP
--   when V column is less than 70 or more than 130 ... rest N"): the rule reads the shown % itself - GAP_V from DIFF-(BGT-LYSP)-V,
--   GAP_Q from GAP-(BGT-LYSP)-Q - 'GAP' below 70 or above 130, 'N' otherwise (LYSP 0 shows 0% there, so it is GAP).
-- 10-Dec-2026 (user: "denote when its less than 70%, or more than 130% rather than just gap ... >130%, <70%, >80 and <=130%"):
--   GAP_V / GAP_Q say which side - '<70%', '>130%', or '70-130%' for 70 to 130 (both ends in; the user's ">80" read as 70).
-- Safe to re-run (run as DATA_PLATFORM_ADMIN / ACCOUNTADMIN).

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT
  COMMENT = 'V2Pulse Planning monthly sale report: MTD (Auto Sale, Day Ref ACT) / BGT (Month Plan Live WITH STR FINAL) / LYSP sale, store x maj-cat x month, maj-cats of the Product Master only'
AS
WITH sm AS (SELECT TRIM(ST_CD) AS K, STATE, ST_NM, OLD_NEW FROM V2RETAIL.SILVER.VW_MIS_STORE_MASTER
            QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1),
     ds AS (SELECT TRIM(ST_CD) AS K, ST_NM, STATE, STATUS FROM V2RETAIL.AKS_SILVER.SLV_DIM_STORE
            QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1),
     pm AS (SELECT TRIM(MAJ_CAT) AS MAJ_CAT, SEG, DIV, SUB_DIV, SSN, BOOK_FOLD_CAT FROM V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT
            WHERE MAJ_CAT IS NOT NULL QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(MAJ_CAT) ORDER BY UPDATED_AT DESC NULLS LAST) = 1),
     bg AS (SELECT TO_DATE(MONTH_YEAR, 'Mon-YYYY') AS MONTH_DATE, TRIM(ST_CD) AS ST_CD, ST_NM, TRIM(MAJ_CAT) AS MAJ_CAT,
                   COALESCE(WITH_STR_FINAL_Q, 0) AS BGT_SALE_Q, COALESCE(WITH_STR_FINAL_V, 0) AS BGT_SALE_V,
                   COALESCE(LYSP_SALE_Q, 0) AS LYSP_SALE_Q, COALESCE(LYSP_SALE_V, 0) AS LYSP_SALE_V
              FROM V2RETAIL.AKS_GOLD.GLD_MONTH_PLAN_APPROVED),
     rng AS (SELECT MIN(MONTH_DATE) AS D0, LEAST(DATEADD(day, -1, CURRENT_DATE()), LAST_DAY(MAX(MONTH_DATE))) AS D1 FROM bg),
     act AS (SELECT DATE_TRUNC('month', d.CAL_DATE) AS MONTH_DATE, TRIM(d.ST_CD) AS ST_CD, TRIM(d.MAJ_CAT) AS MAJ_CAT,
                    GREATEST(SUM(d.ACT_SALE_Q), 0) AS MTD_SALE_Q, GREATEST(SUM(d.ACT_SALE_V), 0) AS MTD_SALE_V
               FROM V2RETAIL.AKS_SILVER.SLV_FCT_DAY_REF d, rng
              WHERE d.CAL_DATE BETWEEN rng.D0 AND rng.D1
              GROUP BY 1, 2, 3)
SELECT MONTHNAME(b.MONTH_DATE) AS MONTH, YEAR(b.MONTH_DATE) AS YEAR,
       b.ST_CD, COALESCE(b.ST_NM, sm.ST_NM, ds.ST_NM) AS STORE_NAME,
       COALESCE(sm.STATE, ds.STATE) AS STATE, COALESCE(sm.OLD_NEW, ds.STATUS) AS STATUS,
       pm.SEG, pm.DIV, pm.SUB_DIV, b.MAJ_CAT, pm.SSN, COALESCE(pm.BOOK_FOLD_CAT, 'NO') AS BOOKFOLD_STATUS,
       COALESCE(a.MTD_SALE_Q, 0) AS MTD_SALE_Q, b.BGT_SALE_Q, b.LYSP_SALE_Q,
       b.BGT_SALE_V, b.LYSP_SALE_V, COALESCE(a.MTD_SALE_V, 0) AS MTD_SALE_V,
       ROUND(COALESCE(COALESCE(a.MTD_SALE_V, 0) / NULLIF(b.BGT_SALE_V, 0), 0) * 100, 2) AS MTD_ACH_V_PCT,
       ROUND(COALESCE(COALESCE(a.MTD_SALE_Q, 0) / NULLIF(b.BGT_SALE_Q, 0), 0) * 100, 2) AS MTD_ACH_Q_PCT,
       ROUND(COALESCE(b.BGT_SALE_V / NULLIF(b.LYSP_SALE_V, 0) - 1, 0) * 100, 2) AS DIFF_BGT_LYSP_V_PCT,
       ROUND(COALESCE(b.BGT_SALE_Q / NULLIF(b.LYSP_SALE_Q, 0) - 1, 0) * 100, 2) AS GAP_BGT_LYSP_Q_PCT,
       CASE WHEN DIFF_BGT_LYSP_V_PCT < 70 THEN '<70%' WHEN DIFF_BGT_LYSP_V_PCT > 130 THEN '>130%' ELSE '70-130%' END AS GAP_V,
       CASE WHEN GAP_BGT_LYSP_Q_PCT < 70 THEN '<70%' WHEN GAP_BGT_LYSP_Q_PCT > 130 THEN '>130%' ELSE '70-130%' END AS GAP_Q
  FROM bg b
  JOIN pm ON pm.MAJ_CAT = b.MAJ_CAT
  LEFT JOIN act a ON a.MONTH_DATE = b.MONTH_DATE AND a.ST_CD = b.ST_CD AND a.MAJ_CAT = b.MAJ_CAT
  LEFT JOIN sm ON sm.K = b.ST_CD
  LEFT JOIN ds ON ds.K = b.ST_CD;

-- same owner / readers as the other V_PLN_* views
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT TO ROLE PULSE_SVC_ROLE;
