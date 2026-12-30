-- B&M > T&A: PO DEL EXT MORE THAN 3 TIMES (23-Dec-2026), built like deploy/tna_gap_barcoding_1d.sql
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose delivery date has been extended more than 3 times
-- (DELIVERY_COUNT > 3, i.e. 4 or more; DELIVERY_COUNT = NO_OF_EXTENSION = number of filled DEL_EXTEND_n dates).
-- 23-Dec-2026 (user): "PO DEL EXT MORE THAN 3 TIMES", data from GRC PEND CLR; read literally, > 3 (on 22-Dec data: 289 lines; >= 3 would be 559).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS here = DELIVERY_COUNT (number of delivery-date extensions, shown as NO. OF DEL EXT), buckets 4-5 / 6-8 / ABOVE 8 TIMES
-- (the old PO DELIVERY DATE EXT rule's ranges); POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_po_del_ext_3t; the report shows the GRC PEND Excel grid (server P1_GAPS token DE, ?rpt=delext3t).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_PO_DEL_EXT_3T
  comment = 'PO DEL EXT MORE THAN 3 TIMES: GRC PEND PO WISE lines with DELIVERY_COUNT > 3. V2Pulse dataset bm_tna_gap_po_del_ext_3t. deploy/tna_gap_po_del_ext_3t.sql'
as
select g.* exclude (F_LINE, PO_N, RN),
       1 as F_LINE,
       iff(g.RN = 1, 1, 0) as PO_N,
       case when g.GAP_DAYS <= 5 then '1 4-5 TIMES' when g.GAP_DAYS <= 8 then '2 6-8 TIMES' else '3 ABOVE 8 TIMES' end as GAP_BUCKET,
       iff(g.GAP_DAYS <= 5, 1, 0) as F_B1,
       iff(g.GAP_DAYS between 6 and 8, 1, 0) as F_B2,
       iff(g.GAP_DAYS > 8, 1, 0) as F_B3,
       iff(g.GAP_DAYS <= 5, g.PO_NUMBER, null) as PO_B1,
       iff(g.GAP_DAYS between 6 and 8, g.PO_NUMBER, null) as PO_B2,
       iff(g.GAP_DAYS > 8, g.PO_NUMBER, null) as PO_B3
  from (select x.*,
               x.DELIVERY_COUNT as GAP_DAYS,
               row_number() over (partition by x.SNAPSHOT_DATE, x.PO_NUMBER order by x.S_NO) as RN
          from V2RETAIL.GOLD.TNA_GRC_PEND_PO_WISE_XL x
         where x.DELIVERY_COUNT > 3) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_PO_DEL_EXT_3T to role PULSE_SVC_ROLE;
