-- B&M > T&A > PP: PP RECEIVE AT V2 > 02 DAYS (18-Dec-2026)
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose CRNT STAT is "PP Receive at V2 Done"
-- and whose CRNT STAT DATE is 3 or more days before the report date (report 18-Dec -> status date 15-Dec or older).
-- 18-Dec-2026 (user): criteria >= 3 days, "from 3 days" (was > 2, then >= 2).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS = report date - CRNT STAT DATE, buckets 3-7 / 8-15 / ABOVE 15 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_pp_rcv_2d, report "PP RECEIVE AT V2 > 02 DAYS".
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_PP_RCV_2D
  comment = 'PP RECEIVE AT V2 > 02 DAYS: GRC PEND PO WISE lines with CRNT_STAT = PP Receive at V2 Done and C_STAT_DATE 3 or more days before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_pp_rcv_2d. deploy/tna_gap_pp_rcv_2d.sql'
as
select g.* exclude (F_LINE, PO_N, RN),
       1 as F_LINE,
       iff(g.RN = 1, 1, 0) as PO_N,
       case when g.GAP_DAYS <= 7 then '1 3-7 DAYS' when g.GAP_DAYS <= 15 then '2 8-15 DAYS' else '3 ABOVE 15 DAYS' end as GAP_BUCKET,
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
         where x.CRNT_STAT = 'PP Receive at V2 Done'
           and x.C_STAT_DATE <= dateadd('day', -3, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_PP_RCV_2D to role PULSE_SVC_ROLE;
