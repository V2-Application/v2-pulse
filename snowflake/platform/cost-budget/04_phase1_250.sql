-- Phase 1 of the $250/day plan (2026-11-24, user approved). Settings only; no app code.
-- Undo:
--   alter warehouse WH_SAP_LOAD set warehouse_size = SMALL max_cluster_count = 1;
--   alter task V2RETAIL.WH_GUARD.TSK_AKS_L_NIGHT suspend; alter task V2RETAIL.WH_GUARD.TSK_AKS_L_DAY suspend;
--   alter warehouse AKS_WH_L set warehouse_size = SMALL;
--   re-run 03_budget_alerts.sql for the old $200 alert.
use role ACCOUNTADMIN;

-- 1. WH_SAP_LOAD: Small -> X-Small (half the hourly rate). A 2nd cluster starts only when queries queue.
--    14-day max query 2,867 s on Small; up to ~2x on X-Small is still under the 7,200 s cap.
alter warehouse WH_SAP_LOAD set warehouse_size = XSMALL max_cluster_count = 2 scaling_policy = STANDARD;

-- 2. AKS_WH_L: X-Small at night (22:00-08:00 IST), Small by day as its policy says.
--    14-day night max 1,892 s on Small.
create or replace task V2RETAIL.WH_GUARD.TSK_AKS_L_NIGHT
  user_task_managed_initial_warehouse_size = 'XSMALL'
  schedule = 'USING CRON 0 22 * * * Asia/Kolkata'
  comment = '$250/day plan phase 1: AKS_WH_L to X-Small for the night (back to Small at 08:00 by TSK_AKS_L_DAY)'
as alter warehouse AKS_WH_L set warehouse_size = XSMALL;

create or replace task V2RETAIL.WH_GUARD.TSK_AKS_L_DAY
  user_task_managed_initial_warehouse_size = 'XSMALL'
  schedule = 'USING CRON 0 5 * * * Asia/Kolkata'   -- 25-Nov: was 08:00
  comment = '$250/day plan phase 1: AKS_WH_L back to Small for the day (policy size)'
as alter warehouse AKS_WH_L set warehouse_size = SMALL;

alter task V2RETAIL.WH_GUARD.TSK_AKS_L_NIGHT resume;
alter task V2RETAIL.WH_GUARD.TSK_AKS_L_DAY resume;

-- 3. Budget: $250/day = ~91 credits at $2.75; ~5 go to non-warehouse services, so warehouses get 86.
update V2RETAIL.PULSE.COST_BUDGET b set DAILY_CREDITS = v.cr, UPDATED_AT = current_timestamp()
  from (select column1 wh, column2 cr from values
        ('WH_SAP_LOAD',25),('V2_WH',20),('AKS_WH_L',15),('COMPUTE_WH',11),('CRM_INGEST_WH',8),
        ('AKS_WH_XS',4),('WH_SAP_ADMIN',1),('SHARED_XS_WH',1.5),('PULSE_WH',0.5)) v
 where b.WAREHOUSE = v.wh;
alter notification integration COST_BUDGET_ALERT set comment = 'Daily Snowflake budget alerts ($250/day target) - PULSE.SP_COST_BUDGET_ALERT';
alter task V2RETAIL.PULSE.TASK_COST_BUDGET_ALERT suspend;
alter task V2RETAIL.PULSE.TASK_COST_BUDGET_ALERT set comment = 'Daily budget alert e-mails ($250/day target); see Projects\\cost-summary\\03_budget_alerts.sql + 04_phase1_250.sql';
alter task V2RETAIL.PULSE.TASK_COST_BUDGET_ALERT resume;
alter resource monitor V2_ACCOUNT_BUDGET set credit_quota = 2580;
