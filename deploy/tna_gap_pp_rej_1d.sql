-- B&M > T&A > PP: PP REJECTED > 1 DAYS (18-Dec-2026), built like deploy/tna_gap_pp_appr_1d.sql (same rule: >= 1 day)
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose CRNT STAT is "PP Rejected" (or "PP Rejected Done", SRM's P2 naming of 10-Dec)
-- and whose CRNT STAT DATE is 1 or more days before the report date (report 18-Dec -> status date 17-Dec or older).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS = report date - CRNT STAT DATE, buckets 1-7 / 8-15 / ABOVE 15 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_pp_rej_1d; the report shows the GRC PEND Excel grid (server P1_GAPS token RJ, ?rpt=pprej1d).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_PP_REJ_1D
  comment = 'PP REJECTED > 1 DAYS: GRC PEND PO WISE lines with CRNT_STAT = PP Rejected and C_STAT_DATE 1 or more days before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_pp_rej_1d. deploy/tna_gap_pp_rej_1d.sql'
as
select g.* exclude (F_LINE, PO_N, RN),
       1 as F_LINE,
       iff(g.RN = 1, 1, 0) as PO_N,
       case when g.GAP_DAYS <= 7 then '1 1-7 DAYS' when g.GAP_DAYS <= 15 then '2 8-15 DAYS' else '3 ABOVE 15 DAYS' end as GAP_BUCKET,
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
         where upper(trim(x.CRNT_STAT)) in ('PP REJECTED', 'PP REJECTED DONE')
           and x.C_STAT_DATE <= dateadd('day', -1, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_PP_REJ_1D to role PULSE_SVC_ROLE;
