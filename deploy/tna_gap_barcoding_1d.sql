-- B&M > T&A: BARCODING > 1 DAYS (23-Dec-2026), built like deploy/tna_gap_finishing_5d.sql
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose CRNT STAT is "Barcoding Done" (barcoding done, next stage not yet
-- started) and whose CRNT STAT DATE is more than 1 day before the report date (report 22-Dec -> status date 20-Dec or older).
-- 23-Dec-2026 (user): BARCODING > 1 DAYS read literally, > 1 day, from 2 (on 22-Dec data: 403 lines / 350 POs; >= 1 would be 468).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS = report date - CRNT STAT DATE, buckets 2-3 / 4-7 / ABOVE 7 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_barcoding_1d; the report shows the GRC PEND Excel grid (server P1_GAPS token BC, ?rpt=bar1d).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_BARCODING_1D
  comment = 'BARCODING > 1 DAYS: GRC PEND PO WISE lines with CRNT_STAT = Barcoding Done and C_STAT_DATE more than 1 day before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_barcoding_1d. deploy/tna_gap_barcoding_1d.sql'
as
select g.* exclude (F_LINE, PO_N, RN),
       1 as F_LINE,
       iff(g.RN = 1, 1, 0) as PO_N,
       case when g.GAP_DAYS <= 3 then '1 2-3 DAYS' when g.GAP_DAYS <= 7 then '2 4-7 DAYS' else '3 ABOVE 7 DAYS' end as GAP_BUCKET,
       iff(g.GAP_DAYS <= 3, 1, 0) as F_B1,
       iff(g.GAP_DAYS between 4 and 7, 1, 0) as F_B2,
       iff(g.GAP_DAYS > 7, 1, 0) as F_B3,
       iff(g.GAP_DAYS <= 3, g.PO_NUMBER, null) as PO_B1,
       iff(g.GAP_DAYS between 4 and 7, g.PO_NUMBER, null) as PO_B2,
       iff(g.GAP_DAYS > 7, g.PO_NUMBER, null) as PO_B3
  from (select x.*,
               datediff('day', x.C_STAT_DATE, x.SNAPSHOT_DATE) as GAP_DAYS,
               row_number() over (partition by x.SNAPSHOT_DATE, x.PO_NUMBER order by x.S_NO) as RN
          from V2RETAIL.GOLD.TNA_GRC_PEND_PO_WISE_XL x
         where x.CRNT_STAT = 'Barcoding Done'
           and x.C_STAT_DATE <= dateadd('day', -2, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_BARCODING_1D to role PULSE_SVC_ROLE;
