-- MANPOWER PRODUCTIVITY SUMMARY - GAP (29-Dec-2026, "MP PRODUCTIVITY LESS THAN 95%"): the benchmark rows (BGT qty > 0) of every
-- employee-day whose day productivity (sum done qty / sum BGT qty over that day's benchmark rows) is below 95%.
-- Rows without a benchmark (TL / MGT / support) are left out. Same columns as PULSE.V_WM_MANPOWER_PROD + day totals.
-- Never put a semicolon in a comment here: the generator splits this file on it.
create or replace view V2RETAIL.PULSE.V_WM_MANPOWER_PROD_GAP
  COMMENT='MANPOWER PRODUCTIVITY GAP: PULSE.V_WM_MANPOWER_PROD benchmark rows of employee-days with day productivity (done / BGT) below 95%, + ROW_PROD_PCT, DAY_BGT_QTY, DAY_DONE_QTY, DAY_PROD_PCT (in %)'
as
with d as (
  select EMP_CODE, WORK_DATE, sum(BGT_QTY_BM) as DAY_BGT_QTY, sum(DONE_QTY_BM) as DAY_DONE_QTY
  from V2RETAIL.PULSE.V_WM_MANPOWER_PROD where HAS_BENCHMARK = 'Y' group by 1, 2
)
select p.*, round(p.PROD_PCT * 100, 2) as ROW_PROD_PCT,
       d.DAY_BGT_QTY, d.DAY_DONE_QTY, round(d.DAY_DONE_QTY / d.DAY_BGT_QTY * 100, 2) as DAY_PROD_PCT
from V2RETAIL.PULSE.V_WM_MANPOWER_PROD p
join d on d.EMP_CODE = p.EMP_CODE and d.WORK_DATE = p.WORK_DATE
where p.HAS_BENCHMARK = 'Y' and d.DAY_DONE_QTY < 0.95 * d.DAY_BGT_QTY;
