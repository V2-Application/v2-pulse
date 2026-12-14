-- HR > ATTENDANCE gap reports: align V2 PULSE with V2 Parivar (14-Dec-2026, Pinku). Source: the HR team's sheet
-- "DIFF BETWEEN V2 PARIVAR VS V2 PLUS OF GAP REPORT -11-DEC UPDATED SHEETS".
--
-- 1. ONE-DAY DELAY - every gap report shows yesterday in INDIA time. The views used current_date - 1 in the Snowflake
--    session clock (America/Los_Angeles): before 13:30 IST that is the day before yesterday, so the 09:30 IST refresh showed
--    D-2 and the reports disagreed with V2 Parivar (D-1). Now: convert_timezone('Asia/Kolkata', current_timestamp())::date - 1.
--    Checked with HRMS for 10-Dec: LOC._MIS PUNCH DH24 TD 36 / MTD 417, DW01 8 / 81 = V2 Parivar exactly. The HB05
--    "absconding in PULSE, not in V2 Parivar" employee (V46250, last punch 04-Dec) is 6 days on 10-Dec (not absconding),
--    7 days on 11-Dec - the same date difference.
-- 2. DC / HUB DRIVERS AND HELPERS (designation DRIVER, HELPER, DRIVER HELPER at DH24 / DW01 / hub locations) and the
--    AQUATICA location VWW01 are left out of the Miss-Punch, Absent and Absconding reports: new view V_HR_GAP_EXCL_EMP,
--    used by every one of those views (employees and the ACT EMP. counts).
-- 3. ABSENT - an absent day counts only from the employee's DOJ: HRMS writes 'Absent' rows for days before joining
--    (DH24 MTD 4,688 -> 3,516 vs V2 Parivar 3,521).
--
-- Views changed (same columns as before, grants kept with COPY GRANTS):
--   V_HR_LOC_ABSENT_GAP, V_HR_LOC_EMP_ABSENT_GAP          1 + 2 + 3   (then the stored tables are refreshed)
--   V_HR_LOC_MIS_PUNCH_GAP, V_HR_LOC_EMP_MIS_PUNCH_GAP    1 + 2
--   V_HR_LOC_EMP_ABSCONDING_GAP                           1 + 2
--   V_HR_ABSCONDING_EMP / _LOC / _DASH                    2           (their date is the last HRMS attendance day)
--   V_HR_LOC_ATTEND_GAP, V_HR_LOC_EMP_REGULARIZATION_GAP  1           (then HR_LOC_ATTEND_GAP is refreshed)
-- Run as DATA_PLATFORM_ADMIN; run the WHOLE file (Run All). Undo: re-run the previous definitions (git history of
-- snowflake/hr-attendance/01, 03, 05; the Miss-Punch / Absconding / Regularization DDL before this file is quoted in the PR).
use role DATA_PLATFORM_ADMIN;

-- ── 2. employees left out of the Miss-Punch / Absent / Absconding reports ──
create or replace view V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP copy grants
  comment = 'V2Pulse HR attendance gap reports: employees left out of Miss-Punch / Absent / Absconding (HR 11-Dec-2026): DC / Hub drivers and helpers, and the Aquatica location VWW01. snowflake/hr-attendance/06'
as
select e."Ecode" as EMP_CODE, l."STCode" as LOC_CD, g."DesignationName" as DESGN,
  iff(l."STCode" = 'VWW01', 'AQUATICA (VWW01)', 'DC / HUB DRIVER-HELPER') as REASON
from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
left join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = e."DesignationId"
where e."Ecode" is not null
  and (l."STCode" = 'VWW01'
       or (upper(trim(g."DesignationName")) in ('DRIVER', 'HELPER', 'DRIVER HELPER')
           and (l."STCode" in ('DH24', 'DW01') or upper(l."LocationName") like '%HUB%' or upper(l."LocationName") like '%DC%')));

grant select on view V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP to role PULSE_SVC_ROLE;

-- ── LOC._ABSENT TD/MTD GAP REPORT (1 + 2 + 3) ──
create or replace view V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP copy grants
  comment = 'V2Pulse: LOC._ABSENT TD/MTD GAP REPORT (HR > ATTENDANCE), location-wise absent TD / MTD from HRMS. Yesterday in IST; without DC/Hub drivers-helpers and VWW01; absent days from DOJ. snowflake/hr-attendance/'
as
with p as (select convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 as rd),
p2 as (select rd, iff(day(rd) >= 26, date_from_parts(year(rd), month(rd), 26),
                      dateadd(month, -1, date_from_parts(year(rd), month(rd), 26))) as ms from p),
emp as (select e."Ecode" ec, l."STCode" loc, l."LocationName" loc_nm, e."DOJ" doj
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
        where e."IsActive" and not coalesce(e."IsDeleted", false)
          and not exists (select 1 from V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP x where x.EMP_CODE = e."Ecode")),
ab as (select a."STCode" loc, count_if(a."AttendanceDate" = p2.rd) td, count(*) mtd
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE a cross join p2
       join (select ec, max(doj) doj from emp group by 1) e on e.ec = a."ECode"
       where a."Status" = 'Absent' and a."AttendanceDate" between p2.ms and p2.rd
         and a."AttendanceDate" >= coalesce(e.doj, '1900-01-01'::date)
       group by 1),
loc as (select loc, max(loc_nm) loc_nm, count(*) act from emp where loc <> 'VWW01' group by 1)
select p2.rd as REPORT_DATE, p2.ms as MTD_FROM, l.loc as LOC_CD, l.loc_nm as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and l.loc in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(l.loc_nm) like '%CENTRAL%' then 'Central'
       when upper(l.loc_nm) like '%HUB%' or upper(l.loc_nm) like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as LOC_STATUS,
  l.act as ACT_EMP, coalesce(x.td, 0) as TD, l.act - coalesce(x.td, 0) as DIFF, coalesce(x.mtd, 0) as MTD,
  round(coalesce(x.td, 0) * 100 / nullif(l.act, 0), 1) as TD_PCT,
  null::varchar as ATR, null::varchar as RCA, null::varchar as HR_REMARKS,
  convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as REFRESHED_AT   -- IST
from loc l cross join p2
left join ab x on x.loc = l.loc
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = l.loc
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = l.loc;

-- ── LOC_EMP._TD/MTD ABSENT GAP REPORT (1 + 2 + 3) ──
create or replace view V2RETAIL.PULSE.V_HR_LOC_EMP_ABSENT_GAP copy grants
  comment = 'V2Pulse: LOC_EMP._TD/MTD ABSENT GAP REPORT (HR > ATTENDANCE), employee-wise absent TD / MTD from HRMS. Yesterday in IST; without DC/Hub drivers-helpers and VWW01; absent days from DOJ. snowflake/hr-attendance/'
as
with p as (select convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 as rd),
p2 as (select rd, iff(day(rd) >= 26, date_from_parts(year(rd), month(rd), 26),
                      dateadd(month, -1, date_from_parts(year(rd), month(rd), 26))) as ms from p),
emp as (select e."Ecode" ec, l."STCode" loc, l."LocationName" loc_nm, e."FULL NAME" emp_nm, d."DepartmentName" dept,
               s1."SubDepartmentName" sub_dept, g."DesignationName" desgn, e."DOJ" doj
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
        join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
        left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER d on d."DepartmentId" = e."DepartmentId"
        left join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT s1 on s1."SubDepartmentId" = e."SubDepartmentId1"
        left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = e."DesignationId"
        where e."IsActive" and not coalesce(e."IsDeleted", false)
          and upper(trim(e."Ecode")) <> upper(trim(l."STCode"))          -- location ID logins
          and not exists (select 1 from V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP x where x.EMP_CODE = e."Ecode")),
ab as (select a."ECode" ec, count_if(a."AttendanceDate" = p2.rd) td, count(*) mtd
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE a cross join p2
       join (select ec, max(doj) doj from emp group by 1) e on e.ec = a."ECode"
       where a."Status" = 'Absent' and a."AttendanceDate" between p2.ms and p2.rd
         and a."AttendanceDate" >= coalesce(e.doj, '1900-01-01'::date)
       group by 1)
select p2.rd as REPORT_DATE, p2.ms as MTD_FROM, e.loc as LOC_CD, e.loc_nm as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and e.loc in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(e.loc_nm) like '%CENTRAL%' then 'Central'
       when upper(e.loc_nm) like '%HUB%' or upper(e.loc_nm) like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as ST_STATUS,
  e.ec as EMP_CODE, e.emp_nm as EMP_NM, e.dept as DEPT, e.sub_dept as SUB_DEPT, e.desgn as DESGN, e.doj as DOJ,
  x.td as TD, x.mtd as MTD,
  null::varchar as ATR, null::varchar as HR_REMARKS,
  convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as REFRESHED_AT   -- IST
from emp e cross join p2
join ab x on x.ec = e.ec
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = e.loc
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = e.loc;

-- ── LOC._MIS PUNCH TD/MTD GAP REPORT (1 + 2) ──
create or replace view V2RETAIL.PULSE.V_HR_LOC_MIS_PUNCH_GAP copy grants
  comment = 'V2Pulse: LOC._MIS PUNCH TD/MTD GAP REPORT (HR > ATTENDANCE). Yesterday in IST; without DC/Hub drivers-helpers and VWW01. snowflake/hr-attendance/06'
as
with p as (select convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 as rd),
p2 as (select rd, iff(day(rd) >= 26, date_from_parts(year(rd), month(rd), 26),
                      dateadd(month, -1, date_from_parts(year(rd), month(rd), 26))) as ms from p),
emp as (select e."Ecode" ec, l."STCode" loc, l."LocationName" loc_nm
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
        where e."IsActive" and not coalesce(e."IsDeleted", false)
          and not exists (select 1 from V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP x where x.EMP_CODE = e."Ecode")),
mis as (select a."STCode" loc, count_if(a."AttendanceDate" = p2.rd) td, count(*) mtd
        from V2RETAIL.BRONZE.HRMS_ATTENDANCE a cross join p2
        join (select distinct ec from emp) e on e.ec = a."ECode"
        where a."Status" = 'MIS' and a."AttendanceDate" between p2.ms and p2.rd group by 1),
loc as (select loc, max(loc_nm) loc_nm, count(*) act from emp where loc <> 'VWW01' group by 1)
select p2.rd as REPORT_DATE, p2.ms as MTD_FROM, l.loc as LOC_CD, l.loc_nm as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and l.loc in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(l.loc_nm) like '%CENTRAL%' then 'Central'
       when upper(l.loc_nm) like '%HUB%' or upper(l.loc_nm) like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  l.act as ACT_EMP, coalesce(x.td, 0) as TD, coalesce(x.mtd, 0) as MTD,
  round(coalesce(x.td, 0) * 100 / nullif(l.act, 0), 1) as TD_PCT, null::varchar as ATR
from loc l cross join p2
left join mis x on x.loc = l.loc
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = l.loc;

-- ── LOC_EMP._TD/MTD MIS PUNCH GAP REPORT (1 + 2) ──
create or replace view V2RETAIL.PULSE.V_HR_LOC_EMP_MIS_PUNCH_GAP copy grants
  comment = 'V2Pulse: LOC_EMP._TD/MTD MIS PUNCH GAP REPORT (HR > ATTENDANCE). Yesterday in IST; without DC/Hub drivers-helpers and VWW01. snowflake/hr-attendance/06'
as
with p as (select convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 as rd),
p2 as (select rd, iff(day(rd) >= 26, date_from_parts(year(rd), month(rd), 26),
                      dateadd(month, -1, date_from_parts(year(rd), month(rd), 26))) as ms from p),
emp as (select e."Ecode" ec, trim(e."FULL NAME") nm, e."LocationId" lid, e."DepartmentId" did, e."DesignationId" gid, e."SubDepartmentId1" sid
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e where e."IsActive" and not coalesce(e."IsDeleted", false)
          and not exists (select 1 from V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP x where x.EMP_CODE = e."Ecode")),
mis as (select a."ECode" ec, count_if(a."AttendanceDate" = p2.rd) td, count(*) mtd
        from V2RETAIL.BRONZE.HRMS_ATTENDANCE a cross join p2
        where a."Status" = 'MIS' and a."AttendanceDate" between p2.ms and p2.rd group by 1)
select p2.rd as REPORT_DATE, p2.ms as MTD_FROM, l."STCode" as LOC_CD, l."LocationName" as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and l."STCode" in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(l."LocationName") like '%CENTRAL%' then 'Central'
       when upper(l."LocationName") like '%HUB%' or upper(l."LocationName") like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as LOC_STATUS,
  e.ec as EMP_CODE, e.nm as EMP_NM, d."DepartmentName" as DEPT, sd."SubDepartmentName" as SUB_DEPT, g."DesignationName" as DESGN,
  x.td as TD, x.mtd as MTD, null::varchar as ATR, null::varchar as RCA, null::varchar as HR_REMARKS
from mis x join emp e on e.ec = x.ec cross join p2
left join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e.lid
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = l."STCode"
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = l."STCode"
left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER d on d."DepartmentId" = e.did
left join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT sd on sd."SubDepartmentId" = e.sid
left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = e.gid;

-- ── LOC._EMP._ABSCONDING GAP-REPORT (1 + 2): no punch for 7+ days up to yesterday (IST) ──
create or replace view V2RETAIL.PULSE.V_HR_LOC_EMP_ABSCONDING_GAP copy grants
  comment = 'V2Pulse: LOC._EMP._ABSCONDING GAP-REPORT (HR > ATTENDANCE): active employees with no punch for 7+ days. Yesterday in IST; without DC/Hub drivers-helpers and VWW01. snowflake/hr-attendance/06'
as
with p as (select convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 as rd),
lp as (select a."ECode" ec, max(a."AttendanceDate") lp
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE a, p where a."ValidPunchCount" > 0 and a."AttendanceDate" <= p.rd group by 1)
select p.rd as REPORT_DATE, l."STCode" as LOC_CD, l."LocationName" as LOC_NM,
  case m.LOC_TYPE when 'STORE' then 'Store' when 'HUB' then 'Hub' when 'HO-NEW' then 'HO new' when 'CENTRAL' then 'Central' when 'DC' then 'DC' else coalesce(m.LOC_TYPE, 'Store') end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as LOC_STATUS,
  e."Ecode" as EMP_CODE, trim(e."FULL NAME") as EMP_NM, d."DepartmentName" as DEPT,
  s1."SubDepartmentName" as SUB_DEPT_1, s2."SubDepartmentName" as SUB_DEPT_2, s3."SubDepartmentName" as SUB_DEPT_3,
  g."DesignationName" as DESGN, lp.lp as LAST_PUNCH_DT, datediff(day, lp.lp, p.rd) as PRESENT_AGEING,
  case when datediff(day, lp.lp, p.rd) <= 15 then '07-15 DAYS' when datediff(day, lp.lp, p.rd) <= 30 then '16-30 DAYS' when datediff(day, lp.lp, p.rd) <= 60 then '31-60 DAYS' else '60+ DAYS' end as AGEING_BUCKET,
  null::varchar as ATR, null::varchar as OWNERS, null::varchar as HOD_REMARKS, null::varchar as GEO_FENCE_STATUS, null::varchar as WITHOUT_NETWORK_PUNCHING
from V2RETAIL.BRONZE.HRMS_EMP_MASTER e cross join p
join lp on lp.ec = e."Ecode"
left join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = l."STCode"
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = l."STCode"
left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER d on d."DepartmentId" = e."DepartmentId"
left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = e."DesignationId"
left join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT s1 on s1."SubDepartmentId" = e."SubDepartmentId1"
left join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT s2 on s2."SubDepartmentId" = e."SubDepartmentId2"
left join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT s3 on s3."SubDepartmentId" = e."SubDepartmentId3"
where e."IsActive" and not coalesce(e."IsDeleted", false) and e."DOJ" is not null
  and datediff(day, lp.lp, p.rd) >= 7
  and not exists (select 1 from V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP x where x.EMP_CODE = e."Ecode");

-- ── LOC ABSCONDING REPORT (2): 5+ consecutive absent working days; date = last HRMS attendance day (unchanged) ──
create or replace view V2RETAIL.PULSE.V_HR_ABSCONDING_EMP copy grants
  comment = 'LOC absconding report - employee level. Active employees absent (status Absent only) for 5+ consecutive working days; Weekly Off skipped, Leave/Holiday/any other status breaks the streak. Without DC/Hub drivers-helpers and VWW01 (snowflake/hr-attendance/06).'
as
with as_of as (
    select max(attendance_date) as asof_dt from V2RETAIL.PULSE.HR_ATTENDANCE_DAILY
),
att as (
    select e_code, attendance_date, attendance_status
    from V2RETAIL.PULSE.HR_ATTENDANCE_DAILY
    where attendance_status <> 'Weekly Off'
),
last_break as (
    select e_code, max(attendance_date) as last_non_abs_dt
    from att
    where attendance_status <> 'Absent'
    group by e_code
),
last_present as (
    select e_code, max(attendance_date) as last_present_dt
    from V2RETAIL.PULSE.HR_ATTENDANCE_DAILY
    where present_count > 0
    group by e_code
),
streak as (
    select a.e_code,
           count(*)               as abs_streak_days,
           min(a.attendance_date) as abs_from_dt,
           max(a.attendance_date) as abs_to_dt
    from att a
    left join last_break b on b.e_code = a.e_code
    where a.attendance_status = 'Absent'
      and a.attendance_date > coalesce(b.last_non_abs_dt, '1900-01-01'::date)
    group by a.e_code
)
select
    e.loc_cd                         as loc_cd,
    e.location                       as loc_nm,
    e.loc_type_clean                 as loc_type,
    l.store_age_status               as store_old_new,
    e.state                          as state,
    e.e_code                         as emp_code,
    e.name                           as emp_name,
    e.designation                    as designation,
    e.department                     as department,
    try_to_date(e.d_o_j, 'DD/MM/YYYY') as doj,
    e.reporting_head_ecode           as reporting_head_code,
    e.reporting_head_name            as reporting_head_name,
    s.abs_from_dt                    as absent_from,
    s.abs_to_dt                      as absent_to,
    s.abs_streak_days                as abs_working_days,
    p.last_present_dt                as last_present_date,
    e.last_punch_date                as last_punch_date,
    'ABS'                            as abs_flag,
    a.asof_dt                        as report_date
from streak s
cross join as_of a
join V2RETAIL.PULSE.HR_EMPLOYEE_MASTER_FULL e
  on e.e_code = s.e_code and e.status = 'ACTIVE'
left join V2RETAIL.PULSE.HR_STORE_LOCATION l on l.loc_cd = e.loc_cd
left join last_present p on p.e_code = s.e_code
where s.abs_streak_days >= 5
  and s.abs_to_dt = a.asof_dt
  and coalesce(e.loc_cd, '') <> 'VWW01'
  and not exists (select 1 from V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP x where x.EMP_CODE = e.e_code);

create or replace view V2RETAIL.PULSE.V_HR_ABSCONDING_LOC copy grants
  comment = 'LOC absconding report - location level. ACT_EMP = active employees, TD = absconding employees (see V_HR_ABSCONDING_EMP). Without DC/Hub drivers-helpers and VWW01 (snowflake/hr-attendance/06).'
as
with locs as (
    select loc_cd,
           max(location)       as loc_nm,
           max(loc_type_clean) as loc_type,
           count_if(status = 'ACTIVE') as act_emp
    from V2RETAIL.PULSE.HR_EMPLOYEE_MASTER_FULL e
    where nullif(trim(loc_cd), '') is not null and loc_cd <> 'VWW01'
      and not exists (select 1 from V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP x where x.EMP_CODE = e.e_code)
    group by loc_cd
),
abs as (
    select loc_cd, count(*) as td, max(report_date) as report_date
    from V2RETAIL.PULSE.V_HR_ABSCONDING_EMP
    group by loc_cd
)
select
    l.loc_cd,
    l.loc_nm,
    l.loc_type,
    s.store_age_status as store_old_new,
    l.act_emp,
    coalesce(a.td, 0)  as td,
    round(div0(coalesce(a.td, 0), l.act_emp) * 100, 1) as td_pct,
    iff(coalesce(a.td, 0) > 0, 'DO INACTIVE ALL ABSCOND EMPLOYEES', null) as atr,
    (select max(attendance_date) from V2RETAIL.PULSE.HR_ATTENDANCE_DAILY) as report_date
from locs l
left join abs a on a.loc_cd = l.loc_cd
left join V2RETAIL.PULSE.HR_STORE_LOCATION s on s.loc_cd = l.loc_cd
where l.act_emp > 0 or a.td > 0;

create or replace view V2RETAIL.PULSE.V_HR_ABSCONDING_DASH copy grants
  comment = 'LOC absconding dashboard - one row per active employee; IS_ABSCONDING = 1 when absent (status Absent only) for 5+ consecutive working days (see V_HR_ABSCONDING_EMP). Without DC/Hub drivers-helpers and VWW01 (snowflake/hr-attendance/06).'
as
select
    e.loc_cd,
    e.location                         as loc_nm,
    e.loc_type_clean                   as loc_type,
    coalesce(nullif(trim(e.state), ''), 'NOT MAPPED') as state,
    e.e_code                           as emp_code,
    e.name                             as emp_name,
    e.department,
    e.designation,
    iff(a.emp_code is not null, 1, 0)  as is_absconding,
    a.abs_working_days,
    case
        when a.emp_code is null          then 'Not absconding'
        when a.abs_working_days <= 7     then '05-07 days'
        when a.abs_working_days <= 14    then '08-14 days'
        else '15+ days'
    end                                as abs_bucket,
    a.absent_from,
    a.last_present_date,
    (select max(attendance_date) from V2RETAIL.PULSE.HR_ATTENDANCE_DAILY) as report_date
from V2RETAIL.PULSE.HR_EMPLOYEE_MASTER_FULL e
left join V2RETAIL.PULSE.V_HR_ABSCONDING_EMP a on a.emp_code = e.e_code
where e.status = 'ACTIVE'
  and coalesce(e.loc_cd, '') <> 'VWW01'
  and not exists (select 1 from V2RETAIL.PULSE.V_HR_GAP_EXCL_EMP x where x.EMP_CODE = e.e_code);

-- ── LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT (1) ──
create or replace view V2RETAIL.PULSE.V_HR_LOC_ATTEND_GAP copy grants
  comment = 'V2Pulse: LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT (HR > ATTENDANCE), location-wise active employees vs attended TD from HRMS. Yesterday in IST. snowflake/hr-attendance/'
as
with p as (select convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 as rd),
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

-- ── LOC_EMP._TD/MTD REGULARIZATION GAP REPORT (1) ──
create or replace view V2RETAIL.PULSE.V_HR_LOC_EMP_REGULARIZATION_GAP copy grants
  comment = 'V2Pulse: LOC_EMP._TD/MTD REGULARIZATION GAP REPORT (HR > ATTENDANCE). Yesterday in IST (snowflake/hr-attendance/06).'
as
with y as (select convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 as yd),
rd as (select yd as rd, 'RUNNING MONTH' as rpt_type from y
       union select dateadd(month, -k.n, iff(day(yd) >= 25, date_from_parts(year(yd), month(yd), 25), dateadd(month, -1, date_from_parts(year(yd), month(yd), 25)))), 'MONTHLY (CLOSED)'
             from y cross join (select column1 n from values (0), (1), (2)) k),
p as (select max(rpt_type) rpt_type, rd, iff(day(rd) >= 26, date_from_parts(year(rd), month(rd), 26), dateadd(month, -1, date_from_parts(year(rd), month(rd), 26))) ms from rd group by rd),
emp as (select e."Ecode" ec, trim(e."FULL NAME") nm, e."LocationId" lid, e."DepartmentId" did, e."DesignationId" gid, e."SubDepartmentId1" sid
        from V2RETAIL.BRONZE.HRMS_EMP_MASTER e where e."IsActive" and not coalesce(e."IsDeleted", false)),
act as (select lid, count(*) act from emp group by 1),
rg as (select p.rd, a."ECode" ec, count_if(a."AttendanceDate" = p.rd) td, count(*) mtd
       from V2RETAIL.BRONZE.HRMS_ATTENDANCE a join p on a."AttendanceDate" between p.ms and p.rd
       where a."IsRegularize" group by 1, 2)
select p.rd as REPORT_DATE, p.rpt_type as REPORT_TYPE, p.ms as MTD_FROM,
  iff(p.rd = (select max(rd) from p where rpt_type = 'MONTHLY (CLOSED)'), 'Y', 'N') as LATEST_CLOSED_MONTH,
  to_varchar(p.rd, 'MON-YY') || iff(p.rpt_type = 'RUNNING MONTH', ' (RUNNING)', '') as ATT_MONTH,
  l."STCode" as LOC_CD, l."LocationName" as LOC_NM,
  case when m.LOC_TYPE = 'HO-NEW' then 'HO new' when m.LOC_TYPE = 'OLD-HO' then 'Old HO'
       when m.LOC_TYPE = 'DC' and l."STCode" in ('DH24', 'DW01') then 'DC'
       when m.LOC_TYPE = 'CENTRAL' or upper(l."LocationName") like '%CENTRAL%' then 'Central'
       when upper(l."LocationName") like '%HUB%' or upper(l."LocationName") like '%DC%' then 'Hub' else 'Store' end as LOC_TYPE,
  case when s.ST_STAT = 'UPC' then 'UPC' else 'Active' end as LOC_STATUS,
  e.ec as EMP_CODE, e.nm as EMP_NM, d."DepartmentName" as DEPT, sd."SubDepartmentName" as SUB_DEPT, g."DesignationName" as DESGN,
  ac.act as ACT_EMP, rg.td as TD, rg.mtd as MTD,
  null::varchar as ATR, 'MANUAL ATTENDANCE APPROVED THIS MONTH' as HR_REMARKS
from rg join p on p.rd = rg.rd join emp e on e.ec = rg.ec
left join act ac on ac.lid = e.lid
left join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e.lid
left join V2RETAIL.PULSE.HR_ONE_LINER_LOC_MAP m on m.LOC_CD = l."STCode"
left join (select ST_CD, max(ST_STAT) ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) s on s.ST_CD = l."STCode"
left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER d on d."DepartmentId" = e.did
left join V2RETAIL.BRONZE.HRMS_SUB_DEPARTMENT sd on sd."SubDepartmentId" = e.sid
left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = e.gid;

-- ── refresh the stored copies the V2Pulse grids read (their tasks keep the same INSERT OVERWRITE) ──
insert overwrite into V2RETAIL.PULSE.HR_LOC_ABSENT_GAP select * from V2RETAIL.PULSE.V_HR_LOC_ABSENT_GAP;
insert overwrite into V2RETAIL.PULSE.HR_LOC_EMP_ABSENT_GAP select * from V2RETAIL.PULSE.V_HR_LOC_EMP_ABSENT_GAP;
insert overwrite into V2RETAIL.PULSE.HR_LOC_ATTEND_GAP select * from V2RETAIL.PULSE.V_HR_LOC_ATTEND_GAP;

-- Check (should be yesterday's date, and no DC/Hub drivers-helpers / VWW01):
-- select max(REPORT_DATE), sum(TD), sum(MTD) from V2RETAIL.PULSE.HR_LOC_ABSENT_GAP where LOC_CD in ('DH24', 'DW01', 'HB05');
-- select count(*) from V2RETAIL.PULSE.V_HR_LOC_EMP_MIS_PUNCH_GAP where LOC_CD = 'VWW01' or DESGN in ('DRIVER', 'HELPER', 'DRIVER HELPER');
