-- B&M > T&A: STITCHING > 20 DAYS (22-Dec-2026), built like deploy/tna_gap_cutting_4d.sql
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose CRNT STAT is "Stitching Done" (stitching done, next stage not yet
-- started) and whose CRNT STAT DATE is more than 20 days before the report date (report 22-Dec -> status date 01-Dec or older).
-- 22-Dec-2026 (user): > 20 days, from 21 (on 22-Dec data: 99 lines / 98 POs; >= 20 would be 121).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS = report date - CRNT STAT DATE, buckets 21-30 / 31-45 / ABOVE 45 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_stitching_20d; the report shows the GRC PEND Excel grid (server P1_GAPS token SD, ?rpt=stitch20d).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_STITCHING_20D
  comment = 'STITCHING > 20 DAYS: GRC PEND PO WISE lines with CRNT_STAT = Stitching Done and C_STAT_DATE more than 20 days before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_stitching_20d. deploy/tna_gap_stitching_20d.sql'
as
select g.* exclude (F_LINE, PO_N, RN),
       1 as F_LINE,
       iff(g.RN = 1, 1, 0) as PO_N,
       case when g.GAP_DAYS <= 30 then '1 21-30 DAYS' when g.GAP_DAYS <= 45 then '2 31-45 DAYS' else '3 ABOVE 45 DAYS' end as GAP_BUCKET,
       iff(g.GAP_DAYS <= 30, 1, 0) as F_B1,
       iff(g.GAP_DAYS between 31 and 45, 1, 0) as F_B2,
       iff(g.GAP_DAYS > 45, 1, 0) as F_B3,
       iff(g.GAP_DAYS <= 30, g.PO_NUMBER, null) as PO_B1,
       iff(g.GAP_DAYS between 31 and 45, g.PO_NUMBER, null) as PO_B2,
       iff(g.GAP_DAYS > 45, g.PO_NUMBER, null) as PO_B3
  from (select x.*,
               datediff('day', x.C_STAT_DATE, x.SNAPSHOT_DATE) as GAP_DAYS,
               row_number() over (partition by x.SNAPSHOT_DATE, x.PO_NUMBER order by x.S_NO) as RN
          from V2RETAIL.GOLD.TNA_GRC_PEND_PO_WISE_XL x
         where x.CRNT_STAT = 'Stitching Done'
           and x.C_STAT_DATE <= dateadd('day', -21, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_STITCHING_20D to role PULSE_SVC_ROLE;
