-- LOC._ABSENT TD/MTD GAP REPORT - stored copy for the V2Pulse grid (11-Dec-2026, Pinku).
-- Why: the view V_HR_LOC_ABSENT_GAP recomputes a month of BRONZE.HRMS_ATTENDANCE on every read (4 s .. 2+ min on COMPUTE_WH);
-- the Excel grid sends several reads per screen, so the page sat on "Loading...". The grid and the master now read this
-- table (~800 rows), refreshed by a task. Run AFTER 01_v_hr_loc_absent_gap.sql. Run the whole file once.
-- Undo: drop task V2RETAIL.PULSE.TSK_HR_LOC_ABSENT_GAP; drop table V2RETAIL.PULSE.HR_LOC_ABSENT_GAP;

create or replace table V2RETAIL.PULSE.HR_LOC_ABSENT_GAP as
select * from V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP;

grant select on table V2RETAIL.PULSE.HR_LOC_ABSENT_GAP to role PULSE_SVC_ROLE;

-- refresh 09:30 and 15:30 IST (after the morning / afternoon HRMS syncs); REFRESHED_AT = time of the refresh
create or replace task V2RETAIL.PULSE.TSK_HR_LOC_ABSENT_GAP
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 30 9,15 * * * Asia/Kolkata'
as
  insert overwrite into V2RETAIL.PULSE.HR_LOC_ABSENT_GAP
  select * from V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP;

alter task V2RETAIL.PULSE.TSK_HR_LOC_ABSENT_GAP resume;

-- Check: select count(*), max(REPORT_DATE), max(REFRESHED_AT) from V2RETAIL.PULSE.HR_LOC_ABSENT_GAP;
-- Refresh now by hand:  execute task V2RETAIL.PULSE.TSK_HR_LOC_ABSENT_GAP;
