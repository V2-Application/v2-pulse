-- 22-Dec-2026 (V65022, user: "update ST FIX GAP - INST VS BGT VS ALLOC from ST-MJ MRST, not the Excel"):
-- installed store fixtures per store for the Planning > LAYOUT report pln-lo-stfixgap (pulse/modules/mis_pln_explorers.py).
-- ST-MJ's own FLR-INSTALLED_FIX (PULSE.STMJ_EXP Z_NOW__FLR_INSTALLED_FIX <- BRONZE.MIS_DT_ST_FLR_TR_WIN) is empty, so the
-- installed fixtures come from the MRST source DFS builds ST-MJ's D_ columns from: AKS_GOLD.VW_MIS_DISP_VS_SALE.ST_INSTALLED_FIX
-- (one value per store, the same in every month; = the Excel's ST FIX for 488 of 517 stores on 22-Dec).
-- PULSE_SVC_ROLE has no SELECT on AKS_GOLD, so the app reads it through this view (owner DATA_PLATFORM_ADMIN).
-- Run as DATA_PLATFORM_ADMIN.
create or replace view V2RETAIL.PULSE.V_PLN_ST_INST_FIX
  comment = 'V2Pulse Planning: installed store fixtures per store (DFS MRST AKS_GOLD.VW_MIS_DISP_VS_SALE.ST_INSTALLED_FIX), for LAYOUT ST FIX GAP (22-Dec-2026)'
as
select upper(trim(ST_CD)) as ST_CD, max(ST_INSTALLED_FIX) as ST_INSTALLED_FIX
from V2RETAIL.AKS_GOLD.VW_MIS_DISP_VS_SALE
where ST_INSTALLED_FIX is not null
group by 1;

grant select on view V2RETAIL.PULSE.V_PLN_ST_INST_FIX to role PULSE_SVC_ROLE;
