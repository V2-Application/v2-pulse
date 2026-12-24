-- V2RETAIL.PULSE.RS_KRA_TABS: the KRA planned blocks (PULSE.RS_KRA_PLANNED_BLOCKS, load_rs_kra.py) with the tab each row shows on
-- in the one report "KRA - ALL DEPARTMENTS" (/scm-master/rs-kra-all, load_scm_masters.py RS_KRA_ALL).
-- 24-Dec-2026 (V64150: "IN ONE REPORT SHOW ALL THESE REPORTS AS TABS AND THE NO DUPLICATE EMPLOYEES IN EACH, NO DUPLICATE ROWS ALSO IN
-- EACH TAB"; answers: a person only in their own tab, their department tasks moved into it, same task once):
--   TAB   a department (All Planned Blocks' DEPARTMENT), or a person's own sheet (MOHIT SINGHAL SUPPORT HEAD / DINESH PRASAD RETAIL
--         SUPPORT / AJAY KUMAR ASSISTANT). Those three people's All Planned Blocks rows go to their own tab, so nobody is in two tabs
--         (RETAIL OPERATIONS had only Mohit Singhal and Ajay Kumar, RETAIL SUPPORT only Dinesh Prasad: those tabs are gone).
--   rows  one per TAB x CANDIDATE x task title: the person's own sheet first, then All Planned Blocks (the same title once).
--   ROW_SEQ  the row order in its tab (own sheet rows first, each in its Excel order).
-- Idempotent (create or replace).
create or replace view V2RETAIL.PULSE.RS_KRA_TABS
  comment = 'V2Pulse KRA - ALL DEPARTMENTS (Retail Support > Y/N, /scm-master/rs-kra-all): RS_KRA_PLANNED_BLOCKS with its TAB, a person in one tab only, one row per tab x candidate x task title. snowflake/scm-masters/rs_kra_tabs_view.sql'
as
with p (CAND, TAB) as (
  select * from values ('MOHIT SINGHAL', 'MOHIT SINGHAL SUPPORT HEAD'), ('DINESH PRASAD', 'DINESH PRASAD RETAIL SUPPORT'),
                       ('AJAY KUMAR', 'AJAY KUMAR ASSISTANT')
),
b as (
  select coalesce(p.TAB, iff(k.SHEET = 'ALL PLANNED BLOCKS', upper(trim(k.DEPARTMENT)), k.SHEET)) as TAB,
         iff(k.SHEET = 'ALL PLANNED BLOCKS', 1, 0) as SRC_ORD, k.*
  from V2RETAIL.PULSE.RS_KRA_PLANNED_BLOCKS k
  left join p on p.CAND = upper(trim(k.CANDIDATE))
)
select TAB,
       row_number() over (partition by TAB order by b.SRC_ORD, b.ROW_SEQ) as ROW_SEQ,
       CANDIDATE, PRIORITY, PLAN_DATE, START_TIME, END_TIME, TITLE, TASK_TYPE, LOCATION, DEPARTMENT, SUB_DEPARTMENT, KRA,
       FREQUENCY, FREQUENCY_DAY, BUDGETED_QUANTITY, SHEET, LAST_REFRESHED
from b
qualify row_number() over (partition by TAB, upper(trim(CANDIDATE)), upper(trim(TITLE)) order by b.SRC_ORD, b.ROW_SEQ) = 1;

grant select on view V2RETAIL.PULSE.RS_KRA_TABS to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.RS_KRA_TABS to role PROGRAMMER_DEV_ROLE;

-- first made as PULSE.V_RS_KRA_TABS (24-Dec-2026); scm_masters._OWN_TABLE reads PULSE.RS_KRA_* only, so renamed:
drop view if exists V2RETAIL.PULSE.V_RS_KRA_TABS;
