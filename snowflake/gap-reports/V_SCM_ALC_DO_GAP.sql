-- 29-Dec-2026: GAP version of SCM > RDC-OPS > REPORTS > MSA > ALLOCATION VS DO > DETAILED REPORT (Gap > Detailed + Gap > One liner).
-- Gap = "ALLOCATION VS DO QTY DIFF": rows whose DIFF QTY (ALLOC QTY - DO QTY, as the reports define it) is not 0.
-- + GAP_TYPE: NO DO (allocated, no DO yet), ALLOC > DO (DO short), DO > ALLOC (DO excess).

-- DETAILED REPORT GAP (master scm-alc-do-detail-gap): allocation x store x DO rows with a qty difference
create or replace view V2RETAIL.PULSE.V_SCM_ALC_DO_DETAIL_GAP
  COMMENT='ALLOCATION VS DO GAP detailed: PULSE.SCM_ALC_DO_DETAIL rows with DIFF_QTY (ALLOC - DO) <> 0, + GAP_TYPE (NO DO / ALLOC > DO / DO > ALLOC)'
as
select d.*,
       case when coalesce(d.HAS_DO, 0) = 0 or d.DO_NO is null then 'NO DO'
            when d.DIFF_QTY > 0 then 'ALLOC > DO' else 'DO > ALLOC' end as GAP_TYPE
from V2RETAIL.PULSE.SCM_ALC_DO_DETAIL d
where coalesce(d.DIFF_QTY, 0) <> 0;
-- The one-liner dashboard (ALLOCATION VS DO GAP Dashboard, dataset scm_alc_do_detail_gap) reads this view too.
-- (The SUMMARY REPORT gap view V_SCM_ALC_DO_SUMMARY_GAP made the same day was dropped with its report, 29-Dec-2026.)
