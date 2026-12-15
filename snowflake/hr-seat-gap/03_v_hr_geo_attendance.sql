-- V2RETAIL.PULSE.V_HR_GEO_ATTENDANCE: "GEO FACING ATTENDANCE REPORT REVIEW", one row per store (10-Dec-2026, V64150).
-- The Retail HR Excel \\retail\02-RETAIL-SUPPORT\01-PAN INDIA SUPPORT\MOHIT SINGHAL\03-GAP-REPORTS\GAP_REPORT\GAP_REPORT\2 RETAIL HR\
-- PAYROLL & COMPLIANCE\2.71 - GEO FACING -ATTENDANCE REPORT REVIEW\GEO FACING ATTENDANCE REPORT REVIEW <dd-mm-yyyy>.xlsx, built from HRMS.
-- V2Pulse: Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > Gap · Detailed, master hr-geo-attendance
-- (deploy/add_hr_att_gaps.sql).
--
-- Straight from the V2 Parivar HRMS copy in BRONZE (not PULSE.HR_RETAIL_EXP, whose attendance leaves out NAPS):
--   staff      active HRMS employees of the store, NAPS INCLUDED, without the store's HRMS login account (an "employee" whose
--              e-code is the store code, no designation / department) - HS07 25 = Excel
--   TD         the day before yesterday (IST), as in the Excel (yesterday's attendance is still processed in HRMS); MTD = 1st of
--              that month to TD. Statuses are HRMS's (Present, Absent, MIS, Quarter Day Absent, Half Day Absent, GF).
--   TTL PRESENT ATT. MANPOWER   BGT = staff, ACT = present on TD, COMP% = ACT / BGT (whole number), SHT/EXC = ACT - BGT
--   OTHER LOCATION PUNCHING     employee-days with a punch at another store: punch device -> store by
--              HRMS_BIOMAX_LOCATION_MAP, else the store code in brackets at the end of the device name ("PATRAN(HP25)").
--              Matches the Excel store by store (HS05 1 / 7, HM48 1 / 6, HL08 0 / 1, HY02 0 / 0; HS07 1 / 9 vs 1 / 11).
--   GEO ATT. APPROVAL (14-Dec-2026, V64150: "add geo approval columns")  geo-fence attendance requests from
--              BRONZE.HRMS_GEO_ATTENDANCE_APPROVAL (HRMS dbo.GeoAttendanceApproval, daily sync from 14-Dec-2026), one per
--              employee and punch date, counted on the employee's HRMS base store, same TD / MTD window as above by PunchDate.
--              FinalStatusId 1 Approved, 2 Rejected, 4 Pending (manager, then master approval). PENDING >2 DAYS = still pending
--              more than 48 h after the request (CreatedOn, UTC in HRMS) at the last successful sync of the table.
-- Store columns from PULSE.HR_RETAIL_EXP (same as the other gap reports), STORE AREA from GOLD.DIM_STORE_V2. Left out (no source):
-- RETAIL_HR_NM, TERRITORY NM and the hand-typed GAP REMARK block.
--
-- Run as DATA_PLATFORM_ADMIN. Idempotent (create or replace).
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_GEO_ATTENDANCE
  comment = 'V2Pulse: GEO FACING ATTENDANCE REPORT REVIEW (Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR)), store-wise, HRMS attendance + punch locations. snowflake/hr-seat-gap/'
as
with p as (
  select dateadd(day, -2, convert_timezone('Asia/Kolkata', current_timestamp())::date) as TD
),
p2 as (select TD, date_trunc(month, TD) as MS from p),
emp as (
  select upper(trim(e."Ecode")) as ECODE, upper(trim(l."STCode")) as ST_CD
  from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
  join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
  where e."Ecode" is not null and coalesce(e."IsDeleted", false) = false
    and e."IsActive" and coalesce(e."isresgined", false) = false and e."DateOfLeft" is null
    and upper(trim(e."Ecode")) <> upper(trim(l."STCode"))          -- the store's HRMS login account
),
mp as (select ST_CD, count(*) as STAFF from emp group by 1),
att as (
  select e.ST_CD,
         count_if(a."Status" = 'Present' and a."AttendanceDate" = p2.TD)            as PRESENT_TD,
         count_if(a."Status" = 'Present')                                             as PRESENT_MTD,
         count_if(a."Status" = 'Absent' and a."AttendanceDate" = p2.TD)             as ABSENT_TD,
         count_if(a."Status" = 'Absent')                                              as ABSENT_MTD,
         count_if(a."Status" = 'MIS' and a."AttendanceDate" = p2.TD)                as MIS_TD,
         count_if(a."Status" = 'MIS')                                                 as MIS_MTD,
         count_if(a."Status" = 'Quarter Day Absent' and a."AttendanceDate" = p2.TD) as QTR_DAY_ABSENT_TD,
         count_if(a."Status" = 'Quarter Day Absent')                                  as QTR_DAY_ABSENT_MTD,
         count_if(a."Status" = 'Half Day Absent' and a."AttendanceDate" = p2.TD)    as HALF_DAY_ABSENT_TD,
         count_if(a."Status" = 'Half Day Absent')                                     as HALF_DAY_ABSENT_MTD,
         count_if(a."Status" = 'GF' and a."AttendanceDate" = p2.TD)                 as GF_TD,
         count_if(a."Status" = 'GF')                                                  as GF_MTD
  from V2RETAIL.BRONZE.HRMS_ATTENDANCE a
  cross join p2
  join emp e on e.ECODE = upper(trim(a."ECode"))
  where a."AttendanceDate" between p2.MS and p2.TD
  group by 1
),
dev as (
  select trim("DeviceLocation") as DEV, any_value(upper(trim("STCode"))) as ST_CD
  from V2RETAIL.BRONZE.HRMS_BIOMAX_LOCATION_MAP where coalesce("IsDeleted", false) = false group by 1
),
oth as (   -- one row per employee-day with a punch at another store
  select e.ST_CD, x."AttendanceDate" as D
  from V2RETAIL.BRONZE.HRMS_ATTENDANCE_PUNCH_LOCATION x
  cross join p2
  join emp e on e.ECODE = upper(trim(x."ECode"))
  left join dev on dev.DEV = trim(x."PunchLocation")
  where x."AttendanceDate" between p2.MS and p2.TD
    and coalesce(dev.ST_CD, regexp_substr(x."PunchLocation", '\\(([A-Z0-9]{3,5})\\)\\s*$', 1, 1, 'e', 1)) <> e.ST_CD
  group by e.ST_CD, upper(trim(x."ECode")), x."AttendanceDate"
),
oth_s as (select o.ST_CD, count_if(o.D = p2.TD) as OTH_TD, count(*) as OTH_MTD from oth o cross join p2 group by 1),
gsync as (   -- last successful sync of the geo approvals, in UTC like their CreatedOn
  select convert_timezone('Asia/Kolkata', 'UTC', max(LOG_TS)) as AT_UTC from V2RETAIL.BRONZE.HRMS_SYNC_LOG
  where TARGET_TABLE = 'HRMS_GEO_ATTENDANCE_APPROVAL' and STATUS = 'SUCCESS'
),
geo as (
  select upper(trim(l."STCode")) as ST_CD,
         count_if(g."PunchDate" = p2.TD)                                                   as REQ_TD,
         count(*)                                                                         as REQ_MTD,
         count_if(g."FinalStatusId" = 1 and g."PunchDate" = p2.TD)                         as APP_TD,
         count_if(g."FinalStatusId" = 1)                                                   as APP_MTD,
         count_if(g."FinalStatusId" = 2 and g."PunchDate" = p2.TD)                         as REJ_TD,
         count_if(g."FinalStatusId" = 2)                                                   as REJ_MTD,
         count_if(g."FinalStatusId" = 4 and g."PunchDate" = p2.TD)                         as PEND_TD,
         count_if(g."FinalStatusId" = 4)                                                   as PEND_MTD,
         count_if(g."FinalStatusId" = 4 and datediff('hour', g."CreatedOn", s.AT_UTC) > 48) as PEND_GT_2D
  from V2RETAIL.BRONZE.HRMS_GEO_ATTENDANCE_APPROVAL g
  cross join p2
  cross join gsync s
  join V2RETAIL.BRONZE.HRMS_EMP_MASTER e on e."EmployeeId" = g."EmployeeId"
  join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
  where g."PunchDate" between p2.MS and p2.TD
  group by 1
)
select r.ROW_SEQ                                                                         as S_N,
       r.ST_CD,
       r.ST_NAME                                                                         as ST_NM,
       r.STATE,
       ar.FLOOR_AREA_SQFT                                                                as STORE_AREA,
       r.LOC_TYPE,
       r.TERRITORY,
       r.ZONE,
       r.ZM_NM,
       r.CLUSTER,
       r.CM_NAME,
       r.REGION,
       r.RM,
       r.NEW_ST_OP_MONTH,
       r.NEW_ST_OP_DATE,
       decode(r.ST_STATUS, 'Active', 'ACTIVE', 'Upcoming', 'UPC', 'Closed', 'CLOSED', upper(r.ST_STATUS)) as ST_STATUS,
       r.ST_STATUS_OLD_NEW                                                               as OLD_NEW,
       coalesce(mp.STAFF, 0)                                                             as ATT_MANPOWER_BGT,
       coalesce(att.PRESENT_TD, 0)                                                       as ATT_MANPOWER_ACT,
       round(div0(coalesce(att.PRESENT_TD, 0), coalesce(mp.STAFF, 0)) * 100, 0)          as ATT_MANPOWER_COMP_PCT,
       coalesce(att.PRESENT_TD, 0) - coalesce(mp.STAFF, 0)                               as ATT_MANPOWER_SHT_EXC,
       coalesce(att.PRESENT_TD, 0)          as PRESENT_TD,          coalesce(att.PRESENT_MTD, 0)          as PRESENT_MTD,
       coalesce(att.ABSENT_TD, 0)           as ABSENT_TD,           coalesce(att.ABSENT_MTD, 0)           as ABSENT_MTD,
       coalesce(att.MIS_TD, 0)              as MIS_TD,              coalesce(att.MIS_MTD, 0)              as MIS_MTD,
       coalesce(att.QTR_DAY_ABSENT_TD, 0)   as QTR_DAY_ABSENT_TD,   coalesce(att.QTR_DAY_ABSENT_MTD, 0)   as QTR_DAY_ABSENT_MTD,
       coalesce(att.HALF_DAY_ABSENT_TD, 0)  as HALF_DAY_ABSENT_TD,  coalesce(att.HALF_DAY_ABSENT_MTD, 0)  as HALF_DAY_ABSENT_MTD,
       coalesce(att.GF_TD, 0)               as GF_TD,               coalesce(att.GF_MTD, 0)               as GF_MTD,
       coalesce(oth_s.OTH_TD, 0)            as OTHER_LOC_PUNCH_TD,  coalesce(oth_s.OTH_MTD, 0)            as OTHER_LOC_PUNCH_MTD,
       coalesce(geo.REQ_TD, 0)              as GEO_REQ_TD,          coalesce(geo.REQ_MTD, 0)              as GEO_REQ_MTD,
       coalesce(geo.APP_TD, 0)              as GEO_APPROVED_TD,     coalesce(geo.APP_MTD, 0)              as GEO_APPROVED_MTD,
       coalesce(geo.REJ_TD, 0)              as GEO_REJECTED_TD,     coalesce(geo.REJ_MTD, 0)              as GEO_REJECTED_MTD,
       coalesce(geo.PEND_TD, 0)             as GEO_PENDING_TD,      coalesce(geo.PEND_MTD, 0)             as GEO_PENDING_MTD,
       coalesce(geo.PEND_GT_2D, 0)          as GEO_PENDING_GT_2D,
       p2.TD                                                                            as ATTENDANCE_TD,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz             as LAST_REFRESHED
from V2RETAIL.PULSE.HR_RETAIL_EXP r
cross join p2
left join (select upper(trim(STORE_CODE)) as ST_CD, max(FLOOR_AREA_SQFT) as FLOOR_AREA_SQFT
             from V2RETAIL.GOLD.DIM_STORE_V2 group by 1) ar on ar.ST_CD = r.ST_CD
left join mp on mp.ST_CD = r.ST_CD
left join att on att.ST_CD = r.ST_CD
left join oth_s on oth_s.ST_CD = r.ST_CD
left join geo on geo.ST_CD = r.ST_CD;

grant select on view V2RETAIL.PULSE.V_HR_GEO_ATTENDANCE to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_GEO_ATTENDANCE to role PROGRAMMER_DEV_ROLE;
