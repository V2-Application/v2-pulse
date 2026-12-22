-- 06: BD ISSUE TRACKER and RESOLUTION TRACKER views for V2Pulse (applied 21-Dec-2026, live in V2RETAIL.PULSE).

-- 1. Issue tracker: the 2 BD issue sheets in one list (ISSUE TRACKER 14 rows + ISSUE TRACKER VIKRAM 5 rows).
--    The sheets have no status / closed date, so every issue counts as open; AGEING = days since raised (VIKRAM sheet only).
create or replace view V2RETAIL.PULSE.V_BD_ISSUE_TRACKER
comment = 'BD issue tracker: ISSUE TRACKER + ISSUE TRACKER VIKRAM sheets in one list (site, RM, issue type, remarks). Sheets have no status column. Added 2026-12-21.'
as
select 'ISSUE TRACKER' SOURCE_SHEET, upper(trim(BD_RM)) BD_RM, upper(trim(ST_CD)) ST_CD, ST_NM, upper(trim(ISSUE_TYPE)) ISSUE_TYPE,
       null::date ISSUE_RAISED_DATE, null::number AGEING_DAYS, ST_OPEN_DATE, REMARKS, LAST_REFRESHED
from V2RETAIL.PULSE.V_BDM_ISSUE_TRACKER__SHEET1 where ST_CD is not null or REMARKS is not null
union all
select 'ISSUE TRACKER VIKRAM', upper(trim(BD_RM)), upper(trim(ST_CD)), ST_NM, upper(trim(ISSUE_TYPE)),
       ISSUE_RAISED_DATE, datediff(day, ISSUE_RAISED_DATE, current_date()), null, REMARKS, LAST_REFRESHED
from V2RETAIL.PULSE.V_BDM_ISSUE_TRACKER_VIKRAM__SHEET1 where ST_CD is not null or REMARKS is not null;

-- 2. Resolution tracker: RESOLUTION TRACKER-2026 sheets ALL (current work, mostly WIP) + DONE (closed work) in one list.
--    GAP_FLAG: not DONE and budget close date passed = OVERDUE; DONE after the budget close date = CLOSED LATE.
create or replace view V2RETAIL.PULSE.V_BD_RESOLUTION_TRACKER
comment = 'BD resolution tracker 2026: sheets ALL + DONE in one list (work, owner, priority, budget vs actual dates, status, ageing) with an OVERDUE / CLOSED LATE flag. Added 2026-12-21.'
as
with t as (
  select 'ALL' SOURCE_SHEET, S_NO, DATE, DEPT, WORK_DESCRIPTION, PRIORITY, ASSIGNED_TO, null ACCOUNTABILITY, HL,
         BGT_ST_DT, ACT_ST_DT, BGT_CL_DT, try_to_date(ACT_CL_DT) ACT_CL_DT, WORK, upper(trim(STATUS)) STATUS, REMARKS, LAST_REFRESHED
  from V2RETAIL.PULSE.V_BDM_RESOLUTION_TRACKER_2026__ALL where WORK_DESCRIPTION is not null
  union all
  select 'DONE', S_NO, DATE, DEPT, WORK_DESCRIPTION, PRIORITY, ASSIGNED_TO, ACCOUNTIBILITY, HL,
         BGT_ST_DT, ACT_ST_DT, BGT_CL_DT, ACT_CL_DT, WORK, upper(trim(STATUS)), REMARKS, LAST_REFRESHED
  from V2RETAIL.PULSE.V_BDM_RESOLUTION_TRACKER_2026__DONE where WORK_DESCRIPTION is not null
)
select t.*,
       iff(STATUS = 'DONE', datediff(day, DATE, coalesce(ACT_CL_DT, current_date())), datediff(day, DATE, current_date())) AGEING_DAYS,
       iff(STATUS <> 'DONE' and BGT_CL_DT < current_date(), datediff(day, BGT_CL_DT, current_date()), null) DAYS_OVERDUE,
       case when STATUS <> 'DONE' and BGT_CL_DT < current_date() then 'OVERDUE'
            when STATUS = 'DONE' and ACT_CL_DT > BGT_CL_DT then 'CLOSED LATE'
            when STATUS <> 'DONE' then 'ON TIME (OPEN)' else 'CLOSED ON TIME' end GAP_FLAG
from t;
