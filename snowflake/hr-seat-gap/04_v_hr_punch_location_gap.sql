-- V2RETAIL.PULSE.V_HR_PUNCH_LOCATION_GAP: "BASED LOCATION VS PUNCH LOCATION" (EMPLOYEE - OTHER LOCATION PUNCHING GAP REPORT), one row
-- per active store employee (10-Dec-2026, V64150). The Retail HR Excel \\retail\02-RETAIL-SUPPORT\01-PAN INDIA SUPPORT\MOHIT SINGHAL\
-- 03-GAP-REPORTS\GAP_REPORT\GAP_REPORT\2 RETAIL HR\PAYROLL & COMPLIANCE\2.8 - BASED LOCATION VS PUNCH LOCATION\
-- BASED LOCATION VS PUNCH LOCATION- <dd-mm-yyyy>.xlsx, built from HRMS.
-- V2Pulse: Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > Gap · Detailed, master hr-punch-location-gap
-- (deploy/add_hr_att_gaps.sql).
--
--   employees  active HRMS employees (NAPS included) whose HRMS location is a store of PULSE.HR_RETAIL_EXP, without the store's
--              HRMS login account (e-code = store code) - the same 12,75x people as GEO FACING ATTENDANCE's manpower
--   AGING      days since DOJ (as of today, IST)
--   last punch the employee's latest punch in HRMS_ATTENDANCE_PUNCH_LOCATION (latest date, then highest punch number); its store
--              = punch device -> HRMS_BIOMAX_LOCATION_MAP, else the store code in brackets at the end of the device name
--   LOCATION GAP / STATUS / ACTION / REMARK, as in the Excel:
--     no punch at all         Last Date Missing      / Last Date Missing      / Check Last Punch Date      / Last Punch Date Not Available
--     punch store unknown     ST Code Not Available  / ST Code Not Available  / Update Store Code          / Store Code Not Available
--     punch store = joined    TRUE                   / Joined Location        / No Action Required         / Employee punched at joined location
--     punch store <> joined   FALSE                  / Other Location         / Verify / Approval Required / Employee punched at other location
-- The Excel's CONT. NO. (employee mobile) is left out on purpose: no personal contact data in the report.
--
-- Run as DATA_PLATFORM_ADMIN. Idempotent (create or replace).
use role DATA_PLATFORM_ADMIN;

create or replace view V2RETAIL.PULSE.V_HR_PUNCH_LOCATION_GAP
  comment = 'V2Pulse: BASED LOCATION VS PUNCH LOCATION (Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR)), employee-wise, HRMS. No contact numbers. snowflake/hr-seat-gap/'
as
with emp_all as (
  select e."EmployeeId" as EMP_ID, upper(trim(e."Ecode")) as ECODE, e."FULL NAME" as EMP_NAME,
         upper(trim(dp."DepartmentName")) as DEPT, upper(trim(d."DesignationName")) as DESG,
         coalesce(e."DOJ", e."JOINING DATE") as DOJ, upper(trim(e."ReportHeadEcode")) as RH_ECODE,
         upper(trim(l."STCode")) as ST_CD, l."LocationName" as LOC_NAME,
         (e."IsActive" and coalesce(e."isresgined", false) = false and e."DateOfLeft" is null) as IS_ACTIVE
  from V2RETAIL.BRONZE.HRMS_EMP_MASTER e
  join V2RETAIL.BRONZE.HRMS_LOCATION_MASTER l on l."LocationId" = e."LocationId"
  left join V2RETAIL.BRONZE.HRMS_DESIGNATION_MASTER d on d."DesignationId" = e."DesignationId"
  left join V2RETAIL.BRONZE.HRMS_DEPT_MASTER dp on dp."DepartmentId" = e."DepartmentId"
  where e."Ecode" is not null and coalesce(e."IsDeleted", false) = false
),
rh as (select ECODE, any_value(EMP_NAME) as RH_NAME from emp_all group by 1),
dev as (
  select trim("DeviceLocation") as DEV, any_value(upper(trim("STCode"))) as ST_CD
  from V2RETAIL.BRONZE.HRMS_BIOMAX_LOCATION_MAP where coalesce("IsDeleted", false) = false group by 1
),
lp as (   -- each employee's latest punch
  select upper(trim(x."ECode")) as ECODE, x."AttendanceDate" as LAST_PUNCH_DATE, trim(x."PunchLocation") as PUNCH_LOC,
         coalesce(dev.ST_CD, regexp_substr(x."PunchLocation", '\\(([A-Z0-9]{3,5})\\)\\s*$', 1, 1, 'e', 1)) as PUNCH_ST_CD
  from V2RETAIL.BRONZE.HRMS_ATTENDANCE_PUNCH_LOCATION x
  left join dev on dev.DEV = trim(x."PunchLocation")
  qualify row_number() over (partition by upper(trim(x."ECode"))
                             order by x."AttendanceDate" desc, try_to_number(x."PunchNo") desc nulls last, x."Id" desc) = 1
),
loc as (
  select upper(trim("STCode")) as ST_CD, any_value("LocationName") as LOC_NAME
  from V2RETAIL.BRONZE.HRMS_LOCATION_MASTER where coalesce("IsDeleted", false) = false group by 1
),
g as (
  select e.*, lp.LAST_PUNCH_DATE, lp.PUNCH_ST_CD, coalesce(pl.LOC_NAME, lp.PUNCH_LOC) as PUNCH_LOC_NAME,
         case when lp.LAST_PUNCH_DATE is null then 1 when lp.PUNCH_ST_CD is null then 2 when lp.PUNCH_ST_CD = e.ST_CD then 3 else 4 end as GAP_K
  from emp_all e
  left join lp on lp.ECODE = e.ECODE
  left join loc pl on pl.ST_CD = lp.PUNCH_ST_CD
  where e.IS_ACTIVE and e.ECODE <> e.ST_CD
)
select row_number() over (order by g.GAP_K desc, g.DOJ desc nulls last, g.ECODE)          as S_N,
       g.ECODE                                                                         as EMP_ID,
       g.EMP_NAME,
       g.DEPT                                                                          as DEPARTMENT,
       g.DESG                                                                          as DESIGNATION,
       g.DOJ,
       datediff(day, g.DOJ, convert_timezone('Asia/Kolkata', current_timestamp())::date) as AGING,
       g.RH_ECODE                                                                      as REPORTING_EMP_ID,
       rh.RH_NAME                                                                      as REPORTING_MANAGER,
       r.LOC_TYPE,
       g.ST_CD                                                                         as JOINED_LOCATION,
       coalesce(r.ST_NAME, g.LOC_NAME)                                                 as JOINED_LOCATION_NAME,
       r.TERRITORY,
       r.ZONE,
       r.CLUSTER,
       r.NEW_ST_OP_MONTH                                                               as ST_OP_MONTH,
       r.NEW_ST_OP_DATE                                                                as ST_OP_DATE,
       decode(r.ST_STATUS, 'Active', 'ACTIVE', 'Upcoming', 'UPC', 'Closed', 'CLOSED', upper(r.ST_STATUS)) as STORE_STATUS,
       g.LAST_PUNCH_DATE,
       g.PUNCH_ST_CD                                                                   as LAST_PUNCH_LOCATION_CODE,
       g.PUNCH_LOC_NAME                                                                as LAST_PUNCH_LOCATION_NAME,
       decode(g.GAP_K, 1, 'Last Date Missing', 2, 'ST Code Not Available', 3, 'TRUE', 'FALSE')                   as LOCATION_GAP,
       decode(g.GAP_K, 1, 'Last Date Missing', 2, 'ST Code Not Available', 3, 'Joined Location', 'Other Location') as LOCATION_GAP_STATUS,
       decode(g.GAP_K, 1, 'Check Last Punch Date', 2, 'Update Store Code', 3, 'No Action Required', 'Verify / Approval Required') as ACTION_REQUIRED,
       decode(g.GAP_K, 1, 'Last Punch Date Not Available', 2, 'Store Code Not Available', 3, 'Employee punched at joined location',
              'Employee punched at other location')                                    as REMARK,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz           as LAST_REFRESHED
from g
join V2RETAIL.PULSE.HR_RETAIL_EXP r on r.ST_CD = g.ST_CD
left join rh on rh.ECODE = g.RH_ECODE;

grant select on view V2RETAIL.PULSE.V_HR_PUNCH_LOCATION_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_HR_PUNCH_LOCATION_GAP to role PROGRAMMER_DEV_ROLE;
