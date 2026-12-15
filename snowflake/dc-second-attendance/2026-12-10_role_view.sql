-- 10-Dec-2026: dashboard data for the SECOND ATTENDANCE REPORT (dataset dc_second_att): one row per date x site x process x role.
-- ABSENT and SHORT_EXCESS are per row, so they add up like the Summary sheet.
create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_ROLE copy grants as
select REPORT_DATE, SITE, SORT_NO, DEPT, PROCESS, ROLE_ORDER, replace(ROLE, '_', ' ') as ROLE,
  BGT_V2, BGT_CONT, BGT_TTL, ACT_V2, ACT_CONT, ACT_TTL, TD_V2, TD_CONT, TD_TTL,
  ACT_TTL - TD_TTL as ABSENT, BGT_TTL - TD_TTL as SHORT_EXCESS, SE, AS_OF_IST
from V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT where SORT_NO <> 999;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_ROLE to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_ROLE to role PROGRAMMER_DEV_ROLE;
