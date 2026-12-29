-- 29-Dec-2026: GAP "DO VS PICKING QTY DIFF" of SCM > RDC-OPS > REPORTS > MSA > ALLOCATION VS DO > DETAILED REPORT
-- (Gap > Detailed + Gap > One liner, same as the ALLOCATION VS DO QTY DIFF gap).
-- DO QTY = the DETAILED REPORT's DO qty (SAP delivery qty), PICKING QTY = MSA picking scan qty of that DO (PULSE.MSA_DO_PICK,
-- DO vs Scanning - picking, SCAN_QTY summed over the DO's lines). Gap = DO QTY - PICKING QTY is not 0, rows with a DO only.
-- GAP_TYPE: DO > PICK (picked short), PICK > DO (picked more), NO PICKING DATA (the DO is not in the MSA picking data).
-- One DO is on one DETAILED REPORT row (checked 29-Dec-2026), so the DO's picking qty is not repeated.
create or replace view V2RETAIL.PULSE.V_SCM_ALC_DO_PICK_GAP
  COMMENT='ALLOCATION VS DO - DO vs picking GAP: PULSE.SCM_ALC_DO_DETAIL rows with a DO whose DO_QTY <> MSA picking scan qty (PULSE.MSA_DO_PICK), + PICK_QTY, DO_PICK_DIFF, GAP_TYPE'
as
with p as (
  select ltrim(DO_NO, '0') as DO_KEY, sum(SCAN_QTY) as PICK_QTY
  from V2RETAIL.PULSE.MSA_DO_PICK
  group by 1
)
select d.*,
       p.PICK_QTY,
       d.DO_QTY - coalesce(p.PICK_QTY, 0)                                          as DO_PICK_DIFF,
       case when p.DO_KEY is null then 'NO PICKING DATA'
            when d.DO_QTY > p.PICK_QTY then 'DO > PICK' else 'PICK > DO' end      as GAP_TYPE
from V2RETAIL.PULSE.SCM_ALC_DO_DETAIL d
left join p on p.DO_KEY = ltrim(d.DO_NO, '0')
where d.DO_NO is not null
  and (p.DO_KEY is null or d.DO_QTY <> p.PICK_QTY);
