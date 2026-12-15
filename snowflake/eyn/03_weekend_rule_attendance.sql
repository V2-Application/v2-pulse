-- =====================================================================================
-- EMP WISE YES/NO - attendance follows the weekend rule (SILVER.VW_V2PARIVAR_STORE_ATTENDANCE)
-- Applied in Snowflake on 14-Dec-2026 (user). Shared by local, dev and live - takes effect at the next build.
--
-- Rule (in SILVER.VW_V2PARIVAR_STORE_ATTENDANCE, same as the app's EmployeeAttendanceDialog):
--   a Sat/Sun day HRMS marked Weekly Off is judged by punches - no punch = Absent, one punch = MIS,
--   in + out = Present (>= 510 min) / Half Day Absent (>= 240) / Absent.
--
-- Before: PULSE.V_EYN_ATTENDANCE took the raw status (retail table for yesterday, HRMS otherwise),
--         so a Sat/Sun Weekly Off stayed WEEK OFF in YD STATUS and the MTD week-off count.
-- After:  same sources, but for a Sat/Sun row whose status is Weekly Off, the weekend-rule status
--         from SILVER.VW_V2PARIVAR_STORE_ATTENDANCE (STATUS_FINAL, IS_WEEKEND_RULE = true) is used
--         when the retail table has that employee and day (it carries the punches). Anyone the
--         retail table lacks keeps the HRMS status. Every other row is unchanged.
--         The checklist's own TODAY STATUS answer (WEEK OFF / LEAVE) still comes first in the build,
--         as before; this changes only the attendance side.
--         MIS (one punch) still counts as PRESENT in YD STATUS, as the build always did (user, 14-Dec-2026).
--         Check: V02588 12-Dec (Sat) Absent, 13-Dec (Sun) MIS -> MTD Present 8 / Absent 5 / Week Off 0.
-- =====================================================================================

grant select on view V2RETAIL.SILVER.VW_V2PARIVAR_STORE_ATTENDANCE to role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_EYN_ATTENDANCE copy grants
comment = 'Attendance for EMP WISE YN (YD STATUS), in the HRMS_ATTENDANCE column names the EYN build reads ("ECode", "AttendanceDate", "Status") + SRC. 11-Dec-2026: a day HRMS has not loaded complete yet comes from the retail app table (BRONZE.V2PARIVAR_STORE_ATTENDANCE), every other day from BRONZE.HRMS_ATTENDANCE. 14-Dec-2026 (user): a Sat/Sun Weekly Off takes the weekend-rule status of SILVER.VW_V2PARIVAR_STORE_ATTENDANCE (no punch = Absent, one punch = MIS, in + out = Present / Half Day Absent / Absent) when the retail table has that employee and day; SRC then ends in +WE.'
as
with hl as (
  select convert_timezone('UTC', 'Asia/Kolkata', max(ENDED_AT)::timestamp_ntz) E
  from V2RETAIL.BRONZE.SYNC_LOG where TABLE_NAME = 'HRMS_ATTENDANCE' and STATUS = 'SUCCESS'   -- ENDED_AT is UTC wall clock
), rd as (   -- days to take from the retail table: HRMS not yet loaded after that day ended
  select distinct ATTENDANCE_DATE D from V2RETAIL.BRONZE.V2PARIVAR_STORE_ATTENDANCE, hl
  where hl.E is null or hl.E < dateadd(hour, 28, ATTENDANCE_DATE::timestamp_ntz)
), r as (
  select upper(trim(a.E_CODE)) EC, a.ATTENDANCE_DATE D, a.STATUS S
  from V2RETAIL.BRONZE.V2PARIVAR_STORE_ATTENDANCE a join rd on rd.D = a.ATTENDANCE_DATE
  where nullif(trim(a.E_CODE), '') is not null
), b as (
  select EC "ECode", D "AttendanceDate", S "Status", 'V2PARIVAR' SRC from r
  union all
  select upper(trim(h."ECode")), h."AttendanceDate"::date, h."Status", 'HRMS'
  from V2RETAIL.BRONZE.HRMS_ATTENDANCE h
  where h."AttendanceDate"::date >= '2026-07-01'
    and not exists (select 1 from r where r.EC = upper(trim(h."ECode")) and r.D = h."AttendanceDate"::date)
), we as (   -- weekend-rule status per employee and day
  select upper(trim(E_CODE)) EC, ATTENDANCE_DATE D, any_value(STATUS_FINAL) SF
  from V2RETAIL.SILVER.VW_V2PARIVAR_STORE_ATTENDANCE
  where IS_WEEKEND_RULE and nullif(trim(E_CODE), '') is not null
  group by 1, 2
)
select b."ECode", b."AttendanceDate",
       iff(we.SF is not null and dayofweekiso(b."AttendanceDate") in (6, 7) and b."Status" ilike '%weekly%off%', we.SF, b."Status") "Status",
       b.SRC || iff(we.SF is not null and dayofweekiso(b."AttendanceDate") in (6, 7) and b."Status" ilike '%weekly%off%', '+WE', '') SRC
from b left join we on we.EC = b."ECode" and we.D = b."AttendanceDate";

grant ownership on view V2RETAIL.PULSE.V_EYN_ATTENDANCE to role DATA_PLATFORM_ADMIN copy current grants;

call V2RETAIL.PULSE.SP_V2PULSE_EYN_RUN();

-- =====================================================================================
-- ROLLBACK: re-run step 4 of 01_v2parivar_attendance.sql (the 11-Dec view), then
--   call V2RETAIL.PULSE.SP_V2PULSE_EYN_RUN();
-- =====================================================================================
