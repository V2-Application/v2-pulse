-- 10-Dec-2026 (user): SECOND ATTENDANCE REPORT from Snowflake, format Desktop\SECOND ATTENDANCE REPORT DH24 2026-12-10.xlsx (DC Ops Portal),
-- source V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT (DC Ops att_summary_report, one row per date x site x process x role; user gave the table name).
-- Row 999 'NO HOME SECTION (not on a line today)' is left out (not in the format). Formulas as in the format:
--   ABSENT = ACT - TD, ATT % = TD / ACT, SHORT/EXCESS = BGT - TD, FILL % = ACT / BGT, STATUS Short (>0) / Excess (<0) / On Budget (0) / No Data (all 0).

-- 1. Detail Report sheet: dept x process, role blocks HEAD .. HELPER x (BGT / ACT. / TD PRESENT) x (V2 / CONT. / TTL) + S/E
create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_DETAIL copy grants as
select REPORT_DATE, SITE, SORT_NO, DEPT, PROCESS,
  sum(iff(ROLE = 'HEAD', BGT_V2, 0)) as HEAD_BGT_V2,
  sum(iff(ROLE = 'HEAD', BGT_CONT, 0)) as HEAD_BGT_CONT,
  sum(iff(ROLE = 'HEAD', BGT_TTL, 0)) as HEAD_BGT_TTL,
  sum(iff(ROLE = 'HEAD', ACT_V2, 0)) as HEAD_ACT_V2,
  sum(iff(ROLE = 'HEAD', ACT_CONT, 0)) as HEAD_ACT_CONT,
  sum(iff(ROLE = 'HEAD', ACT_TTL, 0)) as HEAD_ACT_TTL,
  sum(iff(ROLE = 'HEAD', TD_V2, 0)) as HEAD_TD_V2,
  sum(iff(ROLE = 'HEAD', TD_CONT, 0)) as HEAD_TD_CONT,
  sum(iff(ROLE = 'HEAD', TD_TTL, 0)) as HEAD_TD_TTL,
  sum(iff(ROLE = 'HEAD', SE, 0)) as HEAD_SE,
  sum(iff(ROLE = 'ASST_HEAD', BGT_V2, 0)) as ASST_HEAD_BGT_V2,
  sum(iff(ROLE = 'ASST_HEAD', BGT_CONT, 0)) as ASST_HEAD_BGT_CONT,
  sum(iff(ROLE = 'ASST_HEAD', BGT_TTL, 0)) as ASST_HEAD_BGT_TTL,
  sum(iff(ROLE = 'ASST_HEAD', ACT_V2, 0)) as ASST_HEAD_ACT_V2,
  sum(iff(ROLE = 'ASST_HEAD', ACT_CONT, 0)) as ASST_HEAD_ACT_CONT,
  sum(iff(ROLE = 'ASST_HEAD', ACT_TTL, 0)) as ASST_HEAD_ACT_TTL,
  sum(iff(ROLE = 'ASST_HEAD', TD_V2, 0)) as ASST_HEAD_TD_V2,
  sum(iff(ROLE = 'ASST_HEAD', TD_CONT, 0)) as ASST_HEAD_TD_CONT,
  sum(iff(ROLE = 'ASST_HEAD', TD_TTL, 0)) as ASST_HEAD_TD_TTL,
  sum(iff(ROLE = 'ASST_HEAD', SE, 0)) as ASST_HEAD_SE,
  sum(iff(ROLE = 'EXE', BGT_V2, 0)) as EXE_BGT_V2,
  sum(iff(ROLE = 'EXE', BGT_CONT, 0)) as EXE_BGT_CONT,
  sum(iff(ROLE = 'EXE', BGT_TTL, 0)) as EXE_BGT_TTL,
  sum(iff(ROLE = 'EXE', ACT_V2, 0)) as EXE_ACT_V2,
  sum(iff(ROLE = 'EXE', ACT_CONT, 0)) as EXE_ACT_CONT,
  sum(iff(ROLE = 'EXE', ACT_TTL, 0)) as EXE_ACT_TTL,
  sum(iff(ROLE = 'EXE', TD_V2, 0)) as EXE_TD_V2,
  sum(iff(ROLE = 'EXE', TD_CONT, 0)) as EXE_TD_CONT,
  sum(iff(ROLE = 'EXE', TD_TTL, 0)) as EXE_TD_TTL,
  sum(iff(ROLE = 'EXE', SE, 0)) as EXE_SE,
  sum(iff(ROLE = 'TL', BGT_V2, 0)) as TL_BGT_V2,
  sum(iff(ROLE = 'TL', BGT_CONT, 0)) as TL_BGT_CONT,
  sum(iff(ROLE = 'TL', BGT_TTL, 0)) as TL_BGT_TTL,
  sum(iff(ROLE = 'TL', ACT_V2, 0)) as TL_ACT_V2,
  sum(iff(ROLE = 'TL', ACT_CONT, 0)) as TL_ACT_CONT,
  sum(iff(ROLE = 'TL', ACT_TTL, 0)) as TL_ACT_TTL,
  sum(iff(ROLE = 'TL', TD_V2, 0)) as TL_TD_V2,
  sum(iff(ROLE = 'TL', TD_CONT, 0)) as TL_TD_CONT,
  sum(iff(ROLE = 'TL', TD_TTL, 0)) as TL_TD_TTL,
  sum(iff(ROLE = 'TL', SE, 0)) as TL_SE,
  sum(iff(ROLE = 'SCANNER', BGT_V2, 0)) as SCANNER_BGT_V2,
  sum(iff(ROLE = 'SCANNER', BGT_CONT, 0)) as SCANNER_BGT_CONT,
  sum(iff(ROLE = 'SCANNER', BGT_TTL, 0)) as SCANNER_BGT_TTL,
  sum(iff(ROLE = 'SCANNER', ACT_V2, 0)) as SCANNER_ACT_V2,
  sum(iff(ROLE = 'SCANNER', ACT_CONT, 0)) as SCANNER_ACT_CONT,
  sum(iff(ROLE = 'SCANNER', ACT_TTL, 0)) as SCANNER_ACT_TTL,
  sum(iff(ROLE = 'SCANNER', TD_V2, 0)) as SCANNER_TD_V2,
  sum(iff(ROLE = 'SCANNER', TD_CONT, 0)) as SCANNER_TD_CONT,
  sum(iff(ROLE = 'SCANNER', TD_TTL, 0)) as SCANNER_TD_TTL,
  sum(iff(ROLE = 'SCANNER', SE, 0)) as SCANNER_SE,
  sum(iff(ROLE = 'HELPER', BGT_V2, 0)) as HELPER_BGT_V2,
  sum(iff(ROLE = 'HELPER', BGT_CONT, 0)) as HELPER_BGT_CONT,
  sum(iff(ROLE = 'HELPER', BGT_TTL, 0)) as HELPER_BGT_TTL,
  sum(iff(ROLE = 'HELPER', ACT_V2, 0)) as HELPER_ACT_V2,
  sum(iff(ROLE = 'HELPER', ACT_CONT, 0)) as HELPER_ACT_CONT,
  sum(iff(ROLE = 'HELPER', ACT_TTL, 0)) as HELPER_ACT_TTL,
  sum(iff(ROLE = 'HELPER', TD_V2, 0)) as HELPER_TD_V2,
  sum(iff(ROLE = 'HELPER', TD_CONT, 0)) as HELPER_TD_CONT,
  sum(iff(ROLE = 'HELPER', TD_TTL, 0)) as HELPER_TD_TTL,
  sum(iff(ROLE = 'HELPER', SE, 0)) as HELPER_SE,
  max(AS_OF_IST) as AS_OF_IST
from V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT where SORT_NO <> 999
group by REPORT_DATE, SITE, SORT_NO, DEPT, PROCESS;

-- 2. Process-wise Summary sheet
create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_PROCESS copy grants as
with p as (select REPORT_DATE, SITE, SORT_NO, DEPT, PROCESS,
  sum(BGT_V2) BGT_V2, sum(BGT_CONT) BGT_CONT, sum(BGT_TTL) BGT_TTL, sum(ACT_V2) ACT_V2, sum(ACT_CONT) ACT_CONT, sum(ACT_TTL) ACT_TTL,
  sum(TD_V2) TD_V2, sum(TD_CONT) TD_CONT, sum(TD_TTL) TD_TTL, max(AS_OF_IST) AS_OF_IST
  from V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT where SORT_NO <> 999 group by 1, 2, 3, 4, 5)
select REPORT_DATE, SITE, SORT_NO, DEPT, PROCESS, BGT_V2, BGT_CONT, BGT_TTL, ACT_V2, ACT_CONT, ACT_TTL, TD_V2, TD_CONT, TD_TTL,
  ACT_TTL - TD_TTL as ABSENT, round(TD_TTL * 100 / nullif(ACT_TTL, 0), 1) as ATT_PCT, BGT_TTL - TD_TTL as SHORT_EXCESS,
  round(ACT_TTL * 100 / nullif(BGT_TTL, 0), 1) as FILL_PCT,
  case when BGT_TTL = 0 and ACT_TTL = 0 and TD_TTL = 0 then 'No Data' when BGT_TTL - TD_TTL > 0 then 'Short' when BGT_TTL - TD_TTL < 0 then 'Excess' else 'On Budget' end as STATUS,
  AS_OF_IST
from p;

-- 3. Summary sheet: A. role-wise (+ TOTAL) and B. department-wise (+ TOTAL) in one list (SECTION), C = the Detail view
create or replace view V2RETAIL.PULSE.V_DC_SECOND_ATT_SUMMARY copy grants as
with b as (select * from V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT where SORT_NO <> 999),
r as (
  select REPORT_DATE, SITE, 'A. ROLE-WISE' SECTION, ROLE_ORDER LINE_NO, replace(ROLE, '_', ' ') NAME, null::number NO_OF_PROCESSES,
    sum(BGT_V2) BGT_V2, sum(BGT_CONT) BGT_CONT, sum(BGT_TTL) BGT_TTL, sum(ACT_V2) ACT_V2, sum(ACT_CONT) ACT_CONT, sum(ACT_TTL) ACT_TTL,
    sum(TD_V2) TD_V2, sum(TD_CONT) TD_CONT, sum(TD_TTL) TD_TTL, max(AS_OF_IST) AS_OF_IST from b group by 1, 2, 3, 4, 5
  union all
  select REPORT_DATE, SITE, 'A. ROLE-WISE', 99, 'TOTAL', null,
    sum(BGT_V2), sum(BGT_CONT), sum(BGT_TTL), sum(ACT_V2), sum(ACT_CONT), sum(ACT_TTL), sum(TD_V2), sum(TD_CONT), sum(TD_TTL), max(AS_OF_IST) from b group by 1, 2
  union all
  select REPORT_DATE, SITE, 'B. DEPARTMENT-WISE', min(SORT_NO), DEPT, count(distinct ROW_CODE),
    sum(BGT_V2), sum(BGT_CONT), sum(BGT_TTL), sum(ACT_V2), sum(ACT_CONT), sum(ACT_TTL), sum(TD_V2), sum(TD_CONT), sum(TD_TTL), max(AS_OF_IST) from b group by REPORT_DATE, SITE, DEPT
  union all
  select REPORT_DATE, SITE, 'B. DEPARTMENT-WISE', 999, 'TOTAL', count(distinct ROW_CODE),
    sum(BGT_V2), sum(BGT_CONT), sum(BGT_TTL), sum(ACT_V2), sum(ACT_CONT), sum(ACT_TTL), sum(TD_V2), sum(TD_CONT), sum(TD_TTL), max(AS_OF_IST) from b group by 1, 2)
select REPORT_DATE, SITE, SECTION, LINE_NO, iff(SECTION like 'A%', 0, 1000) + LINE_NO as SORT_KEY, NAME, NO_OF_PROCESSES, BGT_V2, BGT_CONT, BGT_TTL, ACT_V2, ACT_CONT, ACT_TTL, TD_V2, TD_CONT, TD_TTL,
  ACT_TTL - TD_TTL as ABSENT, round(TD_TTL * 100 / nullif(ACT_TTL, 0), 1) as ATT_PCT, BGT_TTL - TD_TTL as SHORT_EXCESS,
  round(ACT_TTL * 100 / nullif(BGT_TTL, 0), 1) as FILL_PCT, round(TD_CONT * 100 / nullif(TD_TTL, 0), 1) as CONT_SHARE_PCT, AS_OF_IST
from r;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_DETAIL to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_DETAIL to role PROGRAMMER_DEV_ROLE;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_PROCESS to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_PROCESS to role PROGRAMMER_DEV_ROLE;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_SUMMARY to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_DC_SECOND_ATT_SUMMARY to role PROGRAMMER_DEV_ROLE;
