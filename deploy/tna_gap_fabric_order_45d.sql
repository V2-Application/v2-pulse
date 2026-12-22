-- B&M > T&A: FABRIC ORDER > 45 DAYS (21-Dec-2026), built like deploy/tna_gap_po_created_1d.sql
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose CRNT STAT is "Fabric Order Done" (fabric ordered, not yet
-- received) and whose CRNT STAT DATE is more than 45 days before the report date (report 21-Dec -> status date 05-Nov or older).
-- 21-Dec-2026: > 45 days, from 46 (on 20-Dec data: 73 lines / 63 POs; >= 45 is the same that day).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS = report date - CRNT STAT DATE, buckets 46-60 / 61-90 / ABOVE 90 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_fabric_order_45d; the report shows the GRC PEND Excel grid (server P1_GAPS token FO, ?rpt=faborder45d).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_FABRIC_ORDER_45D
  comment = 'FABRIC ORDER > 45 DAYS: GRC PEND PO WISE lines with CRNT_STAT = Fabric Order Done and C_STAT_DATE more than 45 days before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_fabric_order_45d. deploy/tna_gap_fabric_order_45d.sql'
as
select g.* exclude (F_LINE, PO_N, RN),
       1 as F_LINE,
       iff(g.RN = 1, 1, 0) as PO_N,
       case when g.GAP_DAYS <= 60 then '1 46-60 DAYS' when g.GAP_DAYS <= 90 then '2 61-90 DAYS' else '3 ABOVE 90 DAYS' end as GAP_BUCKET,
       iff(g.GAP_DAYS <= 60, 1, 0) as F_B1,
       iff(g.GAP_DAYS between 61 and 90, 1, 0) as F_B2,
       iff(g.GAP_DAYS > 90, 1, 0) as F_B3,
       iff(g.GAP_DAYS <= 60, g.PO_NUMBER, null) as PO_B1,
       iff(g.GAP_DAYS between 61 and 90, g.PO_NUMBER, null) as PO_B2,
       iff(g.GAP_DAYS > 90, g.PO_NUMBER, null) as PO_B3
  from (select x.*,
               datediff('day', x.C_STAT_DATE, x.SNAPSHOT_DATE) as GAP_DAYS,
               row_number() over (partition by x.SNAPSHOT_DATE, x.PO_NUMBER order by x.S_NO) as RN
          from V2RETAIL.GOLD.TNA_GRC_PEND_PO_WISE_XL x
         where x.CRNT_STAT = 'Fabric Order Done'
           and x.C_STAT_DATE <= dateadd('day', -46, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_FABRIC_ORDER_45D to role PULSE_SVC_ROLE;
