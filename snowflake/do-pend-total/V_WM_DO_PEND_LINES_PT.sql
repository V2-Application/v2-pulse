-- 14-Dec-2026 (user: DO 8002844398 shows DO qty 24, actual DO is 52 -> option 1 "add total DO qty and scanned qty"):
-- DO pending lines + TOTAL_DO_QTY / TOTAL_SCAN_QTY = the whole DO incl. fully picked lines (those lines are left out of the
-- report since 18-Nov). Whole-DO lines come from PULSE.MSA_DO_SCAN_PENDING (picking not started DOs) or PULSE.MSA_DO_PICK
-- (picking started; every DO is in one of the two). Per line: its own DO / scanned qty; the rest of the DO (lines not in the
-- report) is added to the first report line of the same DO + SEG (a SEG with no report line: to the DO's first line), so rows add up to the whole DO.
create or replace view V2RETAIL.PULSE.V_WM_DO_PEND_LINES_PT as
with p as (select *, row_number() over (partition by DC, DO_NO, SEG order by LINE_KEY) RN_SEG,
                  row_number() over (partition by DC, DO_NO order by SEG, LINE_KEY) RN_DO from V2RETAIL.PULSE.V_WM_DO_PEND_LINES_P),
src as (
  select DO_NO::varchar DO_NO, to_varchar(try_to_number(to_varchar(ART))) ART, NET_DO_QTY Q, SCAN S from V2RETAIL.PULSE.MSA_DO_SCAN_PENDING
  union all
  select DO_NO::varchar, to_varchar(try_to_number(to_varchar(ART))), NET_DO_QTY, SCAN_QTY from V2RETAIL.PULSE.MSA_DO_PICK
  where DO_NO::varchar not in (select DO_NO::varchar from V2RETAIL.PULSE.MSA_DO_SCAN_PENDING)),
seg as (select ARTICLE_NUMBER_TXT, max(SEG) SEG from V2RETAIL.SILVER.V_DIM_PRODUCT_V2 group by 1),
whole as (select s.DO_NO, coalesce(g.SEG, 'NA') SEG, sum(s.Q) Q, sum(s.S) S from src s left join seg g on g.ARTICLE_NUMBER_TXT = s.ART group by 1, 2),
shown as (select DC, DO_NO, SEG, sum(DO_QTY) Q, sum(SCAN_QTY) S from p group by 1, 2, 3),
-- lines of a SEG that has no line in the report (all fully picked): added to the DO's first report line
orphan as (select w.DO_NO, sum(w.Q) Q, sum(w.S) S from whole w where not exists (select 1 from shown x where x.DO_NO = w.DO_NO and x.SEG = w.SEG) group by 1)
select p.* exclude (RN_SEG, RN_DO),
       p.DO_QTY   + iff(p.RN_SEG = 1, greatest(coalesce(w.Q, 0) - sh.Q, 0), 0) + iff(p.RN_DO = 1, coalesce(o.Q, 0), 0) TOTAL_DO_QTY,
       p.SCAN_QTY + iff(p.RN_SEG = 1, greatest(coalesce(w.S, 0) - sh.S, 0), 0) + iff(p.RN_DO = 1, coalesce(o.S, 0), 0) TOTAL_SCAN_QTY
from p
join shown sh on sh.DC = p.DC and sh.DO_NO = p.DO_NO and sh.SEG = p.SEG
left join whole w on w.DO_NO = p.DO_NO and w.SEG = p.SEG
left join orphan o on o.DO_NO = p.DO_NO;
