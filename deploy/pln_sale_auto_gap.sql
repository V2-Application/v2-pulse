-- V2Pulse Planning: BGT vs AUTO SALE GAP (10-Dec-2026, user: "use the auto sale v and auto sale q columns from this [Auto Sale
-- Live (Ajay)] to create a similar report to bgt vs lysp", columns: MONTH YEAR ST_CD ST_NAME STATE STATUS SEGMENT DIVISION
-- SUB DIVISION MAJOR CATEGORY SSN BOOKFOLD BGT SALE Q AUTO SALE Q BGT SALE V AUTO SALE V).
-- Grain: store x maj-cat x month, the months of the approved Auto Sale Live (Ajay) runs (AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE;
-- a month nobody approved is not there). Built like PULSE.V_PLN_SALE_MTH_RPT (BGT vs LYSP SALE GAP):
--   BGT SALE Q / V  = WITH_STR_FINAL_Q / _V of the approved month plan AKS_GOLD.GLD_MONTH_PLAN_APPROVED (V in rupees)
--   AUTO SALE Q / V = SALE_Q_RXL_CAP / SALE_V_RXL_CAP of Auto Sale Live (Ajay) = the screen's AUTO-SALE QTY (TTL) /
--                     AUTO-SALE VAL (TTL) (L). SALE_V_RXL_CAP is stored in LAKHS: x 100000 here, so both V are in rupees.
--   (not FINAL_Q / FINAL_V - the older calculation)
-- FULL join of the two on month x store x maj-cat, so a row in only one of them still shows (the other side 0).
-- Product hierarchy / store / STATUS / BOOKFOLD_STATUS exactly as V_PLN_SALE_MTH_RPT; maj-cats of the Product Master only.
-- 10-Dec-2026 (user: "add gap % and <70% / >130% columns like lysp difference columns as well"): exactly as V_PLN_SALE_MTH_RPT,
--   AUTO in place of LYSP: DIFF_BGT_AUTO_V_PCT = (BGT_SALE_V / AUTO_SALE_V - 1) x 100, GAP_BGT_AUTO_Q_PCT the same on Q (2 decimals,
--   0 where AUTO is 0); GAP_V / GAP_Q = '<70%' / '>130%' / '70-130%' on that shown % (70 and 130 included in the middle band).
-- Read by pulse/modules/mis_pln_explorers.py report pln-sale-auto-gap. Safe to re-run (run as DATA_PLATFORM_ADMIN).

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_SALE_AUTO_GAP
  COMMENT = 'V2Pulse Planning BGT vs AUTO SALE GAP: BGT (Month Plan Live WITH STR FINAL) vs AUTO SALE (Auto Sale Live (Ajay) SALE_Q/V_RXL_CAP, V lakhs x 1e5 = rupees), store x maj-cat x month, approved auto sale months, maj-cats of the Product Master only'
AS
WITH sm AS (SELECT TRIM(ST_CD) AS K, STATE, ST_NM, OLD_NEW FROM V2RETAIL.SILVER.VW_MIS_STORE_MASTER
            QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1),
     ds AS (SELECT TRIM(ST_CD) AS K, ST_NM, STATE, STATUS FROM V2RETAIL.AKS_SILVER.SLV_DIM_STORE
            QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1),
     pm AS (SELECT TRIM(MAJ_CAT) AS MAJ_CAT, SEG, DIV, SUB_DIV, SSN, BOOK_FOLD_CAT FROM V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT
            WHERE MAJ_CAT IS NOT NULL QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(MAJ_CAT) ORDER BY UPDATED_AT DESC NULLS LAST) = 1),
     au AS (SELECT TO_DATE(MONTH_YEAR, 'MON-YYYY') AS MONTH_DATE, TRIM(ST_CD) AS ST_CD, MAX(ST_NM) AS ST_NM, TRIM(MAJ_CAT) AS MAJ_CAT,
                   SUM(COALESCE(SALE_Q_RXL_CAP, 0)) AS AUTO_SALE_Q, SUM(COALESCE(SALE_V_RXL_CAP, 0)) * 100000 AS AUTO_SALE_V
              FROM V2RETAIL.AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE GROUP BY 1, 2, 4),
     bg AS (SELECT TO_DATE(MONTH_YEAR, 'Mon-YYYY') AS MONTH_DATE, TRIM(ST_CD) AS ST_CD, MAX(ST_NM) AS ST_NM, TRIM(MAJ_CAT) AS MAJ_CAT,
                   SUM(COALESCE(WITH_STR_FINAL_Q, 0)) AS BGT_SALE_Q, SUM(COALESCE(WITH_STR_FINAL_V, 0)) AS BGT_SALE_V
              FROM V2RETAIL.AKS_GOLD.GLD_MONTH_PLAN_APPROVED
             WHERE TO_DATE(MONTH_YEAR, 'Mon-YYYY') IN (SELECT MONTH_DATE FROM au) GROUP BY 1, 2, 4),
     x AS (SELECT COALESCE(b.MONTH_DATE, a.MONTH_DATE) AS MONTH_DATE, COALESCE(b.ST_CD, a.ST_CD) AS ST_CD,
                  COALESCE(b.ST_NM, a.ST_NM) AS ST_NM, COALESCE(b.MAJ_CAT, a.MAJ_CAT) AS MAJ_CAT,
                  COALESCE(b.BGT_SALE_Q, 0) AS BGT_SALE_Q, COALESCE(a.AUTO_SALE_Q, 0) AS AUTO_SALE_Q,
                  COALESCE(b.BGT_SALE_V, 0) AS BGT_SALE_V, COALESCE(a.AUTO_SALE_V, 0) AS AUTO_SALE_V
             FROM bg b FULL JOIN au a ON a.MONTH_DATE = b.MONTH_DATE AND a.ST_CD = b.ST_CD AND a.MAJ_CAT = b.MAJ_CAT)
SELECT MONTHNAME(x.MONTH_DATE) AS MONTH, YEAR(x.MONTH_DATE) AS YEAR,
       x.ST_CD, COALESCE(x.ST_NM, sm.ST_NM, ds.ST_NM) AS STORE_NAME,
       COALESCE(sm.STATE, ds.STATE) AS STATE, COALESCE(sm.OLD_NEW, ds.STATUS) AS STATUS,
       pm.SEG, pm.DIV, pm.SUB_DIV, x.MAJ_CAT, pm.SSN, COALESCE(pm.BOOK_FOLD_CAT, 'NO') AS BOOKFOLD_STATUS,
       x.BGT_SALE_Q, x.AUTO_SALE_Q, x.BGT_SALE_V, x.AUTO_SALE_V,
       ROUND(COALESCE(x.BGT_SALE_V / NULLIF(x.AUTO_SALE_V, 0) - 1, 0) * 100, 2) AS DIFF_BGT_AUTO_V_PCT,
       ROUND(COALESCE(x.BGT_SALE_Q / NULLIF(x.AUTO_SALE_Q, 0) - 1, 0) * 100, 2) AS GAP_BGT_AUTO_Q_PCT,
       CASE WHEN DIFF_BGT_AUTO_V_PCT < 70 THEN '<70%' WHEN DIFF_BGT_AUTO_V_PCT > 130 THEN '>130%' ELSE '70-130%' END AS GAP_V,
       CASE WHEN GAP_BGT_AUTO_Q_PCT < 70 THEN '<70%' WHEN GAP_BGT_AUTO_Q_PCT > 130 THEN '>130%' ELSE '70-130%' END AS GAP_Q
  FROM x
  JOIN pm ON pm.MAJ_CAT = x.MAJ_CAT
  LEFT JOIN sm ON sm.K = x.ST_CD
  LEFT JOIN ds ON ds.K = x.ST_CD;

GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_SALE_AUTO_GAP TO ROLE PULSE_SVC_ROLE;

SELECT YEAR, MONTH, COUNT(*) N, COUNT(DISTINCT ST_CD) ST, ROUND(SUM(BGT_SALE_V)/1e5,1) BGT_V_L, ROUND(SUM(AUTO_SALE_V)/1e5,1) AUTO_V_L,
       ROUND(SUM(BGT_SALE_Q)) BGT_Q, ROUND(SUM(AUTO_SALE_Q)) AUTO_Q, SUM(IFF(STATE IS NULL,1,0)) NO_STATE,
       SUM(IFF(GAP_V='<70%',1,0)) V_LT70, SUM(IFF(GAP_V='70-130%',1,0)) V_MID, SUM(IFF(GAP_V='>130%',1,0)) V_GT130,
       SUM(IFF(GAP_Q='<70%',1,0)) Q_LT70, SUM(IFF(GAP_Q='70-130%',1,0)) Q_MID, SUM(IFF(GAP_Q='>130%',1,0)) Q_GT130
  FROM V2RETAIL.PULSE.V_PLN_SALE_AUTO_GAP GROUP BY 1, 2 ORDER BY 1, MIN(TO_DATE(MONTH, 'MON'))
