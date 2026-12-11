-- 10-Dec-2026 (user: "create one report"): the 3 sheets of the SECOND ATTENDANCE REPORT in ONE list, SECTION column:
-- A. ROLE-WISE / B. DEPARTMENT-WISE (Summary sheet), C. PROCESS-WISE (Process-wise Summary), D. DETAIL (process x role, Detail Report sheet).
create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_ALL copy grants as
with u as (
  select REPORT_DATE, SITE, SECTION, SORT_KEY, iff(SECTION like 'B%', NAME, null) DEPT, null PROCESS, iff(SECTION like 'A%', NAME, iff(NAME = 'TOTAL', 'TOTAL', null)) ROLE,
    NO_OF_PROCESSES, BGT_V2, BGT_CONT, BGT_TTL, ACT_V2, ACT_CONT, ACT_TTL, TD_V2, TD_CONT, TD_TTL, null::number SE, AS_OF_IST
  from V2RETAIL.PULSE.V_DC_SECOND_ATT_SUMMARY
  union all
  select REPORT_DATE, SITE, 'C. PROCESS-WISE', 2000 + SORT_NO, DEPT, PROCESS, null, null,
    BGT_V2, BGT_CONT, BGT_TTL, ACT_V2, ACT_CONT, ACT_TTL, TD_V2, TD_CONT, TD_TTL, null, AS_OF_IST
  from V2RETAIL.PULSE.V_DC_SECOND_ATT_PROCESS
  union all
  select REPORT_DATE, SITE, 'D. DETAIL', 3000 + SORT_NO * 10 + ROLE_ORDER, DEPT, PROCESS, ROLE, null,
    BGT_V2, BGT_CONT, BGT_TTL, ACT_V2, ACT_CONT, ACT_TTL, TD_V2, TD_CONT, TD_TTL, SE, AS_OF_IST
  from V2RETAIL.PULSE.V_DC_SECOND_ATT_ROLE)
select REPORT_DATE, SITE, SECTION, SORT_KEY, DEPT, PROCESS, ROLE, NO_OF_PROCESSES,
  BGT_V2, BGT_CONT, BGT_TTL, ACT_V2, ACT_CONT, ACT_TTL, TD_V2, TD_CONT, TD_TTL,
  ACT_TTL - TD_TTL as ABSENT, round(TD_TTL * 100 / nullif(ACT_TTL, 0), 1) as ATT_PCT, BGT_TTL - TD_TTL as SHORT_EXCESS,
  round(ACT_TTL * 100 / nullif(BGT_TTL, 0), 1) as FILL_PCT,
  case when BGT_TTL = 0 and ACT_TTL = 0 and TD_TTL = 0 then 'No Data' when BGT_TTL - TD_TTL > 0 then 'Short' when BGT_TTL - TD_TTL < 0 then 'Excess' else 'On Budget' end as STATUS,
  SE, AS_OF_IST
from u;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_ALL to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_ALL to role PROGRAMMER_DEV_ROLE;
