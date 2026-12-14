-- LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT (14-Dec-2026, Pinku: the Retail HR Excel
-- "6.1.3-LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT-<date>.xlsb", sheet SEPARATION-PEND, as a V2Pulse report + dashboard
-- in HR > ATTENDANCE).
--
-- V2Pulse: HR > ATTENDANCE > LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT, the MIS Excel grid /mis/hr-gap?rpt=hr-gap-sepage
-- (pulse/modules/mis_hr_gap_explorers.py; folder entry deploy/add_hr_sep_ageing_gap.sql).
--
-- One row per employee separated in HRMS late, 4+ days after their last punch:
--   SEPERATION DATE  the day HR marked the employee inactive in HRMS (HRMS_EMP_ACTIVE_INACTIVE_HIST.CreatedOn, ActionPerformed
--                    'False'). The Excel's DOL is the same date. (HRMS's own LeavingDate is usually a few days earlier.)
--   L.PUNCH DATE     the last day with a valid punch (BRONZE.HRMS_ATTENDANCE, ValidPunchCount > 0)
--   AGEING           SEPERATION DATE - L.PUNCH DATE, in days
--   LOC / DEPT. / SUB.-DEPT. / DESGN. / DOJ  from HRMS_EMP_MASTER and its masters, as the other HR > ATTENDANCE reports
--   LOC TYPE         STORE / DC / HUB / CENTRAL / OFFICE-NEW / OFFICE-OLD (HR_ONE_LINER_LOC_MAP);  OLD/NEW = the store master
--   RCA / ATR / HR REMARKS  blank (typed by HR in the Excel; not in HRMS)
-- Who is in (the Excel's rule, found from its data): employees with a V code, inactive now, separated from the 1st of the previous
-- month (IST) to today, with a last punch and AGEING >= 4. Checked against the Excel of 07-Dec-2026: 1,911 employees from 01-Nov,
-- 1,888 of them in the Excel (99%); the Excel's 1,902 rows from 01-Nov all found, location / dept. / sub-dept. / designation /
-- DOJ equal for 2,126+ of 2,127, last punch for 2,106. The Excel also keeps a few older rows still pending with HR (not in HRMS).
-- Only the columns above are read from HRMS_EMP_MASTER - no personal data (address, bank, ID numbers ...).
--
-- The view reads the whole of BRONZE.HRMS_ATTENDANCE for the last punch, so the grid reads the stored copy
-- PULSE.HR_SEP_AGEING_GAP, refreshed by a task at 09:30 / 15:30 IST (as the other attendance reports).
-- Run as DATA_PLATFORM_ADMIN; run the WHOLE file (Run All).
-- Undo: drop task V2RETAIL.PULSE.TSK_HR_SEP_AGEING_GAP; drop table V2RETAIL.PULSE.HR_SEP_AGEING_GAP;
--       drop view V2RETAIL.PULSE.V_HR_SEP_AGEING_GAP;
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_SEP_AGEING_GAP
  comment = 'V2Pulse: LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT (HR > ATTENDANCE), separation date vs last punch from HRMS. snowflake/hr-attendance/'
as
with p as (select convert_timezone('Asia/Kolkata', current_timestamp())::date as today,
                  dateadd(month, -1, date_trunc(month, convert_timezone('Asia/Kolkata', current_timestamp())::date)) as sep_from),
sep as (select to_varchar("EmpId") eid, max("CreatedOn")::date sep_dt
        from V2RETAIL.BRONZE.HRMS_EMP_ACTIVE_INACTIVE_HIST where "ActionPerformed" = 'False' group by 1),
emp as (select e."Ecode" ec, l."STCode" loc, l."LocationName" loc_nm, e."FULL NAME" emp_nm, d."DepartmentName" dept,
               s1."SubDepartmentName" sub_dept, g."DesignationName" desgn, e."DOJ"::date doj, s.sep_dt
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
        cross join p
        join sep s on s.eid = to_varchar(e."EmployeeId")
        left join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
        left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER d on d."DepartmentId" = e."DepartmentId"
        left join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT s1 on s1."SubDepartmentId" = e."SubDepartmentId1"
        left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = e."DesignationId"
        where not coalesce(e."IsActive", false)                    -- separated (HRMS also sets IsDeleted on them)
          and upper(e."Ecode") like 'V%'
          and s.sep_dt between p.sep_from and p.today),
lp as (select a."ECode" ec, max(a."AttendanceDate") lp
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE a join emp on emp.ec = a."ECode"
       where a."ValidPunchCount" > 0 group by 1)
select p.today - 1 as REPORT_DATE, p.sep_from as SEP_FROM, e.loc as LOC_CD, e.loc_nm as LOC_NM,
  decode(m.LOC_TYPE, 'HO-NEW', 'OFFICE-NEW', 'OLD-HO', 'OFFICE-OLD', null, 'STORE', m.LOC_TYPE) as LOC_TYPE,
  s.OLD_NEW as OLD_NEW,
  e.ec as EMP_CODE, e.emp_nm as EMP_NM, e.doj as DOJ, e.sep_dt as DOL, e.dept as DEPT, e.sub_dept as SUB_DEPT, e.desgn as DESGN,
  'Separated' as EMP_STATUS, e.sep_dt as SEP_DATE, x.lp as L_PUNCH_DATE, datediff(day, x.lp, e.sep_dt) as AGEING,
  case when datediff(day, x.lp, e.sep_dt) <= 7 then '04-07 DAYS' when datediff(day, x.lp, e.sep_dt) <= 15 then '08-15 DAYS'
       when datediff(day, x.lp, e.sep_dt) <= 30 then '16-30 DAYS' when datediff(day, x.lp, e.sep_dt) <= 60 then '31-60 DAYS'
       else '60+ DAYS' end as AGEING_BUCKET,
  null::varchar as RCA, null::varchar as ATR, null::varchar as HR_REMARKS,
  convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as REFRESHED_AT   -- IST
from emp e cross join p
join lp x on x.ec = e.ec
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = e.loc
left join (select ST_CD, max(OLD_NEW) OLD_NEW from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = e.loc
where datediff(day, x.lp, e.sep_dt) >= 4;

grant select on view V2RETAIL.PULSE.V_HR_SEP_AGEING_GAP to role PULSE_SVC_ROLE;

-- stored copy for the grid (~2,000 rows)
create or replace table V2RETAIL.PULSE.HR_SEP_AGEING_GAP as
select * from V2RETAIL.PULSE.V_HR_SEP_AGEING_GAP;

grant select on table V2RETAIL.PULSE.HR_SEP_AGEING_GAP to role PULSE_SVC_ROLE;

-- refresh 09:30 and 15:30 IST (after the morning / afternoon HRMS syncs); REFRESHED_AT = time of the refresh
create or replace task V2RETAIL.PULSE.TSK_HR_SEP_AGEING_GAP
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 30 9,15 * * * Asia/Kolkata'
as
  insert overwrite into V2RETAIL.PULSE.HR_SEP_AGEING_GAP
  select * from V2RETAIL.PULSE.V_HR_SEP_AGEING_GAP;

alter task V2RETAIL.PULSE.TSK_HR_SEP_AGEING_GAP resume;

-- Check: select count(*), count(distinct LOC_CD), avg(AGEING), max(AGEING), min(SEP_DATE), max(SEP_DATE), max(REFRESHED_AT)
--        from V2RETAIL.PULSE.HR_SEP_AGEING_GAP;
-- Refresh now by hand:  execute task V2RETAIL.PULSE.TSK_HR_SEP_AGEING_GAP;
