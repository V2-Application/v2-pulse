-- BGT vs LYSP SALE GAP - count views (9-Dec-2026)
-- User: "CREATE VIEWs: it SHOULD SHOW THE COUNTS ... ONE FOR SEG (APP, GM), ONE FOR DIVISION, ONE FOR SUB DIV, ONE FOR MAJ CAT ...
--   THE VALUE SHOULD BE COUNTED LIKE THE EXCEL SCREENSHOT" (Excel: CATEGORY | 130%> | 70%< | NA).
-- Source: V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT, one row per month x store x maj-cat. Each view counts those rows per category:
--   *_ABOVE_130 = the % is above 130, *_BELOW_70 = the % is below 70, *_NA = LYSP is 0 but BGT is not (no % to compare).
--   Rows where BGT and LYSP are both 0 are in no count but TOTAL_ROWS (user, 9-Dec-2026: "leave them out").
--   V counts read DIFF-(BGT-LYSP)-V (DIFF_BGT_LYSP_V_PCT); Q counts read GAP-(BGT-LYSP)-Q (GAP_BGT_LYSP_Q_PCT).
-- MONTH and YEAR are kept as columns so a month can be picked; sum over them for all months.
-- Attributes follow the planning screens: SEG; SEG, DIV; SEG, DIV, SUB_DIV; SEG, DIV, SUB_DIV, MAJ_CAT.
-- 10-Dec-2026 (user, on the GAP COUNT SUMMARY panel: "update the NA here as well, should display like we made it in the view ...
--   here and 4 other views too"): NA is replaced by 70-130%, and every count now reads the report view's own labels
--   GAP_V / GAP_Q ('>130%', '<70%', '70-130%'), so the three counts add up to TOTAL_ROWS. Rows with LYSP 0 show 0% there,
--   so they count under <70% (they were NA before).
-- Deploy: the same way as pln_sale_mth_rpt.sql (statements split on ";", as DATA_PLATFORM_ADMIN). Safe to re-run.

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_SEG
  COMMENT = 'BGT vs LYSP SALE GAP counts by SEG: store x maj-cat rows with the % above 130, below 70, or 70-130% (GAP_V / GAP_Q of the report view) - V and Q'
AS
SELECT YEAR, MONTH, SEG,
       COUNT(*) AS TOTAL_ROWS,
       COUNT_IF(GAP_V = '>130%') AS V_ABOVE_130,
       COUNT_IF(GAP_V = '<70%') AS V_BELOW_70,
       COUNT_IF(GAP_V = '70-130%') AS V_70_130,
       COUNT_IF(GAP_V = 'NA') AS V_NA,
       COUNT_IF(GAP_Q = '>130%') AS Q_ABOVE_130,
       COUNT_IF(GAP_Q = '<70%') AS Q_BELOW_70,
       COUNT_IF(GAP_Q = '70-130%') AS Q_70_130,
       COUNT_IF(GAP_Q = 'NA') AS Q_NA
  FROM V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT
 GROUP BY YEAR, MONTH, SEG;
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_SEG TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_SEG TO ROLE PULSE_SVC_ROLE;

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_DIV
  COMMENT = 'BGT vs LYSP SALE GAP counts by SEG, DIV: store x maj-cat rows with the % above 130, below 70, or 70-130% (GAP_V / GAP_Q of the report view) - V and Q'
AS
SELECT YEAR, MONTH, SEG, DIV,
       COUNT(*) AS TOTAL_ROWS,
       COUNT_IF(GAP_V = '>130%') AS V_ABOVE_130,
       COUNT_IF(GAP_V = '<70%') AS V_BELOW_70,
       COUNT_IF(GAP_V = '70-130%') AS V_70_130,
       COUNT_IF(GAP_V = 'NA') AS V_NA,
       COUNT_IF(GAP_Q = '>130%') AS Q_ABOVE_130,
       COUNT_IF(GAP_Q = '<70%') AS Q_BELOW_70,
       COUNT_IF(GAP_Q = '70-130%') AS Q_70_130,
       COUNT_IF(GAP_Q = 'NA') AS Q_NA
  FROM V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT
 GROUP BY YEAR, MONTH, SEG, DIV;
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_DIV TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_DIV TO ROLE PULSE_SVC_ROLE;

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_SUBDIV
  COMMENT = 'BGT vs LYSP SALE GAP counts by SEG, DIV, SUB_DIV: store x maj-cat rows with the % above 130, below 70, or 70-130% (GAP_V / GAP_Q of the report view) - V and Q'
AS
SELECT YEAR, MONTH, SEG, DIV, SUB_DIV,
       COUNT(*) AS TOTAL_ROWS,
       COUNT_IF(GAP_V = '>130%') AS V_ABOVE_130,
       COUNT_IF(GAP_V = '<70%') AS V_BELOW_70,
       COUNT_IF(GAP_V = '70-130%') AS V_70_130,
       COUNT_IF(GAP_V = 'NA') AS V_NA,
       COUNT_IF(GAP_Q = '>130%') AS Q_ABOVE_130,
       COUNT_IF(GAP_Q = '<70%') AS Q_BELOW_70,
       COUNT_IF(GAP_Q = '70-130%') AS Q_70_130,
       COUNT_IF(GAP_Q = 'NA') AS Q_NA
  FROM V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT
 GROUP BY YEAR, MONTH, SEG, DIV, SUB_DIV;
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_SUBDIV TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_SUBDIV TO ROLE PULSE_SVC_ROLE;

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_MAJCAT
  COMMENT = 'BGT vs LYSP SALE GAP counts by SEG, DIV, SUB_DIV, MAJ_CAT: store x maj-cat rows with the % above 130, below 70, or 70-130% (GAP_V / GAP_Q of the report view) - V and Q'
AS
SELECT YEAR, MONTH, SEG, DIV, SUB_DIV, MAJ_CAT,
       COUNT(*) AS TOTAL_ROWS,
       COUNT_IF(GAP_V = '>130%') AS V_ABOVE_130,
       COUNT_IF(GAP_V = '<70%') AS V_BELOW_70,
       COUNT_IF(GAP_V = '70-130%') AS V_70_130,
       COUNT_IF(GAP_V = 'NA') AS V_NA,
       COUNT_IF(GAP_Q = '>130%') AS Q_ABOVE_130,
       COUNT_IF(GAP_Q = '<70%') AS Q_BELOW_70,
       COUNT_IF(GAP_Q = '70-130%') AS Q_70_130,
       COUNT_IF(GAP_Q = 'NA') AS Q_NA
  FROM V2RETAIL.PULSE.V_PLN_SALE_MTH_RPT
 GROUP BY YEAR, MONTH, SEG, DIV, SUB_DIV, MAJ_CAT;
GRANT OWNERSHIP ON VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_MAJCAT TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_SALE_GAP_CNT_MAJCAT TO ROLE PULSE_SVC_ROLE;
