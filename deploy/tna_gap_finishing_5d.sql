-- B&M > T&A: FINISHING > 5 DAYS (23-Dec-2026), built like deploy/tna_gap_value_addition_4d.sql
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose CRNT STAT is "Finishing Done" (finishing done, next stage not yet
-- started) and whose CRNT STAT DATE is more than 5 days before the report date (report 22-Dec -> status date 16-Dec or older).
-- 23-Dec-2026 (user): FINISHING > 5 DAYS read literally, > 5 days, from 6 (on 22-Dec data: 718 lines / 659 POs; >= 5 would be 757).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS = report date - CRNT STAT DATE, buckets 6-7 / 8-15 / ABOVE 15 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_finishing_5d; the report shows the GRC PEND Excel grid (server P1_GAPS token FG, ?rpt=fin5d).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_FINISHING_5D
  comment = 'FINISHING > 5 DAYS: GRC PEND PO WISE lines with CRNT_STAT = Finishing Done and C_STAT_DATE more than 5 days before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_finishing_5d. deploy/tna_gap_finishing_5d.sql'
as
select g.* exclude (F_LINE, PO_N, RN),
       1 as F_LINE,
       iff(g.RN = 1, 1, 0) as PO_N,
       case when g.GAP_DAYS <= 7 then '1 6-7 DAYS' when g.GAP_DAYS <= 15 then '2 8-15 DAYS' else '3 ABOVE 15 DAYS' end as GAP_BUCKET,
       iff(g.GAP_DAYS <= 7, 1, 0) as F_B1,
       iff(g.GAP_DAYS between 8 and 15, 1, 0) as F_B2,
       iff(g.GAP_DAYS > 15, 1, 0) as F_B3,
       iff(g.GAP_DAYS <= 7, g.PO_NUMBER, null) as PO_B1,
       iff(g.GAP_DAYS between 8 and 15, g.PO_NUMBER, null) as PO_B2,
       iff(g.GAP_DAYS > 15, g.PO_NUMBER, null) as PO_B3
  from (select x.*,
               datediff('day', x.C_STAT_DATE, x.SNAPSHOT_DATE) as GAP_DAYS,
               row_number() over (partition by x.SNAPSHOT_DATE, x.PO_NUMBER order by x.S_NO) as RN
          from V2RETAIL.GOLD.TNA_GRC_PEND_PO_WISE_XL x
         where x.CRNT_STAT = 'Finishing Done'
           and x.C_STAT_DATE <= dateadd('day', -6, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_FINISHING_5D to role PULSE_SVC_ROLE;
