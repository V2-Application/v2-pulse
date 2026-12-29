-- SUPERSEDED, do not run: see hu_detail_via_hub_storage_type_20261229.sql. RDC PRD Dashboard (dataset wm_rdc_prd): via hub fixes, 28-Dec-2026 (V64150).
-- Only the thin view over the 30-minute snapshot changes; the snapshot, its task and V_WM_RDC_PRD_HU_ART_OD4_LIVE stay as they are.
--   1. an HU whose destination is itself a hub (DH27, DM03, DU06, DU07, DU08, DC01) showed DIRECT TO STORE -> that hub
--   2. an ACT store with no hub in SAP (HW38 BIRBHUM, opened 26-Dec-2026) -> its hub in PULSE.HUB_MST_STORE_TAGGING; none there = stays DIRECT
--   3. one spelling of the hub names: <CITY>-HUB (BBSR-RDC -> BBSR-HUB, GWHT-RDC -> GWHT-HUB ...)
-- Undo: create or replace the view as "select * from V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP" (its definition before this file).
create or replace view V2RETAIL.PULSE.V_WM_RDC_PRD_HU_ART_OD4 copy grants
  comment='PRD dashboard served from snapshot PULSE.WM_RDC_PRD_OD4_SNAP (rebuilt every 30 min by PULSE.TSK_PRD_SNAP_REFRESH; logic in PULSE.V_WM_RDC_PRD_HU_ART_OD4_LIVE). 25-Nov-2026: was a live view scanning ~24 GB per click. 28-Dec-2026: via hub of hub destinations / newly opened stores, hub names as <CITY>-HUB.'
as
with tg as (select STORE_CODE, max(HUB_CODE) as HUB_CODE, max(HUB_NAME) as HUB_NAME from V2RETAIL.PULSE.HUB_MST_STORE_TAGGING
            where STORE_CODE is not null group by 1 having count(distinct HUB_CODE) = 1),
nm as (select * from values ('DN01', 'GWHT-HUB'), ('DO01', 'BBSR-HUB'), ('DN02', 'DIBRUGARH-HUB'), ('DU08', 'VARANASI-HUB'), ('DL01', 'AHMEDABAD-HUB'),
         ('DM03', 'GWALIOR-HUB'), ('DU07', 'MORADABAD-HUB'), ('DO02', 'JHARSUGUDA-HUB'), ('DJ02', 'DHANBAD-HUB'), ('DC01', 'RAIPUR-HUB') v(CD, NM)),
s as (select s.*, case when s.VIA_HUB <> 'DIRECT' then s.VIA_HUB
                       when s.STORE_TYPE = 'HUB' or s.STORE = 'DC01' then s.STORE
                       when s.STORE_STATUS = 'ACT' then coalesce(tg.HUB_CODE, 'DIRECT')
                       else 'DIRECT' end as HUB_FIX, tg.HUB_NAME as TAG_NAME
      from V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP s left join tg on tg.STORE_CODE = s.STORE)
select s.* exclude (HUB_FIX, TAG_NAME)
         replace (s.HUB_FIX as VIA_HUB,
                  coalesce(nm.NM, case when s.HUB_FIX = s.VIA_HUB then s.VIA_HUB_NAME when s.HUB_FIX = s.STORE then s.STORE_NAME else s.TAG_NAME end) as VIA_HUB_NAME)
from s left join nm on nm.CD = s.HUB_FIX;
