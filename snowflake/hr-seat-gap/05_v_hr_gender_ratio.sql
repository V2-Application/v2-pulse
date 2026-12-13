-- V2RETAIL.PULSE.V_HR_GENDER_RATIO: "GAP-GENDER RATIO", one row per location (10-Dec-2026, V64150). The Retail HR Excel
-- \\retail\02-RETAIL-SUPPORT\03-RETAIL HR\T-1-Z4\11-YES-NO-REPORT\GAP GENDER RATIO.xlsx, built from the HRMS Seat Master and
-- employee master downloads. V2Pulse: Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > Gap · Detailed,
-- "GAP-GENDER RATIO (TREE)" = MIS explorer /mis/hr-gender-ratio (pulse/modules/mis_hr_gender_explorer.py), which joins this
-- view to PULSE.HR_RETAIL_EXP for the store hierarchy.
--
--   BGT     seat-master rows of the location minus EXCESS       (Excel: COUNTIFS(seat ST) - COUNTIFS(seat EXCESS))
--           = SUM(BGT) of PULSE.HR_SEAT_MASTER
--   ACT     seat-master rows of the location minus VACANT       (Excel: COUNTIFS(seat ST) - COUNTIFS(seat VACANT))
--           = SUM(ACT) of PULSE.HR_SEAT_MASTER
--   MALE /  active HRMS employees (BRONZE.HRMS_EMP_MASTER) whose LAST PUNCH LOCATION is the location, by GENDER
--   FEMALE  (Excel: COUNTIFS(emp master "Last Punch Location Code", Sex)). Last punch = latest row of
--           HRMS_ATTENDANCE_PUNCH_LOCATION (date, then punch no.); its store = punch device -> HRMS_BIOMAX_LOCATION_MAP, else the
--           store code in brackets at the end of the device name - the same rule as V_HR_PUNCH_LOCATION_GAP (04_).
--           GENDER is free text in HRMS (MALE / Male / M / FEMALE / Female ...): F* = FEMALE, M* = MALE, the rest OTHER_GENDER.
-- Counts only, no names. All sources refresh daily (HRMS sync ~06:00-07:30 IST, seat master after it).
--
-- Run as DATA_PLATFORM_ADMIN. Idempotent (create or replace).
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_GENDER_RATIO
  comment = 'V2Pulse: GAP-GENDER RATIO per location - seat-master BGT / ACT and active employees by gender at their last punch location (HRMS). Counts only. snowflake/hr-seat-gap/05_'
as
with emp as (
  select upper(trim(e."Ecode")) as ECODE,
         case when upper(trim(e."GENDER")) like 'F%' then 'F' when upper(trim(e."GENDER")) like 'M%' then 'M' else 'O' end as G
  from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
  where e."Ecode" is not null and coalesce(e."IsDeleted", false) = false
    and e."IsActive" and coalesce(e."isresgined", false) = false and e."DateOfLeft" is null
),
dev as (
  select trim("DeviceLocation") as DEV, any_value(upper(trim("STCode"))) as ST_CD
  from V2RETAIL.BRONZE.HRMS_BIOMAX_LOCATION_MAP where coalesce("IsDeleted", false) = false group by 1
),
lp as (   -- each employee's latest punch and its store
  select upper(trim(x."ECode")) as ECODE,
         coalesce(dev.ST_CD, regexp_substr(x."PunchLocation", '\\(([A-Z0-9]{3,5})\\)\\s*$', 1, 1, 'e', 1)) as ST_CD
  from V2RETAIL.BRONZE.HRMS_ATTENDANCE_PUNCH_LOCATION x
  left join dev on dev.DEV = trim(x."PunchLocation")
  qualify row_number() over (partition by upper(trim(x."ECode"))
                             order by x."AttendanceDate" desc, try_to_number(x."PunchNo") desc nulls last, x."Id" desc) = 1
),
gen as (
  select lp.ST_CD, count_if(emp.G = 'M') as MALE, count_if(emp.G = 'F') as FEMALE, count_if(emp.G = 'O') as OTHER_GENDER
  from emp join lp on lp.ECODE = emp.ECODE
  where lp.ST_CD is not null
  group by 1
),
seat as (
  select upper(trim(ST_CODE)) as ST_CD, sum(BGT) as BGT, sum(ACT) as ACT
  from V2RETAIL.PULSE.HR_SEAT_MASTER group by 1
)
select coalesce(s.ST_CD, g.ST_CD)          as ST_CD,
       coalesce(s.BGT, 0)                  as BGT,
       coalesce(s.ACT, 0)                  as ACT,
       coalesce(g.MALE, 0)                 as MALE,
       coalesce(g.FEMALE, 0)               as FEMALE,
       coalesce(g.OTHER_GENDER, 0)         as OTHER_GENDER,
       h.AREA_SQFT                         as STORE_AREA,    -- HR_RETAIL_EXP's STORE_AREA is blank
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LAST_REFRESHED
from seat s
full outer join gen g on g.ST_CD = s.ST_CD
left join V2RETAIL.GOLD.HR_HIER_STORE h on h.ST_CD = coalesce(s.ST_CD, g.ST_CD);

grant select on view V2RETAIL.PULSE.V_HR_GENDER_RATIO to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_GENDER_RATIO to role PROGRAMMER_DEV_ROLE;
