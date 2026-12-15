-- V2Pulse Planning: BGT vs ACTUAL SALE GAP (10-Dec-2026, user: "create bgt vs actual sales report"), built like BGT vs AUTO SALE GAP
-- (PULSE.V_PLN_SALE_AUTO_GAP): store x maj-cat x month, same columns with ACT in place of AUTO, + the gap % and labels.
--   ACT SALE Q / V = Day Ref actual sale (AKS_SILVER.SLV_FCT_DAY_REF ACT_SALE_Q / _V, SAP FP bills, rupees) summed over the month's
--                    days up to the last day with sale (LD = latest CAL_DATE <= today with ACT_SALE_V <> 0; Day Ref also holds
--                    future dates with 0). A negative month total shows as 0, as in V_PLN_SALE_MTH_RPT.
--   BGT SALE Q / V = like for like with ACT: a completed month = the whole month of the approved month plan
--                    (AKS_GOLD.GLD_MONTH_PLAN_APPROVED WITH_STR_FINAL_Q / _V, as the other gap reports); the month of LD = the
--                    day-wise approved plan (AKS_GOLD.GLD_MONTH_PLAN_DAY_WISE_LIVE WITH_STR_FINAL_Q / _V) from the 1st to LD.
--                    (Checked 10-Dec: day-wise month totals = monthly plan for Nov / Dec-26; Oct-26 day-wise differs, so not used for
--                    whole months.)
--   Months: the month plan's months up to the month of LD (Oct-26 .. Dec-26 on 10-Dec). FULL join of BGT and ACT.
--   DIFF_BGT_ACT_V_PCT = ACT_SALE_V / BGT_SALE_V x 100 (15-Dec-2026, was BGT / ACT - 1), GAP_BGT_ACT_Q_PCT the same on Q (2 decimals, 0 where BGT is 0);
--   GAP_V / GAP_Q = '<70%' / '>130%' / '70-130%' on that shown %, exactly as the LYSP / AUTO reports (user's rule).
-- Store / product / STATUS / BOOKFOLD as V_PLN_SALE_MTH_RPT; maj-cats of the Product Master only.
-- Read by pulse/modules/mis_pln_explorers.py report pln-sale-act-gap. Safe to re-run (run as DATA_PLATFORM_ADMIN).

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_SALE_ACT_GAP
  COMMENT = 'V2Pulse Planning BGT vs ACTUAL SALE GAP: BGT (Month Plan Live WITH STR FINAL; current month day-wise till the last sale day) vs ACTUAL sale (Day Ref ACT_SALE), store x maj-cat x month, maj-cats of the Product Master only'
AS
WITH ld AS (SELECT MAX(CAL_DATE) AS LD FROM V2RETAIL.AKS_SILVER.SLV_FCT_DAY_REF
             WHERE CAL_DATE BETWEEN DATEADD(day, -60, CURRENT_DATE()) AND CURRENT_DATE() AND ACT_SALE_V <> 0),
     sm AS (SELECT TRIM(ST_CD) AS K, STATE, ST_NM, OLD_NEW FROM V2RETAIL.SILVER.VW_MIS_STORE_MASTER
            QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1),
     ds AS (SELECT TRIM(ST_CD) AS K, ST_NM, STATE, STATUS FROM V2RETAIL.AKS_SILVER.SLV_DIM_STORE
            QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1),
     pm AS (SELECT TRIM(MAJ_CAT) AS MAJ_CAT, SEG, DIV, SUB_DIV, SSN, BOOK_FOLD_CAT FROM V2RETAIL.AKS_SILVER.SLV_DIM_PRODUCT
            WHERE MAJ_CAT IS NOT NULL QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(MAJ_CAT) ORDER BY UPDATED_AT DESC NULLS LAST) = 1),
     bm AS (SELECT TO_DATE(b.MONTH_YEAR, 'Mon-YYYY') AS MONTH_DATE, TRIM(b.ST_CD) AS ST_CD, MAX(b.ST_NM) AS ST_NM, TRIM(b.MAJ_CAT) AS MAJ_CAT,
                   SUM(COALESCE(b.WITH_STR_FINAL_Q, 0)) AS BGT_SALE_Q, SUM(COALESCE(b.WITH_STR_FINAL_V, 0)) AS BGT_SALE_V
              FROM V2RETAIL.AKS_GOLD.GLD_MONTH_PLAN_APPROVED b, ld
             WHERE TO_DATE(b.MONTH_YEAR, 'Mon-YYYY') < DATE_TRUNC('month', ld.LD) GROUP BY 1, 2, 4),
     bd AS (SELECT DATE_TRUNC('month', d.CAL_DATE) AS MONTH_DATE, TRIM(d.ST_CD) AS ST_CD, MAX(d.ST_NM) AS ST_NM, TRIM(d.MAJ_CAT) AS MAJ_CAT,
                   SUM(COALESCE(d.WITH_STR_FINAL_Q, 0)) AS BGT_SALE_Q, SUM(COALESCE(d.WITH_STR_FINAL_V, 0)) AS BGT_SALE_V
              FROM V2RETAIL.AKS_GOLD.GLD_MONTH_PLAN_DAY_WISE_LIVE d, ld
             WHERE d.CAL_DATE BETWEEN DATE_TRUNC('month', ld.LD) AND ld.LD GROUP BY 1, 2, 4),
     bg AS (SELECT * FROM bm UNION ALL SELECT * FROM bd),
     ac AS (SELECT DATE_TRUNC('month', a.CAL_DATE) AS MONTH_DATE, TRIM(a.ST_CD) AS ST_CD, TRIM(a.MAJ_CAT) AS MAJ_CAT,
                   GREATEST(SUM(a.ACT_SALE_Q), 0) AS ACT_SALE_Q, GREATEST(SUM(a.ACT_SALE_V), 0) AS ACT_SALE_V
              FROM V2RETAIL.AKS_SILVER.SLV_FCT_DAY_REF a, ld
             WHERE a.CAL_DATE BETWEEN (SELECT MIN(MONTH_DATE) FROM bg) AND ld.LD GROUP BY 1, 2, 3),
     x AS (SELECT COALESCE(b.MONTH_DATE, a.MONTH_DATE) AS MONTH_DATE, COALESCE(b.ST_CD, a.ST_CD) AS ST_CD, b.ST_NM,
                  COALESCE(b.MAJ_CAT, a.MAJ_CAT) AS MAJ_CAT,
                  COALESCE(b.BGT_SALE_Q, 0) AS BGT_SALE_Q, COALESCE(a.ACT_SALE_Q, 0) AS ACT_SALE_Q,
                  COALESCE(b.BGT_SALE_V, 0) AS BGT_SALE_V, COALESCE(a.ACT_SALE_V, 0) AS ACT_SALE_V
             FROM bg b FULL JOIN ac a ON a.MONTH_DATE = b.MONTH_DATE AND a.ST_CD = b.ST_CD AND a.MAJ_CAT = b.MAJ_CAT)
SELECT MONTHNAME(x.MONTH_DATE) AS MONTH, YEAR(x.MONTH_DATE) AS YEAR,
       x.ST_CD, COALESCE(x.ST_NM, sm.ST_NM, ds.ST_NM) AS STORE_NAME,
       COALESCE(sm.STATE, ds.STATE) AS STATE, COALESCE(sm.OLD_NEW, ds.STATUS) AS STATUS,
       pm.SEG, pm.DIV, pm.SUB_DIV, x.MAJ_CAT, pm.SSN, COALESCE(pm.BOOK_FOLD_CAT, 'NO') AS BOOKFOLD_STATUS,
       x.BGT_SALE_Q, x.ACT_SALE_Q, x.BGT_SALE_V, x.ACT_SALE_V,
       ROUND(COALESCE(x.ACT_SALE_V / NULLIF(x.BGT_SALE_V, 0), 0) * 100, 2) AS DIFF_BGT_ACT_V_PCT,
       ROUND(COALESCE(x.ACT_SALE_Q / NULLIF(x.BGT_SALE_Q, 0), 0) * 100, 2) AS GAP_BGT_ACT_Q_PCT,
       CASE WHEN DIFF_BGT_ACT_V_PCT < 70 THEN '<70%' WHEN DIFF_BGT_ACT_V_PCT > 130 THEN '>130%' ELSE '70-130%' END AS GAP_V,
       CASE WHEN GAP_BGT_ACT_Q_PCT < 70 THEN '<70%' WHEN GAP_BGT_ACT_Q_PCT > 130 THEN '>130%' ELSE '70-130%' END AS GAP_Q
  FROM x
  JOIN pm ON pm.MAJ_CAT = x.MAJ_CAT
  LEFT JOIN sm ON sm.K = x.ST_CD
  LEFT JOIN ds ON ds.K = x.ST_CD;

GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_SALE_ACT_GAP TO ROLE PULSE_SVC_ROLE;

SELECT YEAR, MONTH, COUNT(*) N, COUNT(DISTINCT ST_CD) ST, ROUND(SUM(BGT_SALE_V)/1e5,1) BGT_V_L, ROUND(SUM(ACT_SALE_V)/1e5,1) ACT_V_L,
       ROUND(SUM(BGT_SALE_Q)) BGT_Q, ROUND(SUM(ACT_SALE_Q)) ACT_Q, SUM(IFF(STATE IS NULL,1,0)) NO_STATE,
       SUM(IFF(GAP_V='<70%',1,0)) V_LT70, SUM(IFF(GAP_V='70-130%',1,0)) V_MID, SUM(IFF(GAP_V='>130%',1,0)) V_GT130
  FROM V2RETAIL.PULSE.V_PLN_SALE_ACT_GAP GROUP BY 1, 2 ORDER BY 1, MIN(TO_DATE(MONTH, 'MON'))
