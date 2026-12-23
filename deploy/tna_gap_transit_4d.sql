-- B&M > T&A > SCM: GOODS IN TRANSIT > 4 DAYS BUT GOODS NOT RECEIVED (21-Dec-2026), built like deploy/tna_gap_qc_done_1d.sql
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose CRNT STAT is "In Transit Done" (goods dispatched, not yet
-- received at V2) and whose CRNT STAT DATE is more than 4 days before the report date (report 21-Dec -> status date 16-Dec or older).
-- 21-Dec-2026 (user): criteria > 4 days, from 5 (on 20-Dec data: 29 lines / 17 POs; >= 4 would be 37).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS = report date - CRNT STAT DATE, buckets 5-7 / 8-15 / ABOVE 15 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_transit_4d; the report shows the GRC PEND Excel grid (server P1_GAPS token IT, ?rpt=transit4d).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_TRANSIT_4D
  comment = 'GOODS IN TRANSIT > 4 DAYS BUT GOODS NOT RECEIVED: GRC PEND PO WISE lines with CRNT_STAT = In Transit Done and C_STAT_DATE more than 4 days before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_transit_4d. deploy/tna_gap_transit_4d.sql'
as
select g.* exclude (F_LINE, PO_N, RN),
       1 as F_LINE,
       iff(g.RN = 1, 1, 0) as PO_N,
       case when g.GAP_DAYS <= 7 then '1 5-7 DAYS' when g.GAP_DAYS <= 15 then '2 8-15 DAYS' else '3 ABOVE 15 DAYS' end as GAP_BUCKET,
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
         where x.CRNT_STAT = 'In Transit Done'
           and x.C_STAT_DATE <= dateadd('day', -5, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_TRANSIT_4D to role PULSE_SVC_ROLE;
