-- RDC PRD Dashboard (V2Pulse report 31231ff6, dataset wm_rdc_prd), 29-Dec-2026 (V64150). Run once in Snowsight: paste all > Run All. Changes the LIVE view.
-- Replaces via_hub_fix_20261228.sql (never run). The 30-minute snapshot, its task and V_WM_RDC_PRD_HU_ART_OD4_LIVE stay as they are.
-- User rules:
--   STORE         never a hub: an HU sent to a hub code shows the store it was sorted for, by HU number (BRONZE.ZGRT_ORDCONF_OPEN, put-to-light; one store per HU)
--   DEST_TYPE     STORE; a hub code with no store behind the HU in SAP (stock transfer to the hub, e.g. DC01 Raipur) = NO STORE IN SAP;
--                 DH24 / DK04 / DW01 = RDC; old DCs, plants, factories, offices = OTHER
--   VIA_HUB       UPC store = DIRECT TO STORE; other store = its SAP hub, none in SAP = PULSE.HUB_MST_STORE_TAGGING; destination is a hub = that hub
--   STORAGE_TYPE  V07 = the HU's stock came from V07 (HU made INI/CL); V04 = it came from V04, or from another area (E01 / E03) into V04.
--                 From SAP transfer orders (BRONZE.LTAP, loaded at night): an HU packed today is blank until the next morning; no transfer order = blank
-- Undo: create or replace view V2RETAIL.PULSE.V_WM_RDC_PRD_HU_ART_OD4 copy grants as select * from V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP;
--       drop task V2RETAIL.PULSE.TASK_WM_RDC_PRD_DO_STYPE; drop table V2RETAIL.PULSE.WM_RDC_PRD_DO_STYPE;
--       (take the two columns off the dashboard first)
use role DATA_PLATFORM_ADMIN;
use warehouse SHARED_XS_WH;
use schema V2RETAIL.PULSE;

-- 1. storage type per delivery, kept in a small table: LTAP has 689 million rows, too heavy for every click
create or replace table V2RETAIL.PULSE.WM_RDC_PRD_DO_STYPE
  comment = 'RDC PRD: storage type V04 / V07 per delivery from SAP transfer orders (BRONZE.LTAP). Source: snowflake/warehouse/rdc-prd-report/hu_detail_via_hub_storage_type_20261229.sql'
as
select VBELN, iff(max(iff(VLTYP = 'V07', 1, 0)) = 1, 'V07', 'V04') as STORAGE_TYPE
from V2RETAIL.BRONZE.LTAP
where NLTYP = 'V04' and VBELN in (select lpad(DELIVERY, 10, '0') from V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP where DELIVERY is not null)
group by VBELN;

create or replace task V2RETAIL.PULSE.TASK_WM_RDC_PRD_DO_STYPE
  warehouse = SHARED_XS_WH
  schedule = 'USING CRON 10 6,8 * * * Asia/Kolkata'
  comment = 'V2Pulse RDC PRD Dashboard: HU storage type V04 / V07, after the night load of BRONZE.LTAP. Source: snowflake/warehouse/rdc-prd-report/hu_detail_via_hub_storage_type_20261229.sql'
as
insert overwrite into V2RETAIL.PULSE.WM_RDC_PRD_DO_STYPE
select VBELN, iff(max(iff(VLTYP = 'V07', 1, 0)) = 1, 'V07', 'V04') as STORAGE_TYPE
from V2RETAIL.BRONZE.LTAP
where NLTYP = 'V04' and VBELN in (select lpad(DELIVERY, 10, '0') from V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP where DELIVERY is not null)
group by VBELN;

alter task V2RETAIL.PULSE.TASK_WM_RDC_PRD_DO_STYPE resume;

-- 2. the dashboard's view
create or replace view V2RETAIL.PULSE.V_WM_RDC_PRD_HU_ART_OD4 copy grants
  comment='PRD dashboard served from snapshot PULSE.WM_RDC_PRD_OD4_SNAP (rebuilt every 30 min by PULSE.TSK_PRD_SNAP_REFRESH; logic in PULSE.V_WM_RDC_PRD_HU_ART_OD4_LIVE). 29-Dec-2026: via hub rules (UPC = direct, hub destinations, newly opened stores), DEST_TYPE, STORAGE_TYPE V04 / V07. Source: snowflake/warehouse/rdc-prd-report/hu_detail_via_hub_storage_type_20261229.sql'
as
with tg as (   -- hub-store tagging master, only stores tagged to one hub
  select STORE_CODE, max(HUB_CODE) as HUB_CODE, max(HUB_NAME) as HUB_NAME from V2RETAIL.PULSE.HUB_MST_STORE_TAGGING
  where STORE_CODE is not null group by 1 having count(distinct HUB_CODE) = 1
),
nm as (        -- one name per hub
  select * from values ('DB03', 'PATNA-HUB'), ('DB05', 'MUZAFFARPUR-HUB'), ('DC01', 'RAIPUR-HUB'), ('DH27', 'FRK-HUB'), ('DJ02', 'DHANBAD-HUB'),
    ('DK02', 'HUBLI-HUB'), ('DK05', 'BANGALORE-HUB'), ('DL01', 'AHMEDABAD-HUB'), ('DM01', 'BHOPAL-HUB'), ('DM02', 'JABALPUR-HUB'), ('DM03', 'GWALIOR-HUB'),
    ('DN01', 'GWHT-HUB'), ('DN02', 'DIBRUGARH-HUB'), ('DO01', 'BBSR-HUB'), ('DO02', 'JHARSUGUDA-HUB'), ('DP01', 'JALANDHAR-HUB'), ('DR01', 'AJMER-HUB'),
    ('DU06', 'LUCKNOW-HUB'), ('DU07', 'MORADABAD-HUB'), ('DU08', 'VARANASI-HUB'), ('DW02', 'KOLKATA-HUB'), ('DX01', 'JAMMU-CITY-HUB') v(CD, NM)
),
oc as (        -- store each HU was sorted for
  select ltrim(SAP_HU_ID, '0') as HU, max(WERKS) as ST from V2RETAIL.BRONZE.ZGRT_ORDCONF_OPEN
  where nullif(ltrim(SAP_HU_ID, '0'), '') is not null group by 1 having count(distinct WERKS) = 1
),
sm as (select ST_CD, max(ST_STAT) as ST_STAT, max(ST_TYP) as ST_TYP, max(OLD_NEW) as OLD_NEW from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1),
sp as (select ST_CD, max(ST_NM) as ST_NM from V2RETAIL.GOLD.STORE_PLANT_MASTER group by 1),
s0 as (        -- hub code as destination -> the HU's store; the hub stays as its via hub
  select s.* replace (coalesce(oc.ST, s.STORE) as STORE,
                      iff(oc.ST is null, s.STORE_NAME, coalesce(sp.ST_NM, sm.ST_CD)) as STORE_NAME,
                      iff(oc.ST is null, s.STORE_STATUS, coalesce(nullif(sm.ST_STAT, ''), 'UPC')) as STORE_STATUS,
                      iff(oc.ST is null, s.STORE_TYPE, coalesce(nullif(sm.ST_TYP, ''), 'NOT IN MASTER')) as STORE_TYPE,
                      iff(oc.ST is null, s.STORE_CATEGORY, sm.OLD_NEW) as STORE_CATEGORY,
                      iff(oc.ST is null, s.VIA_HUB, s.STORE) as VIA_HUB)
  from V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP s
  left join oc on oc.HU = s.HU and s.STORE like 'D%' and s.STORE not in ('DH24', 'DK04', 'DW01')
  left join sm on sm.ST_CD = oc.ST
  left join sp on sp.ST_CD = oc.ST
),
t as (
  select s.*,
         case when s.STORE in ('DH24', 'DK04', 'DW01') then 'RDC'
              when coalesce(s.STORE_TYPE, '') in ('DC', 'PLANT') or s.STORE like 'R%'
                or s.STORE in ('DB01', 'DB02', 'DD01', 'DD02', 'DU01', 'DU02', 'DU03', 'DU04') then 'OTHER'
              when s.STORE like 'D%' then 'NO STORE IN SAP'
              else 'STORE' end as DEST_TYPE
  from s0 s
),
h as (
  select t.*, st.STORAGE_TYPE, tg.HUB_NAME as TAG_NAME,
         case when t.DEST_TYPE = 'NO STORE IN SAP' then t.STORE
              when t.DEST_TYPE = 'STORE' and t.STORE_STATUS = 'UPC' then 'DIRECT'
              when t.VIA_HUB <> 'DIRECT' then t.VIA_HUB
              when t.DEST_TYPE = 'STORE' then coalesce(tg.HUB_CODE, 'DIRECT')
              else t.VIA_HUB end as HUB_FIX
  from t
  left join tg on tg.STORE_CODE = t.STORE
  left join V2RETAIL.PULSE.WM_RDC_PRD_DO_STYPE st on st.VBELN = lpad(t.DELIVERY, 10, '0')
)
select h.* exclude (HUB_FIX, TAG_NAME, DEST_TYPE, STORAGE_TYPE)
         replace (h.HUB_FIX as VIA_HUB,
                  case when h.HUB_FIX = 'DIRECT' then 'DIRECT TO STORE'
                       else coalesce(nm.NM, iff(h.HUB_FIX = h.VIA_HUB, h.VIA_HUB_NAME, null), iff(h.HUB_FIX = h.STORE, h.STORE_NAME, h.TAG_NAME)) end as VIA_HUB_NAME),
       h.DEST_TYPE, h.STORAGE_TYPE
from h left join nm on nm.CD = h.HUB_FIX;

-- 3. result
select DEST_TYPE, STORE_STATUS, coalesce(STORAGE_TYPE, '(blank)') as STORAGE_TYPE, count(distinct HU) as HUS, count(distinct iff(VIA_HUB = 'DIRECT', HU, null)) as DIRECT_HUS
from V2RETAIL.PULSE.V_WM_RDC_PRD_HU_ART_OD4 group by 1, 2, 3 order by 1, 2, 3;
