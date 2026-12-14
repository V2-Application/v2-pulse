-- V2Pulse B&M (SOURCING) > PO RAISING (11-Dec-2026, user: "add new report V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V here as we have
-- developed planning folder reports"): the MIS VAR-PO report "pr-po-mj-rpt-v" (published daily by the app as
-- SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V) as a Planning explorer. One row per SEG x DIV x SUB_DIV x MAJ_CAT x delivery month
-- (BAND CM .. CM+11). Read by pulse/modules/mis_pln_explorers.py report "pln-var-po-pr-po-mj".
--
-- 11-Dec-2026 (user: "taking long time to load"): the source view recomputes PR / PO / GRC / OTB from the base tables on every
-- query (~18 s a click), so its rows are copied into a table every 30 min and the report reads the table (< 1 s):
--   V_PLN_VAR_PO_PR_PO_MJ_SRC  the source with plain column names (hyphenated names renamed) + LOADED_AT  (slow, live)
--   PLN_VAR_PO_PR_PO_MJ        the copy                                                                     (fast)
--   V_PLN_VAR_PO_PR_PO_MJ      what the report reads = the copy
--   TASK_PLN_VAR_PO_PR_PO_MJ   INSERT OVERWRITE the copy every 30 min, 07:00-22:30 IST (serverless, XSMALL)
-- Undo the copy: point V_PLN_VAR_PO_PR_PO_MJ back at V_PLN_VAR_PO_PR_PO_MJ_SRC and drop the task and the table.
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_MJ_SRC
  COMMENT = 'V2Pulse B&M PO RAISING: SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V with plain column names - the slow live calc; copied into PULSE.PLN_VAR_PO_PR_PO_MJ every 30 min by TASK_PLN_VAR_PO_PR_PO_MJ'
AS
SELECT SEG, PM_DIV AS DIV, PM_SUB_DIV AS SUB_DIV, MAJ_CAT, BAND, DEL_MONTH,
       IFF(BAND = 'CM', 0, TRY_TO_NUMBER(REPLACE(BAND, 'CM+', ''))) AS BAND_NO,
       "INT-PR-Q" AS INT_PR_Q, "AUTO-PR-Q" AS AUTO_PR_Q,
       "TD-PO-RAISED-QTY" AS TD_PO_RAISED_QTY, "MTD-PO-RAISED-QTY" AS MTD_PO_RAISED_QTY,
       "TD-PO-RAISED-VAL" AS TD_PO_RAISED_VAL, "MTD-PO-RAISED-VAL" AS MTD_PO_RAISED_VAL,
       "DEL-PEND-PO-QTY" AS DEL_PEND_PO_QTY, "DEL-PEND-PO-VAL" AS DEL_PEND_PO_VAL,
       "TOTAL-PO-RAISED-QTY" AS TOTAL_PO_RAISED_QTY, "TOTAL-PO-RAISED-VAL" AS TOTAL_PO_RAISED_VAL,
       "GRC-TD-QTY" AS GRC_TD_QTY, "GRC-MTD-QTY" AS GRC_MTD_QTY, "AUTO-GRC-Q" AS AUTO_GRC_Q, "AUTO-GRC-V" AS AUTO_GRC_V,
       "GRC-TD-VAL" AS GRC_TD_VAL, "GRC-MTD-VAL" AS GRC_MTD_VAL,
       "OTB-Q" AS OTB_Q, "OTB-MAP" AS OTB_MAP, "OTB-VAL" AS OTB_VAL, "OPT-CNT" AS OPT_CNT,
       "AUTO-OTB-Q" AS AUTO_OTB_Q, "AUTO-OTB-VAL" AS AUTO_OTB_VAL, "AUTO-OPT-CNT" AS AUTO_OPT_CNT,
       "DC-SHORT-QTY" AS DC_SHORT_QTY, "DC-SHORT-VAL" AS DC_SHORT_VAL, "DC-SH-OPT-CNT" AS DC_SH_OPT_CNT,
       1 AS N_REC, CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ AS LOADED_AT   -- IST
  FROM V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V;

CREATE TABLE IF NOT EXISTS V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_MJ
  COMMENT = 'V2Pulse B&M PO RAISING report rows (copy of PULSE.V_PLN_VAR_PO_PR_PO_MJ_SRC, refreshed every 30 min by TASK_PLN_VAR_PO_PR_PO_MJ)'
AS SELECT * FROM V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_MJ_SRC;

CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_MJ
  COMMENT = 'V2Pulse B&M PO RAISING: PR vs PO vs GRC vs OTB maj-cat report rows (PULSE.PLN_VAR_PO_PR_PO_MJ, refreshed every 30 min from SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V)'
AS SELECT * FROM V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_MJ;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_MJ TO ROLE PULSE_SVC_ROLE;

CREATE OR REPLACE TASK V2RETAIL.PULSE.TASK_PLN_VAR_PO_PR_PO_MJ
  USER_TASK_MANAGED_INITIAL_WAREHOUSE_SIZE = 'XSMALL'
  SCHEDULE = 'USING CRON 0,30 7-22 * * * Asia/Kolkata'
  COMMENT = 'V2Pulse B&M > PO RAISING report (PR vs PO vs GRC vs OTB MAJ-CAT): refresh PULSE.PLN_VAR_PO_PR_PO_MJ from SILVER.VW_VAR_PO_PR_PO_MJ_RPT_V every 30 min 07:00-22:30 IST'
AS INSERT OVERWRITE INTO V2RETAIL.PULSE.PLN_VAR_PO_PR_PO_MJ SELECT * FROM V2RETAIL.PULSE.V_PLN_VAR_PO_PR_PO_MJ_SRC;
ALTER TASK V2RETAIL.PULSE.TASK_PLN_VAR_PO_PR_PO_MJ RESUME;
