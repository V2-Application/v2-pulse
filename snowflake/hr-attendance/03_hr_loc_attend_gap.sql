-- LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT (11-Dec-2026, Pinku: the Retail HR Excel
-- "LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT-<date>.xlsb", sheet LOC. WISE, as a V2Pulse report in HR > ATTENDANCE).
-- One row per location: active employees vs employees who attended on the report date.
--
-- V2Pulse: HR > ATTENDANCE > LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT - master hr-loc-attend-gap shown as the Excel grid
-- hr-gap-attend (pulse/modules/mis_hr_gap_explorers.py; folder entry deploy/add_hr_loc_attend_gap.sql).
--
--   REPORT DATE   current_date - 1 (as the ABSENT / MIS PUNCH reports beside it)
--   ACT EMP.      active HRMS employees (IsActive, not deleted) whose location is the row's location
--   ACT ATTEND.   those employees whose HRMS status on REPORT DATE is Present, MIS, Half Day Absent or Quarter Day Absent
--                 (attendance location). Checked against the Excel of 08-Dec-2026: total 12,356 vs the Excel's 12,361;
--                 punches (ValidPunchCount > 0) gave 12,523 and Present alone 11,757, so this is the Excel's rule.
--   DIFF.         ACT EMP. - ACT ATTEND. (the Excel's =E-F)
--   RCA / ATR / HR REMARKS  blank (typed by HR in the Excel)
--
-- The view recomputes HRMS attendance on every read, so V2Pulse reads the stored copy HR_LOC_ATTEND_GAP, refreshed by
-- a task at 09:30 and 15:30 IST. Run as DATA_PLATFORM_ADMIN, the whole file once. Idempotent.
-- Undo: drop task V2RETAIL.PULSE.TSK_HR_LOC_ATTEND_GAP; drop table V2RETAIL.PULSE.HR_LOC_ATTEND_GAP;
--       drop view V2RETAIL.PULSE.V_HR_LOC_ATTEND_GAP;
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_LOC_ATTEND_GAP
  comment = 'V2Pulse: LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT (HR > ATTENDANCE), location-wise active employees vs attended TD from HRMS. snowflake/hr-attendance/'
as
with p as (select current_date - 1 as rd),
emp as (select e."Ecode" ec, l."STCode" loc, l."LocationName" loc_nm
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
        where e."IsActive" and not coalesce(e."IsDeleted", false)),
att as (select a."STCode" loc, count(*) att
        from V2RETAIL.BRONZE.HRMS_ATTENDANCE a cross join p
        join (select distinct ec from emp) e on e.ec = a."ECode"
        where a."AttendanceDate" = p.rd and a."Status" in ('Present', 'MIS', 'Half Day Absent', 'Quarter Day Absent')
        group by 1),
loc as (select loc, max(loc_nm) loc_nm, count(*) act from emp group by 1)
select p.rd as REPORT_DATE, l.loc as LOC_CD, l.loc_nm as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and l.loc in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(l.loc_nm) like '%CENTRAL%' then 'Central'
       when upper(l.loc_nm) like '%HUB%' or upper(l.loc_nm) like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as LOC_STATUS,
  l.act as ACT_EMP, coalesce(x.att, 0) as ACT_ATTEND, l.act - coalesce(x.att, 0) as DIFF,
  null::varchar as RCA, null::varchar as ATR, null::varchar as HR_REMARKS,
  convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as REFRESHED_AT   -- IST
from loc l cross join p
left join att x on x.loc = l.loc
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = l.loc
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = l.loc;

grant select on view V2RETAIL.PULSE.V_HR_LOC_ATTEND_GAP to role PULSE_SVC_ROLE;

create or replace table V2RETAIL.PULSE.HR_LOC_ATTEND_GAP as
select * from V2RETAIL.PULSE.V_HR_LOC_ATTEND_GAP;

grant select on table V2RETAIL.PULSE.HR_LOC_ATTEND_GAP to role PULSE_SVC_ROLE;

create or replace task V2RETAIL.PULSE.TSK_HR_LOC_ATTEND_GAP
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 30 9,15 * * * Asia/Kolkata'
as
  insert overwrite into V2RETAIL.PULSE.HR_LOC_ATTEND_GAP
  select * from V2RETAIL.PULSE.V_HR_LOC_ATTEND_GAP;

alter task V2RETAIL.PULSE.TSK_HR_LOC_ATTEND_GAP resume;

-- Check: select count(*), sum(ACT_EMP), sum(ACT_ATTEND), max(REPORT_DATE), max(REFRESHED_AT) from V2RETAIL.PULSE.HR_LOC_ATTEND_GAP;
-- Refresh now by hand:  execute task V2RETAIL.PULSE.TSK_HR_LOC_ATTEND_GAP;
