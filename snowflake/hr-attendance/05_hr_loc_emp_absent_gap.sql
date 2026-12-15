-- LOC_EMP._TD/MTD ABSENT GAP REPORT - employee-wise absent TD / MTD (11-Dec-2026, Pinku: the Retail HR Excel
-- "LOC_EMP._TD-MTD ABSENT GAP REPORT-<date>.xlsb", sheet EMP.-WISE, as a V2Pulse report in HR > ATTENDANCE).
--
-- V2Pulse: HR > ATTENDANCE > LOC_EMP._TD/MTD ABSENT GAP REPORT, the MIS Excel grid /mis/hr-gap?rpt=hr-gap-empabs
-- (pulse/modules/mis_hr_gap_explorers.py; folder entry deploy/add_hr_loc_emp_absent_gap.sql). The employee view of
-- LOC._ABSENT TD/MTD GAP REPORT (01_v_hr_loc_absent_gap.sql): same report date, same month start, same LOC TYPE / STATUS.
--
-- One row per active HRMS employee (IsActive, not deleted) with at least one 'Absent' day in the attendance month:
--   LOC CD / NM   the employee's location (HRMS_LOCATION_MASTER)
--   EMP NM        FULL NAME;  DEPT. = DepartmentName;  SUB.-DEPT. = SubDepartmentId1's name;  DESGN. = DesignationName;  DOJ
--   TD            'Absent' on REPORT DATE (current_date - 1 in the Snowflake session's clock, as the location report)
--   MTD           'Absent' days from the 26th that starts the attendance month to REPORT DATE
--   ATR / HR REMARKS  blank (typed by HR in the Excel)
-- Left out, as in the Excel: the location ID logins (Ecode = the location code, e.g. U139, HY05 - 709 of them on 08-Dec).
-- Checked against the Excel of 08-Dec-2026 (report date set to 08-Dec): name / dept / sub-dept / designation / DOJ equal for
-- 13,098+ of 13,104 employees, TD equal for 12,985 of 13,002, MTD for 12,021 (attendance regularised in HRMS since); the
-- Excel misses the joiners of 30-Nov (its employee list was older).
-- Only the columns above are read from HRMS_EMP_MASTER - no personal data (address, bank, ID numbers ...).
--
-- The view recomputes a month of BRONZE.HRMS_ATTENDANCE, so the grid reads the stored copy PULSE.HR_LOC_EMP_ABSENT_GAP,
-- refreshed by a task at 09:30 / 15:30 IST (as HR_LOC_ABSENT_GAP). Run as DATA_PLATFORM_ADMIN; run the WHOLE file (Run All).
-- Undo: drop task V2RETAIL.PULSE.TSK_HR_LOC_EMP_ABSENT_GAP; drop table V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP;
--       drop view V2RETAIL.PULSE.V_HR_LOC_EMP_ABSENT_GAP;
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_LOC_EMP_ABSENT_GAP
  comment = 'V2Pulse: LOC_EMP._TD/MTD ABSENT GAP REPORT (HR > ATTENDANCE), employee-wise absent TD / MTD from HRMS. snowflake/hr-attendance/'
as
with p as (select current_date - 1 as rd,
                  iff(day(current_date - 1) >= 26, date_from_parts(year(current_date - 1), month(current_date - 1), 26),
                      dateadd(month, -1, date_from_parts(year(current_date - 1), month(current_date - 1), 26))) as ms),
emp as (select e."Ecode" ec, l."STCode" loc, l."LocationName" loc_nm, e."FULL NAME" emp_nm, d."DepartmentName" dept,
               s1."SubDepartmentName" sub_dept, g."DesignationName" desgn, e."DOJ" doj
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
        join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
        left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER d on d."DepartmentId" = e."DepartmentId"
        left join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT s1 on s1."SubDepartmentId" = e."SubDepartmentId1"
        left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = e."DesignationId"
        where e."IsActive" and not coalesce(e."IsDeleted", false)
          and upper(trim(e."Ecode")) <> upper(trim(l."STCode"))),          -- location ID logins
ab as (select a."ECode" ec, count_if(a."AttendanceDate" = p.rd) td, count(*) mtd
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE a cross join p
       where a."Status" = 'Absent' and a."AttendanceDate" between p.ms and p.rd group by 1)
select p.rd as REPORT_DATE, p.ms as MTD_FROM, e.loc as LOC_CD, e.loc_nm as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and e.loc in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(e.loc_nm) like '%CENTRAL%' then 'Central'
       when upper(e.loc_nm) like '%HUB%' or upper(e.loc_nm) like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as ST_STATUS,
  e.ec as EMP_CODE, e.emp_nm as EMP_NM, e.dept as DEPT, e.sub_dept as SUB_DEPT, e.desgn as DESGN, e.doj as DOJ,
  x.td as TD, x.mtd as MTD,
  null::varchar as ATR, null::varchar as HR_REMARKS,
  convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as REFRESHED_AT   -- IST
from emp e cross join p
join ab x on x.ec = e.ec
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = e.loc
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = e.loc;

grant select on view V2RETAIL.PULSE.V_HR_LOC_EMP_ABSENT_GAP to role PULSE_SVC_ROLE;

-- stored copy for the grid (~14,000 rows)
create or replace table V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP as
select * from V2RETAIL.PULSE.V_HR_LOC_EMP_ABSENT_GAP;

grant select on table V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP to role PULSE_SVC_ROLE;

-- refresh 09:30 and 15:30 IST (after the morning / afternoon HRMS syncs); REFRESHED_AT = time of the refresh
create or replace task V2RETAIL.PULSE.TSK_HR_LOC_EMP_ABSENT_GAP
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 30 9,15 * * * Asia/Kolkata'
as
  insert overwrite into V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP
  select * from V2RETAIL.PULSE.V_HR_LOC_EMP_ABSENT_GAP;

alter task V2RETAIL.PULSE.TSK_HR_LOC_EMP_ABSENT_GAP resume;

-- Check: select count(*), count(distinct LOC_CD), sum(TD), sum(MTD), max(REPORT_DATE), max(REFRESHED_AT)
--        from V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP;
-- Refresh now by hand:  execute task V2RETAIL.PULSE.TSK_HR_LOC_EMP_ABSENT_GAP;
