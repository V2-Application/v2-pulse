-- V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP: "HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT", one row per employee
-- (18-Dec-2026, V64150: "take HRMS inactive vs last punch (Savior) missing HRMS - if the gap between these two is above 7 days
-- [and] that employee has not applied leave on the V2 Parivar then it will take as absconding"; a detailed gap report in
-- Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT, with its one liner; then "exact excel columns only nothing else,
-- only retail operation store level data and don't include not in hierarchy store data").
-- V2Pulse: master hr-inactive-lpunch-absc-gap (deploy/add_hr_inactive_absc_gap.sql), page /rs/inactive-lpunch-absconding-gap.
--
--   employees   V-code employees made inactive in HRMS since 01-Apr-2026 (PULSE.V_HR_SEPARATION_FULL), their latest separation,
--               whose HRMS location is a store of the Retail Ops hierarchy (PULSE.V_STORE_HIERARCHY with a zone and territory - the
--               rule of pulse/modules/rs_hier.py) and whose HRMS department is RETAIL OPERATION(S) or a store department (ST-*)
--   ABSCONDING  HRMS inactive date (SEPARATION_DATE) more than 7 days after the last Savior / machine punch in HRMS, with no leave
--               in between: HRMS attendance "on leave" or V2 Parivar store attendance "on leave" (01..23-Oct-2026 in Snowflake)
--               Only those rows; no punch at all (LAST PUNCH MISSING) is not in this report.
--   columns     the Excel LOC._EMP._ABSCONDING GAP-REPORT, sheet ABSCONDONG: LOC CD, LOC NM, LOC TYPE, STATS (ACTIVE/UPC), EMP CODE,
--               EMP NM, DEPT., DESGN., LAST PUNCHING DT, PRESENT AGEING (= days from the last punch to the HRMS inactive date), ATR
--               (blank, for HR). TERRITORY / ZONE / ZM_NM / CLUSTER, S_N and the counts are for the summary tabs (not shown in DETAIL).
-- No contact or personal data. Idempotent (create or replace).
create or replace view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP
  comment = 'V2Pulse: HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP (Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT), Retail Ops store staff, employee-wise, HRMS + V2 Parivar leave. snowflake/hr-seat-gap/06_*.sql'
as
with hier as (   -- the Retail Ops hierarchy as pulse/modules/rs_hier.py reads it (store name, ZM name: the app's, else the zone head's HRMS name)
  select h.STORE_CODE as ST_CD, coalesce(g.STORE_NAME, h.STORE_NAME) as ST_NM, h.ZONE_CODE as ZONE, h.CLUSTER_CODE as CLUSTER,
         coalesce(h.TERRITORY_CODE, iff(regexp_like(h.ZONE_CODE, '^T[0-9]+-.*'), split_part(h.ZONE_CODE, '-', 1), null)) as TERRITORY,
         coalesce(nullif(g.ZONE_EMP_NAME, ''), ez.NAME) as ZM_NM
  from V2RETAIL.PULSE.V_STORE_HIERARCHY h
  left join V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY g on upper(trim(g.STORE_CODE)) = h.STORE_CODE
  left join (select upper(trim("Ecode")) as E_CODE, any_value(trim("FULL NAME")) as NAME from V2RETAIL.BRONZE.HRMS_EMP_MASTER group by 1) ez
    on ez.E_CODE = h.ZONE_HEAD_ECODE   -- the zone head's HRMS name (rs_hier reads it through PULSE.V_HR_EMPLOYEE_MASTER: same HRMS name, slower)
  where h.ZONE_CODE is not null
    and coalesce(h.TERRITORY_CODE, iff(regexp_like(h.ZONE_CODE, '^T[0-9]+-.*'), split_part(h.ZONE_CODE, '-', 1), null)) is not null
  qualify row_number() over (partition by h.STORE_CODE order by g.STORE_CODE nulls last) = 1
),
m as (   -- department / designation as HRMS has them (the Excel's DEPT. / DESGN.)
  select upper(trim(e."Ecode")) as EMP_CODE, d."DepartmentName" as DEPT, g."DesignationName" as DESGN
  from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
  left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER d on d."DepartmentId" = e."DepartmentId"
  left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = e."DesignationId"
  qualify row_number() over (partition by upper(trim(e."Ecode")) order by e."UpdatedOn" desc nulls last) = 1
),
s as (
  select upper(trim(f.E_CODE)) as EMP_CODE, f.NAME as EMP_NM, upper(trim(f.LOC_CD)) as ST_CD,
         f.LAST_PUNCH_DATE, f.SEPARATION_DATE as HRMS_INACTIVE_DATE, f.INACTIVATION_TYPE as HRMS_MARKED_AS
  from V2RETAIL.PULSE.V_HR_SEPARATION_FULL f
  where f.SEPARATION_DATE >= '2026-04-01' and upper(left(f.E_CODE, 1)) = 'V' and f.LAST_PUNCH_DATE is not null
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
  select s.*, h.ST_NM, h.TERRITORY, h.ZONE, h.ZM_NM, h.CLUSTER, m.DEPT, m.DESGN,
         datediff(day, s.LAST_PUNCH_DATE, s.HRMS_INACTIVE_DATE) as PRESENT_AGEING
  from s
  join hier h on h.ST_CD = s.ST_CD
  left join m on m.EMP_CODE = s.EMP_CODE
  left join lv on lv.EMP_CODE = s.EMP_CODE
  where datediff(day, s.LAST_PUNCH_DATE, s.HRMS_INACTIVE_DATE) > 7 and coalesce(lv.LEAVE_DAYS, 0) = 0
    and (upper(trim(m.DEPT)) in ('RETAIL OPERATIONS', 'RETAIL OPERATION') or upper(trim(m.DEPT)) like 'ST-%')
)
select row_number() over (order by c.PRESENT_AGEING desc, c.HRMS_INACTIVE_DATE desc, c.EMP_CODE) as S_N,
       c.ST_CD, c.ST_NM, 'Store' as LOC_TYPE,
       case when st.ST_STAT = 'UPC' then 'UPC' else 'Active' end as ST_STATUS,
       c.EMP_CODE, trim(c.EMP_NM) as EMP_NM, c.DEPT, c.DESGN,
       c.LAST_PUNCH_DATE as LAST_PUNCH_DT, c.PRESENT_AGEING, null::varchar as ATR,
       c.TERRITORY, c.ZONE, c.ZM_NM, c.CLUSTER,
       c.HRMS_INACTIVE_DATE, c.HRMS_MARKED_AS,
       1 as ABSCONDING,
       iff(c.HRMS_MARKED_AS <> 'ABSCONDING', 1, 0) as NOT_MARKED_ABSC,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LAST_REFRESHED
from c
left join (select ST_CD, max(ST_STAT) as ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) st on st.ST_CD = c.ST_CD;

grant select on view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP to role PROGRAMMER_DEV_ROLE;
