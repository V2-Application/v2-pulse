-- B&M > TASK TRACKER: TASK TRACKER - CURRENT STATUS REPORT (ASSIGNED BY RAM SIR) as it is, V2Pulse page /task-tracker-ram-sir
-- (pulse/modules/bmtt.py, spec pulse/modules/bmtt_spec.json). 16-Dec-2026.
-- The workbook "TASK TRACKER- CURRENT STATUS REPORT-<date>-ASSINGED BY RAM SIR.xlsb", rebuilt from the Karma app every day:
--   DETAIL SHEET      every task Ram sir (V00001) assigned to the B&M dept that is not Completed, one line per assignee, oldest first
--   DONE              the Completed ones
--   SUMMARY           a line per DETAIL line: DATE / ASSIGNED TO DEPT / NAME from the FIRST DETAIL line with the same task text
--                     (the Excel's VLOOKUP on the task text), AGEING = report date - DATE, then COUNTIFS of DETAIL lines with that
--                     task text and assigned-by name per status; TTL = their sum; STATUS = PENDING when any status other than
--                     Completed has a count, else DONE
--   EMP WISE SUMMARY  per ASSIGNED TO NAME + DEPT (order of first DETAIL line): DETAIL lines, and those with TASK AGEING > 7 / 30 / 90;
--                     a TOTAL line first (the Excel's SUM row)
-- Source: V2RETAIL.KARMA.TASKS_REPORT (Karma sync ~04:10 IST), lines with an assignee name and dept only (the Excel has none without; Karma has
-- 93 DELETED Jan-Mar 2026 lines with no assignee and 7 store-code lines with no dept). Blank text = '-' as in the Excel. AS_OF = the IST date of the build.
--   GAP               (TASK TRACKER GAP REPORT, all Karma tasks, not only Ram sir's) a line per assignee (DEPT > EMP) with an open task
--                     or a completion in the last 30 days, kept when any factor fails: OVERAGING > 0, PENDING > 0, open tasks with
--                     TASK AGEING > 7 > 0, or no completion in L7D. Each factor as TTL / L7D / L30D columns (L7D / L30D by task DATE;
--                     COMPLETED by ACTION DATE, L7D / L30D only), then one Y / N column per factor (+ NO COMPLETION L30D).
--                     Open = Pending / WIP / Overaging / Hold / Reopen / Planned (as the CMD deck). A TOTAL line first (Y counts).
-- Note (16-Dec-2026): KARMA.TASKS_REPORT has Completed tasks only for tasks CREATED up to 16-Jun-2026 (company-wide; their completion
-- ACTION DATE runs to Dec), so DONE and COMPLETED L7D are short until the Karma feed brings later Completed tasks; nothing here
-- needs to change when it does.
-- Run as DATA_PLATFORM_ADMIN (owner of V2RETAIL.PULSE).
use role DATA_PLATFORM_ADMIN;

create table if not exists V2RETAIL.PULSE.BMTT_DETAIL (ROW_NO number(10,0), C001 float, C002 date, C003 varchar, C004 varchar, C005 varchar, C006 varchar, C007 varchar, C008 varchar, C009 varchar, C010 varchar, C011 varchar, C012 varchar, C013 varchar, C014 varchar, C015 varchar, C016 float, C017 varchar, C018 varchar, C019 varchar, C020 varchar, C021 varchar);
create table if not exists V2RETAIL.PULSE.BMTT_DETAIL_H (AS_OF date, ROW_NO number(10,0), C001 float, C002 date, C003 varchar, C004 varchar, C005 varchar, C006 varchar, C007 varchar, C008 varchar, C009 varchar, C010 varchar, C011 varchar, C012 varchar, C013 varchar, C014 varchar, C015 varchar, C016 float, C017 varchar, C018 varchar, C019 varchar, C020 varchar, C021 varchar);
create table if not exists V2RETAIL.PULSE.BMTT_DONE like V2RETAIL.PULSE.BMTT_DETAIL;
create table if not exists V2RETAIL.PULSE.BMTT_DONE_H like V2RETAIL.PULSE.BMTT_DETAIL_H;
create table if not exists V2RETAIL.PULSE.BMTT_SUMMARY (ROW_NO number(10,0), C001 float, C002 date, C003 float, C004 varchar, C005 varchar, C006 varchar, C007 varchar, C008 varchar, C009 varchar, C010 varchar, C011 float, C012 varchar, C013 float, C014 float, C015 float, C016 float, C017 float, C018 float, C019 float, C020 float);
create table if not exists V2RETAIL.PULSE.BMTT_SUMMARY_H (AS_OF date, ROW_NO number(10,0), C001 float, C002 date, C003 float, C004 varchar, C005 varchar, C006 varchar, C007 varchar, C008 varchar, C009 varchar, C010 varchar, C011 float, C012 varchar, C013 float, C014 float, C015 float, C016 float, C017 float, C018 float, C019 float, C020 float);
create table if not exists V2RETAIL.PULSE.BMTT_EMP (ROW_NO number(10,0), C001 varchar, C002 varchar, C003 float, C004 float, C005 float, C006 float);
create table if not exists V2RETAIL.PULSE.BMTT_EMP_H (AS_OF date, ROW_NO number(10,0), C001 varchar, C002 varchar, C003 float, C004 float, C005 float, C006 float);
create table if not exists V2RETAIL.PULSE.BMTT_GAP (ROW_NO number(10,0), C001 varchar, C002 varchar, C003 varchar, C004 float, C005 float, C006 float, C007 float, C008 float, C009 float, C010 float, C011 float, C012 float, C013 float, C014 float, C015 float, C016 varchar, C017 varchar, C018 varchar, C019 varchar, C020 varchar);
create table if not exists V2RETAIL.PULSE.BMTT_GAP_H (AS_OF date, ROW_NO number(10,0), C001 varchar, C002 varchar, C003 varchar, C004 float, C005 float, C006 float, C007 float, C008 float, C009 float, C010 float, C011 float, C012 float, C013 float, C014 float, C015 float, C016 varchar, C017 varchar, C018 varchar, C019 varchar, C020 varchar);
create table if not exists V2RETAIL.PULSE.BMTT_META (AS_OF date, MTD_FROM date, MTD_DAYS number(4,0), BUILT_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.BMTT_META_H (AS_OF date, MTD_FROM date, MTD_DAYS number(4,0), BUILT_AT timestamp_ntz);

create or replace procedure V2RETAIL.PULSE.SP_BMTT_BUILD()
returns varchar
language sql
comment = 'B&M > TASK TRACKER: TASK TRACKER - CURRENT STATUS REPORT (ASSIGNED BY RAM SIR) as it is (V2Pulse /task-tracker-ram-sir): BMTT_DETAIL / DONE / SUMMARY / EMP from KARMA.TASKS_REPORT, tasks assigned by V00001 to the B&M dept. deploy/bmtt_build.sql.'
execute as owner
as
$$
declare
  rd date;
  n_det integer;
  n_done integer;
begin
  rd := convert_timezone('Asia/Kolkata', current_timestamp())::date;
  begin transaction;
  -- DETAIL SHEET (not Completed) and DONE (Completed): the Karma task report's columns, in the Excel's order
  delete from V2RETAIL.PULSE.BMTT_DETAIL;
  insert into V2RETAIL.PULSE.BMTT_DETAIL
    select row_number() over (order by D, t."task_number", t."ASSIGNED TO NAME", t."row_id") ROW_NO,
           row_number() over (order by D, t."task_number", t."ASSIGNED TO NAME", t."row_id") C001, D C002,
           coalesce(nullif(trim(t."MTH"), ''), '-'), coalesce(nullif(trim(t."TASK TYPE"), ''), '-'), coalesce(nullif(trim(t."SOURCE TYPE"), ''), '-'),
           coalesce(nullif(trim(t."ASSIGNED BY NAME"), ''), '-'), coalesce(nullif(trim(t."ASSIGNED BY DEPT"), ''), '-'),
           coalesce(nullif(trim(t."ASSIGNEDBYEMAIL"), ''), '-'), coalesce(nullif(trim(t."ASSIGNED BY ECODE"), ''), '-'),
           coalesce(nullif(trim(t."TASK"), ''), '-'), coalesce(nullif(trim(t."ASSIGNED TO DEPT"), ''), '-'),
           coalesce(nullif(trim(t."ASSIGNED TO NAME"), ''), '-'), coalesce(nullif(trim(t."ASSIGNED TO EMAIL"), ''), '-'),
           coalesce(nullif(trim(t."ASSIGNED TO ECODE"), ''), '-'),
           coalesce(to_varchar(try_to_date(nullif(trim(t."ACTION DATE"), ''), 'DD-MM-YYYY'), 'DD-Mon-YY'), nullif(trim(t."ACTION DATE"), ''), '-'),
           t."TASK AGEING", coalesce(nullif(trim(t."STATUS NAME"), ''), '-'), coalesce(nullif(trim(t."REMARKS"), ''), '-'),
           coalesce(nullif(trim(t."HL"), ''), '-'), coalesce(nullif(trim(t."PROJECT"), ''), '-'), coalesce(nullif(trim(t."DESCRIPTION"), ''), '-')
    from (select r.*, try_to_date(r."DATE", 'DD-MM-YYYY') D from V2RETAIL.KARMA.TASKS_REPORT r
          where r."ASSIGNED BY ECODE" = 'V00001' and coalesce(r."STATUS NAME", '') <> 'Completed'
            and nullif(trim(r."ASSIGNED TO NAME"), '') is not null and upper(trim(r."ASSIGNED TO DEPT")) = 'B&M') t;
  n_det := sqlrowcount;
  delete from V2RETAIL.PULSE.BMTT_DONE;
  insert into V2RETAIL.PULSE.BMTT_DONE
    select row_number() over (order by D, t."task_number", t."ASSIGNED TO NAME", t."row_id") ROW_NO,
           row_number() over (order by D, t."task_number", t."ASSIGNED TO NAME", t."row_id") C001, D C002,
           coalesce(nullif(trim(t."MTH"), ''), '-'), coalesce(nullif(trim(t."TASK TYPE"), ''), '-'), coalesce(nullif(trim(t."SOURCE TYPE"), ''), '-'),
           coalesce(nullif(trim(t."ASSIGNED BY NAME"), ''), '-'), coalesce(nullif(trim(t."ASSIGNED BY DEPT"), ''), '-'),
           coalesce(nullif(trim(t."ASSIGNEDBYEMAIL"), ''), '-'), coalesce(nullif(trim(t."ASSIGNED BY ECODE"), ''), '-'),
           coalesce(nullif(trim(t."TASK"), ''), '-'), coalesce(nullif(trim(t."ASSIGNED TO DEPT"), ''), '-'),
           coalesce(nullif(trim(t."ASSIGNED TO NAME"), ''), '-'), coalesce(nullif(trim(t."ASSIGNED TO EMAIL"), ''), '-'),
           coalesce(nullif(trim(t."ASSIGNED TO ECODE"), ''), '-'),
           coalesce(to_varchar(try_to_date(nullif(trim(t."ACTION DATE"), ''), 'DD-MM-YYYY'), 'DD-Mon-YY'), nullif(trim(t."ACTION DATE"), ''), '-'),
           t."TASK AGEING", coalesce(nullif(trim(t."STATUS NAME"), ''), '-'), coalesce(nullif(trim(t."REMARKS"), ''), '-'),
           coalesce(nullif(trim(t."HL"), ''), '-'), coalesce(nullif(trim(t."PROJECT"), ''), '-'), coalesce(nullif(trim(t."DESCRIPTION"), ''), '-')
    from (select r.*, try_to_date(r."DATE", 'DD-MM-YYYY') D from V2RETAIL.KARMA.TASKS_REPORT r
          where r."ASSIGNED BY ECODE" = 'V00001' and r."STATUS NAME" = 'Completed'
            and nullif(trim(r."ASSIGNED TO NAME"), '') is not null and upper(trim(r."ASSIGNED TO DEPT")) = 'B&M') t;
  n_done := sqlrowcount;
  -- SUMMARY: a line per DETAIL line (Excel: VLOOKUP of the task text = its FIRST DETAIL line; COUNTIFS task text + assigned by + status)
  delete from V2RETAIL.PULSE.BMTT_SUMMARY;
  insert into V2RETAIL.PULSE.BMTT_SUMMARY
    with d as (select ROW_NO, upper(C010) TK, upper(C006) BY_NM, C010, C017 from V2RETAIL.PULSE.BMTT_DETAIL),
    f as (select * from V2RETAIL.PULSE.BMTT_DETAIL qualify row_number() over (partition by upper(C010) order by ROW_NO) = 1),
    c as (select TK, BY_NM,
                 count_if(upper(C017) = 'COMPLETED') N_COMP, count_if(upper(C017) = 'DELEGATE') N_DEL, count_if(upper(C017) = 'PENDING') N_PEND,
                 count_if(upper(C017) = 'WIP') N_WIP, count_if(upper(C017) = 'HOLD') N_HOLD, count_if(upper(C017) = 'CLOSED') N_CLOSED,
                 count_if(upper(C017) = 'OVERAGING') N_OVER, count_if(upper(C017) = 'PLANNED') N_PLAN
          from d group by 1, 2)
    select d.ROW_NO, d.ROW_NO C001, f.C002, datediff('day', f.C002, :rd) C003, f.C003 C004, f.C004 C005, f.C005 C006, f.C006 C007,
           f.C011 C008, f.C012 C009, d.C010 C010,
           c.N_COMP + c.N_DEL + c.N_PEND + c.N_WIP + c.N_HOLD + c.N_CLOSED + c.N_OVER + c.N_PLAN C011,
           iff(c.N_DEL + c.N_PEND + c.N_WIP + c.N_HOLD + c.N_CLOSED + c.N_OVER + c.N_PLAN > 0, 'PENDING', 'DONE') C012,
           c.N_COMP, c.N_DEL, c.N_PEND, c.N_WIP, c.N_HOLD, c.N_CLOSED, c.N_OVER, c.N_PLAN
    from d join f on upper(f.C010) = d.TK
    left join c on c.TK = d.TK and c.BY_NM = upper(f.C006);
  -- EMP WISE SUMMARY: TOTAL first, then a line per assignee + dept in the order of their first DETAIL line
  delete from V2RETAIL.PULSE.BMTT_EMP;
  insert into V2RETAIL.PULSE.BMTT_EMP
    select 0, 'TOTAL', null, count(*), count_if(C016 > 7), count_if(C016 > 30), count_if(C016 > 90) from V2RETAIL.PULSE.BMTT_DETAIL
    union all
    select row_number() over (order by min(ROW_NO)), C012, C011, count(*), count_if(C016 > 7), count_if(C016 > 30), count_if(C016 > 90)
    from V2RETAIL.PULSE.BMTT_DETAIL group by C012, C011;
  -- GAP: all Karma tasks, a line per assignee that fails any factor (see the header). Windows: L7D = task DATE (or, for
  -- COMPLETED, ACTION DATE) in the 7 days up to AS_OF, L30D = the 30 days up to AS_OF; TTL = every open task.
  delete from V2RETAIL.PULSE.BMTT_GAP;
  insert into V2RETAIL.PULSE.BMTT_GAP
    with t as (
      select upper(trim(r."ASSIGNED TO ECODE")) EC, trim(r."ASSIGNED TO NAME") NM, trim(r."ASSIGNED TO DEPT") DP, r."created_at" CA,
             r."STATUS NAME" ST, r."TASK AGEING" AG, try_to_date(r."DATE", 'DD-MM-YYYY') TD,
             try_to_date(nullif(trim(r."ACTION DATE"), ''), 'DD-MM-YYYY') AD,
             r."STATUS NAME" in ('Pending', 'WIP', 'Overaging', 'Hold', 'Reopen', 'Planned') IS_OPEN
      from V2RETAIL.KARMA.TASKS_REPORT r
      where nullif(trim(r."ASSIGNED TO ECODE"), '') is not null),
    w as (select *, TD between dateadd('day', -6, :rd) and :rd T7, TD between dateadd('day', -29, :rd) and :rd T30,
                 AD between dateadd('day', -6, :rd) and :rd A7, AD between dateadd('day', -29, :rd) and :rd A30 from t),
    e as (
      select EC, max_by(NM, CA) NM, coalesce(nullif(max_by(DP, CA), ''), '-') DP, count_if(IS_OPEN) N_OPEN,
             count_if(ST = 'Overaging') O_T, count_if(ST = 'Overaging' and T7) O_7, count_if(ST = 'Overaging' and T30) O_30,
             count_if(ST = 'Pending') P_T, count_if(ST = 'Pending' and T7) P_7, count_if(ST = 'Pending' and T30) P_30,
             count_if(IS_OPEN and AG > 7) A_T, count_if(IS_OPEN and AG > 7 and T7) A_7, count_if(IS_OPEN and AG > 7 and T30) A_30,
             count_if(ST = 'Completed' and A7) C_7, count_if(ST = 'Completed' and A30) C_30
      from w group by EC),
    g as (select *, iff(O_T > 0, 'Y', 'N') G_O, iff(P_T > 0, 'Y', 'N') G_P, iff(A_T > 0, 'Y', 'N') G_A,
                 iff(C_7 = 0, 'Y', 'N') G_C7, iff(C_30 = 0, 'Y', 'N') G_C30
          from e where (N_OPEN > 0 or C_30 > 0) and (O_T > 0 or P_T > 0 or A_T > 0 or C_7 = 0))
    select 0, 'TOTAL', count(*) || ' emp', null, sum(N_OPEN), sum(O_T), sum(O_7), sum(O_30), sum(P_T), sum(P_7), sum(P_30),
           sum(A_T), sum(A_7), sum(A_30), sum(C_7), sum(C_30), to_varchar(count_if(G_O = 'Y')), to_varchar(count_if(G_P = 'Y')),
           to_varchar(count_if(G_A = 'Y')), to_varchar(count_if(G_C7 = 'Y')), to_varchar(count_if(G_C30 = 'Y')) from g
    union all
    select row_number() over (order by iff(DP = '-', 1, 0), DP, NM, EC), DP, EC, NM, N_OPEN, O_T, O_7, O_30, P_T, P_7, P_30,
           A_T, A_7, A_30, C_7, C_30, G_O, G_P, G_A, G_C7, G_C30 from g;
  delete from V2RETAIL.PULSE.BMTT_META;
  insert into V2RETAIL.PULSE.BMTT_META select :rd, date_trunc('month', :rd), datediff('day', date_trunc('month', :rd), :rd) + 1, current_timestamp()::timestamp_ntz;
  -- dated copies for the page's date picker (62 days kept)
  delete from V2RETAIL.PULSE.BMTT_DETAIL_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.BMTT_DETAIL_H select :rd, * from V2RETAIL.PULSE.BMTT_DETAIL;
  delete from V2RETAIL.PULSE.BMTT_DONE_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.BMTT_DONE_H select :rd, * from V2RETAIL.PULSE.BMTT_DONE;
  delete from V2RETAIL.PULSE.BMTT_SUMMARY_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.BMTT_SUMMARY_H select :rd, * from V2RETAIL.PULSE.BMTT_SUMMARY;
  delete from V2RETAIL.PULSE.BMTT_EMP_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.BMTT_EMP_H select :rd, * from V2RETAIL.PULSE.BMTT_EMP;
  delete from V2RETAIL.PULSE.BMTT_GAP_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.BMTT_GAP_H select :rd, * from V2RETAIL.PULSE.BMTT_GAP;
  delete from V2RETAIL.PULSE.BMTT_META_H where AS_OF = :rd or AS_OF < dateadd('day', -62, :rd);
  insert into V2RETAIL.PULSE.BMTT_META_H select * from V2RETAIL.PULSE.BMTT_META;
  commit;
  return 'report date ' || rd || ' | detail ' || n_det || ' | done ' || n_done;
end;
$$
;

grant select on table V2RETAIL.PULSE.BMTT_DETAIL to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_DETAIL_H to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_DONE to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_DONE_H to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_SUMMARY to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_SUMMARY_H to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_EMP to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_EMP_H to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_GAP to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_GAP_H to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_META to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.BMTT_META_H to role PULSE_SVC_ROLE;

-- Daily at 07:15 IST (V2Pulse rule: every report rebuilt before 07:30 IST), after the Karma sync (~04:10 IST).
create or replace task V2RETAIL.PULSE.TASK_BMTT_DAILY
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 15 7 * * * Asia/Kolkata'
  comment = 'B&M > TASK TRACKER: TASK TRACKER - CURRENT STATUS REPORT (ASSIGNED BY RAM SIR) (V2Pulse /task-tracker-ram-sir): PULSE.SP_BMTT_BUILD()'
as call V2RETAIL.PULSE.SP_BMTT_BUILD();
alter task V2RETAIL.PULSE.TASK_BMTT_DAILY resume;
-- first build: call V2RETAIL.PULSE.SP_BMTT_BUILD();
