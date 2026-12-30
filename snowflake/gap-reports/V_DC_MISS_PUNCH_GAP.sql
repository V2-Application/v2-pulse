-- SECOND ATTENDANCE REPORT folder - MISS PUNCH GAP (29-Dec-2026, "MISS PUNCH GAP REPORT, same for this report in same folder"):
-- one row per RDC employee-day that HRMS marks as a miss punch (PULSE.HR_ATTENDANCE_DAILY MIS = 1, status MIS: a single
-- punch, no punch-out). RDC sites = the sites of GOLD.DC_SECOND_ATTENDANCE_REPORT (DH24, DW01, DK04).
-- MONTH_MISS_PUNCHES = the employee's miss punch days in that month (repeat offenders).
-- Never put a semicolon in a comment here: the generator splits this file on it.
create or replace view V2RETAIL.PULSE.V_DC_MISS_PUNCH_GAP
  COMMENT='RDC MISS PUNCH GAP: HRMS employee-days at the RDC sites with a miss punch (PULSE.HR_ATTENDANCE_DAILY MIS = 1), + EMP, EMP_TYPE, MONTH_MISS_PUNCHES, LAST_REFRESHED'
as
select a.ATTENDANCE_DATE, a.LOC_CD as SITE, a.LOCATION, a.E_CODE, a.NAME, a.E_CODE || ' - ' || coalesce(a.NAME, '') as EMP,
       iff(a.DEPARTMENT ilike '%CONTRACT%', 'CONTRACT', 'V2') as EMP_TYPE, a.DEPARTMENT, a.DESIGNATION, a.SHIFT,
       a.ATTENDANCE_STATUS, a.PUNCH_IN as PUNCH_TIME, a.VALID_PUNCHES, a.PUNCH_SOURCE, a.PUNCH_LOCATION,
       count(*) over (partition by a.E_CODE, date_trunc('month', a.ATTENDANCE_DATE)) as MONTH_MISS_PUNCHES,
       a.LOC_CD || '|' || a.ATTENDANCE_DATE as SITE_DAY, a.REFRESHED_AT,
       to_varchar(max(a.REFRESHED_AT) over (), 'DD-MM-YYYY HH24:MI') || ' (HRMS)' as LAST_REFRESHED
from V2RETAIL.PULSE.HR_ATTENDANCE_DAILY a
where a.MIS = 1 and a.LOC_CD in (select distinct SITE from V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT);
