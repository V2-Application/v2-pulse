-- V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP: "HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP REPORT", one row per employee.
-- V2Pulse: master hr-inactive-lpunch-absc-gap (deploy/add_hr_inactive_absc_gap.sql), page /rs/inactive-lpunch-absconding-gap.
--
-- 24-Dec-2026 (V64150): rule changed - "THE RULE FOR ABSCONDING IS THE ID WILL BE ACTIVE BUT LAST PUNCH HAS NOT DONE FOR LAST
-- 7 DAYS". The 18-Dec version listed employees already made INACTIVE in HRMS (inactive date > 7 days after the last punch);
-- that is replaced: absconding = still ACTIVE in HRMS and not punching. User's answers: employees who never punched count too
-- (joined more than 7 days ago, ageing from DOJ); on leave after the last punch = not absconding (kept); report name kept.
--
--   employees   V-code employees ACTIVE in HRMS (BRONZE.HRMS_EMP_MASTER "IsActive"), whose HRMS location is a store of the Retail
--               Ops hierarchy (PULSE.V_STORE_HIERARCHY with a zone and territory - the rule of pulse/modules/rs_hier.py) and whose
--               HRMS department is RETAIL OPERATION(S) or a store department (ST-*). Store-code IDs (name = code) left out.
--   ABSCONDING  no Savior / machine punch (HRMS_ATTENDANCE ValidPunchCount > 0) for more than 7 days up to today (IST), and no
--               leave since the last punch: HRMS attendance "on leave" or V2 Parivar store attendance on leave (IS_ON_LEAVE = 1,
--               or STATUS 'On Leave' - V2 Parivar leaves IS_ON_LEAVE blank from 01-Nov-2026). Never punched: joined more than
--               7 days ago, LAST PUNCHING DT blank, ageing from the joining date.
--   columns     the Excel LOC._EMP._ABSCONDING GAP-REPORT, sheet ABSCONDONG: LOC CD, LOC NM, LOC TYPE, STATS (ACTIVE/UPC), EMP CODE,
--               EMP NM, DEPT., DESGN., LAST PUNCHING DT, PRESENT AGEING (= days from the last punch, or the joining date, to
--               today), ATR (blank, for HR). TERRITORY / ZONE / ZM_NM / CLUSTER, S_N and the counts are for the summary tabs.
--               HRMS_INACTIVE_DATE (null) / HRMS_MARKED_AS ('ACTIVE') / NOT_MARKED_ABSC (1 = still active, not marked absconding
--               in HRMS) keep the 18-Dec column set for the page (pulse/modules/mis_hr_gap_explorers.py).
-- No contact or personal data. Idempotent (create or replace).
create or replace view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP
  comment = 'V2Pulse: HRMS INACTIVE VS LAST PUNCH - ABSCONDING GAP (Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT): Retail Ops store staff ACTIVE in HRMS with no punch for more than 7 days (or never punched, joined more than 7 days ago) and no leave since (HRMS + V2 Parivar). 24-Dec-2026. snowflake/hr-seat-gap/06_*.sql'
as
with today as (select convert_timezone('Asia/Kolkata', current_timestamp())::date as T),
hier as (   -- the Retail Ops hierarchy as pulse/modules/rs_hier.py reads it (store name, ZM name: the app's, else the zone head's HRMS name)
  select h.STORE_CODE as ST_CD, coalesce(g.STORE_NAME, h.STORE_NAME) as ST_NM, h.ZONE_CODE as ZONE, h.CLUSTER_CODE as CLUSTER,
         coalesce(h.TERRITORY_CODE, iff(regexp_like(h.ZONE_CODE, '^T[0-9]+-.*'), split_part(h.ZONE_CODE, '-', 1), null)) as TERRITORY,
         coalesce(nullif(g.ZONE_EMP_NAME, ''), ez.NAME) as ZM_NM
  from V2RETAIL.PULSE.V_STORE_HIERARCHY h
  left join V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY g on upper(trim(g.STORE_CODE)) = h.STORE_CODE
  left join (select upper(trim("Ecode")) as E_CODE, any_value(trim("FULL NAME")) as NAME from V2RETAIL.BRONZE.HRMS_EMP_MASTER group by 1) ez
    on ez.E_CODE = h.ZONE_HEAD_ECODE
  where h.ZONE_CODE is not null
    and coalesce(h.TERRITORY_CODE, iff(regexp_like(h.ZONE_CODE, '^T[0-9]+-.*'), split_part(h.ZONE_CODE, '-', 1), null)) is not null
  qualify row_number() over (partition by h.STORE_CODE order by g.STORE_CODE nulls last) = 1
),
e as (   -- ACTIVE HRMS employees, their HRMS store, department / designation (the Excel's DEPT. / DESGN.)
  select upper(trim(m."Ecode")) as EMP_CODE, trim(m."FULL NAME") as EMP_NM, upper(trim(d.LOC_CD)) as ST_CD, m."DOJ" as DOJ,
         dp."DepartmentName" as DEPT, g."DesignationName" as DESGN
  from V2RETAIL.BRONZE.HRMS_EMP_MASTER m
  left join V2RETAIL.PULSE.V_HR_LOC_DIM d on d.LOCATION_ID = m."LocationId"
  left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER dp on dp."DepartmentId" = m."DepartmentId"
  left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER g on g."DesignationId" = m."DesignationId"
  where m."IsActive" and upper(left(m."Ecode", 1)) = 'V' and upper(trim(m."FULL NAME")) <> upper(trim(m."Ecode"))
  qualify row_number() over (partition by upper(trim(m."Ecode")) order by m."UpdatedOn" desc nulls last) = 1
),
lp as (select upper(trim("ECode")) as EC, max("AttendanceDate"::date) as LP from V2RETAIL.BRONZE.HRMS_ATTENDANCE where "ValidPunchCount" > 0 group by 1),
s as (
  select e.*, lp.LP as LAST_PUNCH_DATE, datediff(day, coalesce(lp.LP, e.DOJ), (select T from today)) as PRESENT_AGEING
  from e
  left join lp on lp.EC = e.EMP_CODE
  where upper(trim(e.DEPT)) in ('RETAIL OPERATIONS', 'RETAIL OPERATION') or upper(trim(e.DEPT)) like 'ST-%'
),
lv as (   -- leave days since the last punch (or the joining date)
  select s.EMP_CODE, count(distinct a.D) as LEAVE_DAYS
  from s
  join (select upper(trim("ECode")) as EC, "AttendanceDate"::date as D
          from V2RETAIL.BRONZE.HRMS_ATTENDANCE where "IsOnLeave"::int = 1 and "AttendanceDate" >= '2026-03-01'
        union all
        select upper(trim(E_CODE)), ATTENDANCE_DATE::date
          from V2RETAIL.BRONZE.V2PARIVAR_STORE_ATTENDANCE where IS_ON_LEAVE::int = 1 or STATUS = 'On Leave') a
    on a.EC = s.EMP_CODE and a.D > coalesce(s.LAST_PUNCH_DATE, s.DOJ) and a.D <= (select T from today)
  group by 1
),
c as (
  select s.*, h.ST_NM, h.TERRITORY, h.ZONE, h.ZM_NM, h.CLUSTER
  from s
  join hier h on h.ST_CD = s.ST_CD
  left join lv on lv.EMP_CODE = s.EMP_CODE
  where s.PRESENT_AGEING > 7 and coalesce(lv.LEAVE_DAYS, 0) = 0
)
select row_number() over (order by c.PRESENT_AGEING desc, c.EMP_CODE) as S_N,
       c.ST_CD, c.ST_NM, 'Store' as LOC_TYPE,
       case when st.ST_STAT = 'UPC' then 'UPC' else 'Active' end as ST_STATUS,
       c.EMP_CODE, c.EMP_NM, c.DEPT, c.DESGN,
       c.LAST_PUNCH_DATE as LAST_PUNCH_DT, c.PRESENT_AGEING, null::varchar as ATR,
       c.TERRITORY, c.ZONE, c.ZM_NM, c.CLUSTER,
       null::date as HRMS_INACTIVE_DATE, 'ACTIVE' as HRMS_MARKED_AS,
       1 as ABSCONDING,
       1 as NOT_MARKED_ABSC,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LAST_REFRESHED
from c
left join (select ST_CD, max(ST_STAT) as ST_STAT from V2RETAIL.SILVER.VW_MIS_STORE_MASTER group by 1) st on st.ST_CD = c.ST_CD;

grant select on view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_INACTIVE_LPUNCH_ABSC_GAP to role PROGRAMMER_DEV_ROLE;
