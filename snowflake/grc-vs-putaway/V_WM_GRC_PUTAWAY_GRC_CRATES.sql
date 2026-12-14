-- 14-Dec-2026 (user: "all the line items, not 5000"): GRC vs Putaway dashboard 2d5dcb88, tab "Date wise - GRC crate count",
-- table g1 as a report with every row. Same source, same filter (CRATE <= 'SB~', the tab's filter) and same measures as the
-- dataset wm_grc_vs_putaway. S_NO = order: GRC scan date newest first, then crate count highest first.
create or replace view V2RETAIL.PULSE.V_WM_GRC_PUTAWAY_GRC_CRATES as
select row_number() over (order by GRC_SCAN_DATE desc nulls last, CRATE_COUNT desc nulls last, RDC, GRC_NO) as S_NO, *
from (
  select GRC_SCAN_DATE, RDC, GRC_NO,
         count(distinct CRATE_KEY)         as CRATE_COUNT,
         count(distinct DONE_CRATE_KEY)    as CRATES_DONE,
         count(distinct PENDING_CRATE_KEY) as CRATES_PENDING,
         sum(GRC_QTY)       as GRC_QTY,
         sum(GRC_VALUE)     as GRC_VALUE,
         sum(SCAN_QTY)      as SCAN_QTY,
         sum(PENDING_QTY)   as PENDING_QTY,
         sum(PENDING_VALUE) as PENDING_VALUE,
         count(distinct PO_NO) as PO_COUNT,
         max(AGEING_DAYS)   as MAX_AGEING_DAYS
  from V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_LINES_SSN
  where CRATE <= 'SB~'
  group by GRC_SCAN_DATE, RDC, GRC_NO
);
