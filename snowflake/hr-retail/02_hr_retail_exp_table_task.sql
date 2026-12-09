-- HR RETAIL Excel grid (/mis/hr-retail, pulse/modules/mis_hr_retail_explorer.py): a daily copy of V_HR_RETAIL_ONE_LINER, so every
-- click of the grid reads ~600 ready rows instead of recomputing the view (7-14 s). Run as DATA_PLATFORM_ADMIN after
-- 01_v_hr_retail_one_liner.sql. Idempotent: re-running reloads the table and re-creates the task.
use role DATA_PLATFORM_ADMIN;

create table if not exists V2RETAIL.PULSE.HR_RETAIL_EXP
  comment = 'V2Pulse /mis/hr-retail: daily copy of PULSE.V_HR_RETAIL_ONE_LINER (task TSK_HR_RETAIL_DAILY)'
  as select * from V2RETAIL.PULSE.V_HR_RETAIL_ONE_LINER where false;

insert overwrite into V2RETAIL.PULSE.HR_RETAIL_EXP select * from V2RETAIL.PULSE.V_HR_RETAIL_ONE_LINER;

grant select on table V2RETAIL.PULSE.HR_RETAIL_EXP to role PULSE_SVC_ROLE;

-- 07:45 IST: after the HRMS -> Snowflake sync (ends ~07:00); 13:45 IST: picks up the day's HRMS changes
create or replace task V2RETAIL.PULSE.TSK_HR_RETAIL_DAILY
  warehouse = V2_WH
  schedule = 'USING CRON 45 7,13 * * * Asia/Kolkata'
  comment = 'V2Pulse HR RETAIL grid: reloads PULSE.HR_RETAIL_EXP from PULSE.V_HR_RETAIL_ONE_LINER (~10 s).'
  as insert overwrite into V2RETAIL.PULSE.HR_RETAIL_EXP select * from V2RETAIL.PULSE.V_HR_RETAIL_ONE_LINER;
alter task V2RETAIL.PULSE.TSK_HR_RETAIL_DAILY resume;
