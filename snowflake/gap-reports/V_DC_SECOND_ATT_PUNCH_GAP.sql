-- SECOND ATTENDANCE REPORT - GAP (29-Dec-2026, "PUNCHING DONE BUT SECONDARY ATTENDANCE PENDING"): per RDC site x date, the
-- employees with an HRMS biometric punch (PULSE.HR_ATTENDANCE_DAILY, VALID_PUNCHES > 0, every DC employee, V2 + contract)
-- vs the employees present in the DC Ops second attendance (GOLD.DC_SECOND_ATTENDANCE_REPORT TD TTL). Gap = punched > present.
-- DC Ops gives only counts (no employee codes) and its departments differ from the HRMS ones, so the gap is site x day.
-- NO_SECTION_ACT = DC Ops line NO HOME SECTION (on roll, not on a line today), left out of the SECOND ATTENDANCE REPORT itself.
-- Never put a semicolon in a comment here: the generator splits this file on it.
create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_PUNCH_GAP
  COMMENT='SECOND ATTENDANCE GAP - punching done but second attendance pending: RDC site x date, HRMS punched employees (PULSE.HR_ATTENDANCE_DAILY) vs DC Ops second attendance present (GOLD.DC_SECOND_ATTENDANCE_REPORT TD TTL), rows with PENDING > 0'
as
with s as (
  select REPORT_DATE, SITE, sum(iff(SORT_NO <> 999, ACT_TTL, 0)) as SEC_ACT, sum(iff(SORT_NO = 999, ACT_TTL, 0)) as NO_SECTION_ACT,
         sum(TD_V2) as SEC_PRESENT_V2, sum(TD_CONT) as SEC_PRESENT_CONT, sum(TD_TTL) as SEC_PRESENT, max(AS_OF_IST) as SEC_AS_OF_IST
  from V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT group by 1, 2
), h as (
  select ATTENDANCE_DATE, LOC_CD, count(distinct E_CODE) as HRMS_EMPS,
         count(distinct iff(VALID_PUNCHES > 0, E_CODE, null)) as PUNCHED,
         count(distinct iff(VALID_PUNCHES > 0 and MIS = 1, E_CODE, null)) as MIS_PUNCH, max(REFRESHED_AT) as HRMS_REFRESHED_AT
  from V2RETAIL.PULSE.HR_ATTENDANCE_DAILY
  where LOC_CD in (select distinct SITE from V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT) group by 1, 2
)
select s.REPORT_DATE, s.SITE, s.SITE || '|' || s.REPORT_DATE as SITE_DAY, h.HRMS_EMPS, h.PUNCHED, h.MIS_PUNCH, s.SEC_ACT, s.NO_SECTION_ACT,
       s.SEC_PRESENT_V2, s.SEC_PRESENT_CONT, s.SEC_PRESENT,
       h.PUNCHED - s.SEC_PRESENT as PENDING, round((h.PUNCHED - s.SEC_PRESENT) * 100 / nullif(h.PUNCHED, 0), 1) as PENDING_PCT,
       s.SEC_AS_OF_IST, h.HRMS_REFRESHED_AT,
       to_varchar(h.HRMS_REFRESHED_AT, 'DD-MM-YYYY HH24:MI') || ' (HRMS) / ' || to_varchar(s.SEC_AS_OF_IST, 'DD-MM-YYYY HH24:MI') || ' (DC Ops)' as LAST_REFRESHED
from s join h on h.ATTENDANCE_DATE = s.REPORT_DATE and h.LOC_CD = s.SITE
where h.PUNCHED > s.SEC_PRESENT;
