-- SECOND ATTENDANCE REPORT - GAP (29-Dec-2026, "DEPT BGT VS ACT MP DIFF"): departments (REPORT DATE x SITE x DEPT, section
-- B. DEPARTMENT-WISE) whose actual manpower (ACT TTL, on roll) is not equal to the budget manpower (BGT TTL, blank = 0).
-- GAP TYPE: SHORT (ACT < BGT) / EXCESS (ACT > BGT) / NO BUDGET (no BGT, ACT > 0).
-- V_DC_SECOND_ATT_ROLE_GAP = the dashboard rows (process x role) of the gap departments.
-- V_DC_SECOND_ATT_GAP = the report rows (department line + its process and detail lines) of the gap departments.
-- Never put a semicolon in a comment here: the generator splits this file on it.
create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_DEPT_GAP
  COMMENT='SECOND ATTENDANCE GAP keys: department-days (date x site x dept) with ACT TTL <> BGT TTL (blank BGT = 0), + DEPT_BGT, DEPT_ACT, DEPT_DIFF (ACT - BGT), GAP_TYPE'
as
select REPORT_DATE, SITE, DEPT, coalesce(BGT_TTL, 0) as DEPT_BGT, coalesce(ACT_TTL, 0) as DEPT_ACT,
       coalesce(ACT_TTL, 0) - coalesce(BGT_TTL, 0) as DEPT_DIFF,
       case when coalesce(BGT_TTL, 0) = 0 then 'NO BUDGET' when coalesce(ACT_TTL, 0) < BGT_TTL then 'SHORT' else 'EXCESS' end as GAP_TYPE
from V2RETAIL.PULSE.V_DC_SECOND_ATT_ALL
where SECTION like 'B%' and DEPT <> 'TOTAL' and coalesce(ACT_TTL, 0) <> coalesce(BGT_TTL, 0);

create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_ROLE_GAP
  COMMENT='SECOND ATTENDANCE GAP (dashboard): PULSE.V_DC_SECOND_ATT_ROLE rows of department-days with ACT MP <> BGT MP, + MP_DIFF (row ACT - BGT), DEPT_BGT, DEPT_ACT, DEPT_DIFF, GAP_TYPE'
as
select r.*, coalesce(r.ACT_TTL, 0) - coalesce(r.BGT_TTL, 0) as MP_DIFF, g.DEPT_BGT, g.DEPT_ACT, g.DEPT_DIFF, g.GAP_TYPE
from V2RETAIL.PULSE.V_DC_SECOND_ATT_ROLE r
join V2RETAIL.PULSE.V_DC_SECOND_ATT_DEPT_GAP g on g.REPORT_DATE = r.REPORT_DATE and g.SITE = r.SITE and g.DEPT = r.DEPT;

create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_GAP
  COMMENT='SECOND ATTENDANCE GAP (detailed): PULSE.V_DC_SECOND_ATT_ALL department, process and detail lines of department-days with ACT MP <> BGT MP, + DEPT_BGT, DEPT_ACT, DEPT_DIFF, GAP_TYPE'
as
select a.*, g.DEPT_BGT, g.DEPT_ACT, g.DEPT_DIFF, g.GAP_TYPE
from V2RETAIL.PULSE.V_DC_SECOND_ATT_ALL a
join V2RETAIL.PULSE.V_DC_SECOND_ATT_DEPT_GAP g on g.REPORT_DATE = a.REPORT_DATE and g.SITE = a.SITE and g.DEPT = a.DEPT
where a.SECTION not like 'A%';
