-- V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP: "HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT", one row per employee
-- (18-Dec-2026, V64150: "take HRMS inactive vs last punch (Savior) missing HRMS - if the gap between these two is above 7 days
-- [and] that employee has not applied leave on the V2 Parivar then it will take as absconding"; a detailed gap report in
-- Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT, with its one liner).
-- V2Pulse: master hr-inactive-lpunch-absc-gap (deploy/add_hr_inactive_absc_gap.sql), page /rs/inactive-lpunch-absconding-gap.
--
--   employees   V-code employees made inactive in HRMS since 01-Apr-2026 (PULSE.V_HR_SEPARATION_FULL), their latest separation
--   gap         HRMS inactive date (SEPARATION_DATE) - last Savior / machine punch in HRMS (LAST_PUNCH_DATE), in days
--   leave       days on leave after the last punch up to the inactive date: HRMS attendance "on leave" (whole year) or V2 Parivar
--               store attendance "on leave" (Snowflake has it 01..23-Oct-2026 only) - either counts
--   ABSC_STATUS ABSCONDING          gap > 7 days and no leave in it
--               LAST PUNCH MISSING  no punch at all in HRMS (listed separately, as V64150 chose)
--               everyone else is left out (gap <= 7 days, or on leave in the gap)
--   HRMS_MATCH  whether HRMS itself marked the employee ABSCONDING; NOT_MARKED_ABSC = 1 for an ABSCONDING row HRMS marked
--               otherwise (resignation, blacklist, termination) - the gap to correct
--   hierarchy   the location's TERRITORY / ZONE / ZM / CLUSTER from PULSE.HR_RETAIL_EXP; HO / DC / HUB / unknown = NOT IN HIERARCHY
-- No contact or personal data.
--
-- Idempotent (create or replace).
create or replace view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP
  comment = 'V2Pulse: HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP (Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT), employee-wise, HRMS + V2 Parivar leave. snowflake/hr-seat-gap/06_*.sql'
as
with s as (
  select upper(trim(f.E_CODE)) as EMP_CODE, f.NAME as EMP_NAME, f.DEPARTMENT, f.DESIGNATION, f.JOINING_DATE as DOJ,
         upper(trim(f.LOC_CD)) as LOC_CD, f.LOCATION as LOC_NM, upper(f.LOC_TYPE) as LOC_TYPE, f.STATE,
         f.LAST_PUNCH_DATE, f.SEPARATION_DATE as HRMS_INACTIVE_DATE, f.INACTIVATION_TYPE as HRMS_MARKED_AS, f.INACTIVATION_REASON
  from V2RETAIL.PULSE.V_HR_SEPARATION_FULL f
  where f.SEPARATION_DATE >= '2026-04-01' and upper(left(f.E_CODE, 1)) = 'V'
  qualify row_number() over (partition by upper(trim(f.E_CODE)) order by f.SEPARATION_DATE desc, f.INACTIVATED_ON desc nulls last) = 1
),
lv as (   -- leave days between the last punch and the inactive date
  select s.EMP_CODE, count(distinct a.D) as LEAVE_DAYS
  from s
  join (select upper(trim("ECode")) as EC, "AttendanceDate"::date as D
          from V2RETAIL.BRONZE.HRMS_ATTENDANCE where "IsOnLeave"::int = 1 and "AttendanceDate" >= '2026-03-01'
        union all
        select upper(trim(E_CODE)), ATTENDANCE_DATE::date
          from V2RETAIL.BRONZE.V2PARIVAR_STORE_ATTENDANCE where IS_ON_LEAVE::int = 1) a
    on a.EC = s.EMP_CODE and a.D > s.LAST_PUNCH_DATE and a.D <= s.HRMS_INACTIVE_DATE
  group by 1
),
c as (
  select s.*, datediff(day, s.LAST_PUNCH_DATE, s.HRMS_INACTIVE_DATE) as GAP_DAYS, coalesce(lv.LEAVE_DAYS, 0) as LEAVE_DAYS,
         iff(s.LAST_PUNCH_DATE is null, 'LAST PUNCH MISSING', 'ABSCONDING') as ABSC_STATUS
  from s left join lv on lv.EMP_CODE = s.EMP_CODE
  where s.LAST_PUNCH_DATE is null
     or (datediff(day, s.LAST_PUNCH_DATE, s.HRMS_INACTIVE_DATE) > 7 and coalesce(lv.LEAVE_DAYS, 0) = 0)
)
select row_number() over (order by iff(c.ABSC_STATUS = 'ABSCONDING', 0, 1), c.GAP_DAYS desc nulls last, c.HRMS_INACTIVE_DATE desc, c.EMP_CODE) as S_N,
       c.EMP_CODE, c.EMP_NAME, c.DEPARTMENT, c.DESIGNATION, c.DOJ,
       c.LOC_CD, coalesce(r.ST_NAME, c.LOC_NM) as LOC_NM, c.LOC_TYPE, c.STATE,
       coalesce(r.TERRITORY, 'NOT IN HIERARCHY') as TERRITORY,
       coalesce(r.ZONE, 'NOT IN HIERARCHY') as ZONE,
       r.ZM_NM,
       coalesce(r.CLUSTER, 'NOT IN HIERARCHY') as CLUSTER,
       c.LAST_PUNCH_DATE, c.HRMS_INACTIVE_DATE, c.GAP_DAYS, c.LEAVE_DAYS,
       c.HRMS_MARKED_AS, c.INACTIVATION_REASON, c.ABSC_STATUS,
       iff(c.HRMS_MARKED_AS = 'ABSCONDING', 'MARKED ABSCONDING IN HRMS', 'NOT MARKED ABSCONDING IN HRMS') as HRMS_MATCH,
       iff(c.ABSC_STATUS = 'ABSCONDING', 1, 0) as ABSCONDING,
       iff(c.ABSC_STATUS = 'LAST PUNCH MISSING', 1, 0) as LAST_PUNCH_MISSING,
       iff(c.ABSC_STATUS = 'ABSCONDING' and c.HRMS_MARKED_AS <> 'ABSCONDING', 1, 0) as NOT_MARKED_ABSC,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LAST_REFRESHED
from c
left join V2RETAIL.PULSE.HR_RETAIL_EXP r on r.ST_CD = c.LOC_CD;

grant select on view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP to role PROGRAMMER_DEV_ROLE;
