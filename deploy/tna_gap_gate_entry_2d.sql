-- B&M > T&A > SCM: GATE ENTRY > 2 DAYS BUT GOODS NOT GRC (21-Dec-2026), built like deploy/tna_gap_transit_4d.sql
-- PO x article lines of the T&A GRC PEND PO WISE report (GRC PEND CLR) whose CRNT STAT is "Gate Entry Done" (gate entry done at V2, GRC not yet
-- done) and whose CRNT STAT DATE is more than 2 days before the report date (report 21-Dec -> status date 18-Dec or older).
-- 21-Dec-2026 (user): criteria > 2 days, from 3 (on 20-Dec data: 151 lines / 69 POs; >= 2 would be 184).
-- Same daily data (GOLD.TNA_GRC_PEND_PO_WISE_XL, a copy per day, 31 days) and columns as the other T&A GAP reports;
-- GAP_DAYS = report date - CRNT STAT DATE, buckets 3-7 / 8-15 / ABOVE 15 DAYS; POs counted inside the gap.
-- V2Pulse: dataset bm_tna_gap_gate_entry_2d; the report shows the GRC PEND Excel grid (server P1_GAPS token GG, ?rpt=gategrc2d).
create or replace view V2RETAIL.PULSE.V_BI_TNA_GAP_GATE_ENTRY_2D
  comment = 'GATE ENTRY > 2 DAYS BUT GOODS NOT GRC: GRC PEND PO WISE lines with CRNT_STAT = Gate Entry Done and C_STAT_DATE more than 2 days before SNAPSHOT_DATE. V2Pulse dataset bm_tna_gap_gate_entry_2d. deploy/tna_gap_gate_entry_2d.sql'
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
         where x.CRNT_STAT = 'Gate Entry Done'
           and x.C_STAT_DATE <= dateadd('day', -3, x.SNAPSHOT_DATE)) g;

grant select on view V2RETAIL.PULSE.V_BI_TNA_GAP_GATE_ENTRY_2D to role PULSE_SVC_ROLE;
