-- =====================================================================================================================
-- V01 pending: make GOLD.V01_DLV_HU (delivery x HU x article) refresh by itself.      RUN 09-Dec-2026 ~12:00-12:50 IST
-- Run through the universal MCP connection (ACCOUNTADMIN, cannot switch role), so each object was created as
-- ACCOUNTADMIN and then handed over: GRANT OWNERSHIP ... TO ROLE PROGRAMMER_DEV_ROLE COPY CURRENT GRANTS.
-- Result: DT_V01_DLV_HU 9,056,730 rows; DT_V01_PENDING_HU stores: 'HU NOT LOADED YET' gone, 6,48,539 of the >1-day
-- qty in HUs; grants on DT_V01_PENDING_HU (LOVABLE_RO, SRM_SERVING_RO) kept.
-- =====================================================================================================================
-- Why
--   GOLD.V01_DLV_HU was loaded ONCE, on 16-Nov-2026 09:54-10:17 IST, by a Python script (user ANUPAM, role
--   PROGRAMMER_DEV_ROLE) that PUT a laptop CSV (_T_V01_HU.csv) into a temp table and inserted it. Nothing reloads it,
--   so every V01 delivery received after 16-Nov shows HU_STATUS 'HU NOT LOADED YET' in GOLD.DT_V01_PENDING_HU, and the
--   Retail Ops Dashboard card V01>1DAY'S under-counts HUs (09-Dec: ~4.27 lakh of the >1-day store qty had no HU).
--
-- Source (all loaded daily into BRONZE from SAP)
--   delivery -> HU : BRONZE.VBFA  (VBELV = delivery, VBTYP_N = 'X' handling unit, VBELN = VENUM)
--                    + BRONZE.VEKP where VPOBJ in ('01','12') and VPOBJKEY = delivery (HUs SAP links directly)
--   HU header      : BRONZE.VEKP  (VENUM, EXIDV, VPOBJ)
--   HU contents    : BRONZE.VEPO  (VENUM, VEPOS, MATNR, VEMNG; 22 duplicate VENUM x VEPOS rows -> latest _LOADED_AT)
--   Only deliveries that hold V01 stock now (GOLD.DT_V01_PENDING) are kept, as the manual table did.
--
-- Checked read-only on 09-Dec-2026 against the manual table, deliveries still in V01:
--   3,242,089 manual HU rows -> 3,238,575 found (99.89%). The 3,514 not found are HUs deleted in SAP since 16-Nov
--   (VENUM no longer in VEKP). Single delivery 8003086857: 79 HUs / 2,549 rows, identical.
--   New table: 27,460 deliveries with HUs, ~9.06 M rows. Full query ~13 s on an X-Small warehouse, 41 GB scanned.
--   DT_V01_PENDING_HU logic run on it (stores, 09-Dec, >1 day by IST date):
--                                         now (manual table)      with this change
--     IN HU                  >1-day qty        1,00,980               6,48,539   (99.6% of 6,51,106)
--     HU NOT LOADED YET      >1-day qty        4,27,015                      0
--     real HUs with >1-day stock                  2,719                 10,561
--     total V01 qty                            9,92,065               9,92,065   (unchanged)
--   (the two "now" >1-day figures were taken with ageing to 08-Dec, so they add to 5,29,501, not 6,51,106; the split
--    is what matters: ~80% of it had no HU.)
--
-- Shape is unchanged (DELIVERY 10-digit zero padded, VENUM, EXIDV without leading zeros, VPOBJ, MATNR, VEMNG,
-- LOADED_AT), including one row with VENUM = '' per V01 delivery that SAP has not packed into any HU - that row is
-- what makes DT_V01_PENDING_HU say 'DELIVERY NOT PACKED IN HU' instead of 'HU NOT LOADED YET'.
--
-- Readers of GOLD.V01_DLV_HU today: GOLD.DT_V01_PENDING_HU, PULSE.V_CO_V01_DC_BIN, PULSE.V_CO_V01_DC_BIN_DETAIL.
-- The two PULSE views resolve the name at query time and keep working through the view in step 3.
-- DT_V01_PENDING_HU must be re-created (step 4) because its base object changes.
--
-- Owner: PROGRAMMER_DEV_ROLE owns the table and both dynamic tables. Agree with Anupam before running (his laptop
-- script may be used for something else; after step 2 it would fail on INSERT into a view, which is the intent).
-- ALREADY APPLIED on 09-Dec-2026 - do not run again (step 2 would fail: V01_DLV_HU is now a view).
-- To re-deploy: run as PROGRAMMER_DEV_ROLE, one step at a time.
-- =====================================================================================================================

use role PROGRAMMER_DEV_ROLE;
use warehouse COMPUTE_WH;

-- 1. The automatic copy. Lag DOWNSTREAM: refreshed whenever DT_V01_PENDING_HU (2 hours) needs it.
create or replace dynamic table V2RETAIL.GOLD.DT_V01_DLV_HU
  target_lag = 'DOWNSTREAM' refresh_mode = FULL initialize = ON_CREATE warehouse = COMPUTE_WH
  comment = 'Delivery x HU x article for the V01 pending reports, from BRONZE.VBFA/VEKP/VEPO (replaces the one-off manual load of GOLD.V01_DLV_HU of 16-Nov-2026). Only deliveries holding V01 stock (GOLD.DT_V01_PENDING). VENUM = '''' row = V01 delivery with no HU in SAP.'
as
with d as (
  select distinct lpad(DELIVERY, 10, '0') as DLV
  from V2RETAIL.GOLD.DT_V01_PENDING
  where coalesce(DELIVERY, '') <> ''
), x as (
  select lpad(ltrim(f.VBELV, '0'), 10, '0') as DELIVERY, lpad(ltrim(f.VBELN, '0'), 10, '0') as VENUM
  from V2RETAIL.BRONZE.VBFA f
  join d on d.DLV = lpad(ltrim(f.VBELV, '0'), 10, '0')
  where f.VBTYP_N = 'X'
  union
  select lpad(ltrim(k.VPOBJKEY, '0'), 10, '0'), k.VENUM
  from V2RETAIL.BRONZE.VEKP k
  join d on d.DLV = lpad(ltrim(k.VPOBJKEY, '0'), 10, '0')
  where k.VPOBJ in ('01', '12')
), p as (
  select VENUM, VEPOS, MATNR, VEMNG
  from V2RETAIL.BRONZE.VEPO
  where coalesce(MATNR, '') <> ''
  qualify row_number() over (partition by VENUM, VEPOS order by _LOADED_AT desc) = 1
), hu as (
  select x.DELIVERY, k.VENUM, ltrim(k.EXIDV, '0') as EXIDV, k.VPOBJ, p.MATNR, try_to_number(p.VEMNG, 15, 3) as VEMNG
  from x
  join V2RETAIL.BRONZE.VEKP k on k.VENUM = x.VENUM
  join p on p.VENUM = k.VENUM
)
select DELIVERY, VENUM, EXIDV, VPOBJ, MATNR, VEMNG,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz as LOADED_AT
from hu
union all
select d.DLV, '', '', '', '', 0::number(15, 3),
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz
from d
where not exists (select 1 from hu where hu.DELIVERY = d.DLV);

grant select on dynamic table V2RETAIL.GOLD.DT_V01_DLV_HU to role PULSE_SVC_ROLE;

-- Check before going on (expect ~27.5k deliveries with HUs, ~9 M rows, LOADED_AT = now):
-- select iff(VENUM = '', 'no HU', 'HU') k, count(*), count(distinct DELIVERY), max(LOADED_AT)
-- from V2RETAIL.GOLD.DT_V01_DLV_HU group by 1;

-- 2. Keep the manual load as a backup (drop it after a few weeks).
alter table V2RETAIL.GOLD.V01_DLV_HU rename to V2RETAIL.GOLD.V01_DLV_HU_MANUAL_20261116;

-- 3. Same name, now a view over the automatic copy, so PULSE.V_CO_V01_DC_BIN(_DETAIL) need no change.
create or replace view V2RETAIL.GOLD.V01_DLV_HU
  comment = 'Delivery x HU x article for V01 pending = GOLD.DT_V01_DLV_HU (automatic since 09-Dec-2026). Manual 16-Nov load kept in V01_DLV_HU_MANUAL_20261116.'
as select DELIVERY, VENUM, EXIDV, VPOBJ, MATNR, VEMNG, LOADED_AT from V2RETAIL.GOLD.DT_V01_DLV_HU;

-- Same readers as the manual table had on 09-Dec-2026 (SHOW GRANTS ON TABLE V2RETAIL.GOLD.V01_DLV_HU). GOLD future
-- grants may already have added some of these; granting again is harmless.
grant select on view V2RETAIL.GOLD.V01_DLV_HU to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.GOLD.V01_DLV_HU to role LOVABLE_RO;
grant select on view V2RETAIL.GOLD.V01_DLV_HU to role SRM_SERVING_RO;
grant select on view V2RETAIL.GOLD.V01_DLV_HU to role RXL_API_READ;
grant select on view V2RETAIL.GOLD.V01_DLV_HU to role CRM_DEV_ROLE;
grant select on view V2RETAIL.GOLD.V01_DLV_HU to role ROLE_SAP_ANALYST;
grant select on view V2RETAIL.GOLD.V01_DLV_HU to role ROLE_SAP_ENGINEER;
grant select on view V2RETAIL.GOLD.V01_DLV_HU to role ROLE_SAP_SERVICE;
-- A view reads with its owner's rights, so the readers above do not also need DT_V01_DLV_HU.

-- 4. Re-create DT_V01_PENDING_HU on the automatic copy. Text identical to the live one (16-Nov-2026) except the two
--    reads of V2RETAIL.GOLD.V01_DLV_HU now read V2RETAIL.GOLD.DT_V01_DLV_HU.
--    COPY GRANTS keeps today's readers (LOVABLE_RO, SRM_SERVING_RO).
create or replace dynamic table V2RETAIL.GOLD.DT_V01_PENDING_HU
  target_lag = '2 hours' refresh_mode = AUTO initialize = ON_CREATE warehouse = COMPUTE_WH
  copy grants
as
with v as (
  select PLANT, max(PLANT_NAME) PLANT_NAME, max(PLANT_TYPE) PLANT_TYPE, max(ZONE) as ZONE,
         coalesce(DELIVERY, '') DELIVERY, lpad(coalesce(DELIVERY, ''), 10, '0') DLV, ARTICLE,
         max(ARTICLE_DESC) ARTICLE_DESC, max(SEG) SEG, max(DIV) as DIV, max(SUB_DIV) SUB_DIV, max(MAJ_CAT) MAJ_CAT,
         max(MC_CODE) MC_CODE, max(MC_DESC) MC_DESC, max(MRP) MRP, max(MAP) MAP, min(GR_DATE) GR_DATE,
         sum(QTY) Q, max(REFRESHED_AT) REFRESHED_AT
  from V2RETAIL.GOLD.DT_V01_PENDING
  where (SEG in ('APP', 'GM', 'MKT') or MAJ_CAT ilike 'CO_CARRY_BAG%')
           and coalesce(DIV, '') not in ('SCRAP', 'COVID-19')   -- user 16-11-2026: trading segments only
  group by PLANT, coalesce(DELIVERY, ''), ARTICLE
), hc as (
  select DELIVERY, EXIDV, MATNR, sum(VEMNG) HQ from V2RETAIL.GOLD.DT_V01_DLV_HU where VENUM <> '' group by 1, 2, 3
), t as (
  select DELIVERY, MATNR, sum(HQ) TOT from hc group by 1, 2
), dc as (
  select DELIVERY, max(iff(VENUM <> '', 1, 0)) HAS_HU from V2RETAIL.GOLD.DT_V01_DLV_HU group by 1
), j as (
  select v.*, hc.EXIDV, hc.HQ,
         coalesce(sum(hc.HQ) over (partition by v.PLANT, v.DLV, v.ARTICLE order by hc.EXIDV
                                   rows between unbounded preceding and 1 preceding), 0) CUM
  from v join hc on hc.DELIVERY = v.DLV and hc.MATNR = v.ARTICLE
  where v.Q > 0
)
select PLANT, PLANT_NAME, PLANT_TYPE, ZONE, DELIVERY, EXIDV as HU, 'IN HU' as HU_STATUS, ARTICLE, ARTICLE_DESC, SEG, DIV,
       SUB_DIV, MAJ_CAT, MC_CODE, MC_DESC, MRP, MAP, GR_DATE, HQ as HU_ART_QTY, least(HQ, Q - CUM) as QTY, REFRESHED_AT
from j where Q - CUM > 0
union all
select v.PLANT, v.PLANT_NAME, v.PLANT_TYPE, v.ZONE, v.DELIVERY, null as HU,
       case when v.DELIVERY = '' then 'NO DELIVERY ON STOCK'
            when v.Q < 0 then 'NEGATIVE STOCK'
            when dc.DELIVERY is null then 'HU NOT LOADED YET'
            when dc.HAS_HU = 0 then 'DELIVERY NOT PACKED IN HU'
            when t.TOT is null then 'ARTICLE NOT IN ANY HU OF DELIVERY'
            else 'V01 QTY MORE THAN HU QTY' end as HU_STATUS,
       v.ARTICLE, v.ARTICLE_DESC, v.SEG, v.DIV, v.SUB_DIV, v.MAJ_CAT, v.MC_CODE, v.MC_DESC, v.MRP, v.MAP, v.GR_DATE,
       null as HU_ART_QTY, iff(v.Q < 0, v.Q, v.Q - coalesce(t.TOT, 0)) as QTY, v.REFRESHED_AT
from v left join t on t.DELIVERY = v.DLV and t.MATNR = v.ARTICLE and v.Q > 0
left join dc on dc.DELIVERY = v.DLV
where v.Q < 0 or v.Q - coalesce(t.TOT, 0) > 0;

-- 5. After the first refresh: 'HU NOT LOADED YET' should be (almost) gone for stores.
-- select HU_STATUS, count(*), round(sum(QTY)) from V2RETAIL.GOLD.DT_V01_PENDING_HU where PLANT_TYPE = 'STORE' group by 1 order by 3 desc;

-- Rollback (if needed):
--   drop view V2RETAIL.GOLD.V01_DLV_HU;
--   alter table V2RETAIL.GOLD.V01_DLV_HU_MANUAL_20261116 rename to V2RETAIL.GOLD.V01_DLV_HU;
--   re-create DT_V01_PENDING_HU with V2RETAIL.GOLD.V01_DLV_HU in hc and dc (the 16-Nov text), then
--   drop dynamic table V2RETAIL.GOLD.DT_V01_DLV_HU;
