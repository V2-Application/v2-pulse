-- B&M > T&A: PO DELIVERY OVER AGING > 1 DAYS (23-Dec-2026), built like deploy/tna_gap_barcoding_1d.sql
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose EX-FACTORY-DEL DT is more than 1 day before the
-- report date (report 22-Dec -> ex-factory date 20-Dec or older), any status.
-- 23-Dec-2026 (user): "take EX-FACTORY-DEL DT from GRC PEND CLR, data till today date", read literally > 1, from 2
-- (on 22-Dec data: 848 lines / 754 POs; >= 1 would be 883). Same as DEL_OVR_AGING > 1 (DEL_OVR_AGING = report date - EX-FACTORY-DEL DT).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS here = report date - EX_FACTORY_DEL_DT (shown as DEL OVER AGING), buckets 2-3 / 4-7 / ABOVE 7 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_po_del_over_aging_1d; the report shows the GRC PEND Excel grid (server P1_GAPS token DV, ?rpt=delovr1d).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_PO_DEL_OVER_AGING_1D
  comment = 'PO DELIVERY OVER AGING > 1 DAYS: GRC PEND PO WISE lines with EX_FACTORY_DEL_DT more than 1 day before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_po_del_over_aging_1d. deploy/tna_gap_po_del_over_aging_1d.sql'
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
               datediff('day', x.EX_FACTORY_DEL_DT, x.SNAPSHOT_DATE) as GAP_DAYS,
               row_number() over (partition by x.SNAPSHOT_DATE, x.PO_NUMBER order by x.S_NO) as RN
          from V2RETAIL.GOLD.TNA_GRC_PEND_PO_WISE_XL x
         where x.EX_FACTORY_DEL_DT <= dateadd('day', -2, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_PO_DEL_OVER_AGING_1D to role PULSE_SVC_ROLE;
