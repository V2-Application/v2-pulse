-- INVENTORY SUMMARY daily refresh (21-Dec-2026, V64150). Rebuilds the current and the previous month of
-- V2RETAIL.PULSE.INV_STK_SUMMARY_MONTH (inv_stk_summary.sql) at 08:00 IST, after the SAP stock snapshot and MATDOC loads.
-- Statements are separated by @@ (run one at a time). The one-off full load since Apr-2025: CALL V2RETAIL.PULSE.SP_REFRESH_INV_STK_SUMMARY(TRUE).
CREATE OR REPLACE TASK V2RETAIL.PULSE.TASK_INV_STK_SUMMARY WAREHOUSE = COMPUTE_WH SCHEDULE = 'USING CRON 0 8 * * * Asia/Kolkata'
  COMMENT = 'INVENTORY SUMMARY (V2Pulse Inventory > REPORTS > INVENTORY SUMMARY): refresh the current + previous month; SQL in snowflake/warehouse/inventory-summary'
AS
CALL V2RETAIL.PULSE.SP_REFRESH_INV_STK_SUMMARY(FALSE)
@@
ALTER TASK V2RETAIL.PULSE.TASK_INV_STK_SUMMARY RESUME
