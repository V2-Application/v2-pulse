-- =====================================================================================================================
-- Retail Ops Dashboard, card V01>1DAY'S: tile "V01 >1 DAY HU" counts each real HU once.        RUN 09-Dec-2026 ~12:50 IST
-- Created as ACCOUNTADMIN (MCP connection), then GRANT OWNERSHIP TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS.
-- Checked after: sum(HU1) = distinct store HUs with >1-day qty (8,641 with ageing to 08-Dec), Q/V1/Q unchanged.
-- Re-run ~13:35 IST the same day with SEG in ('APP','GM') (user request). Before -> after, stores:
--   total qty 9,92,065 -> 6,70,415 | >1-day qty 6,51,106 -> 4,01,996 | >1-day HUs 10,561 -> 9,435 | value 10.06 -> 9.76 Cr
--   (left out: NT carry bags CO_CARRY_BAG-PAPER / -N_WVN 3,11,700 pcs, MKT gifts 9,950 pcs)
-- =====================================================================================================================
-- Why
--   PULSE.V_RODASH_V01_SSN gives one row per store x season, and the dashboard (pulse/rodash/app.js, k = "v01") adds
--   HU1 over a store's season rows. The old HU1 = count(distinct HU) per store x season, so
--     - an HU holding articles of two seasons was counted once per season, and
--     - the placeholder '(no HU)' (stock with no HU in SAP / HU not loaded) was counted as one HU per store x season.
--   09-Dec-2026: card 5,509 HUs; real HUs with V01 stock older than 1 day at stores = 2,719.
--
-- Fix
--   Each real HU is given to ONE season: the season holding most of its >1-day qty (ties: lowest season code), and
--   HU1 counts only on that row. '(no HU)' is never counted. Q1, V1, Q and L are unchanged.
--   Checked read-only 09-Dec-2026: sum(HU1) = 2,719 = count of distinct store x HU; Q1, V1, Q identical to the live view.
--
-- ALREADY APPLIED - do not run again unless re-deploying.
-- Run as ACCOUNTADMIN, NOT as DATA_PLATFORM_ADMIN: the source view PULSE.V_CO_V01_PENDING_BI is owned by ACCOUNTADMIN and
-- only PULSE_SVC_ROLE has SELECT on it, so CREATE VIEW as DATA_PLATFORM_ADMIN fails with "Object
-- 'V2RETAIL.PULSE.V_CO_V01_PENDING_BI' does not exist or not authorized". After creating, hand the view back to its
-- owner (last statement). COPY GRANTS keeps SELECT for PULSE_SVC_ROLE and PROGRAMMER_DEV_ROLE.
-- The dashboard caches results, so the card changes at its next refresh.
-- =====================================================================================================================

use role ACCOUNTADMIN;

create or replace view V2RETAIL.PULSE.V_RODASH_V01_SSN copy grants
  comment = 'Retail Ops Dashboard V01>1DAY''S: store x season V01 pending (HU rows of V_CO_V01_PENDING_BI), segments APP and GM only (user 09-Dec-2026: no NT carry bags, no MKT). HU1 = real HUs with >1-day qty, each HU on the season with most of its >1-day qty (sums to distinct HUs per store); 09-Dec-2026.'
as
with v as (
  select PLANT, ARTICLE, MC_CODE, MAJ_CAT, HU, QTY, QTY_OVER_1D, VALUE_OVER_1D, LAST_REFRESHED
  from V2RETAIL.PULSE.V_CO_V01_PENDING_BI
  where PLANT_TYPE = 'STORE' and ROW_TYPE = 'HU' and SEG in ('APP', 'GM')   -- 09-Dec-2026 ~13:35 IST, user: APP + GM only
),
g  as (select MJ, max(SSN) SSN from V2RETAIL.PULSE.INV_GRID_MIS_DAY
       where SNAP_DATE = (select max(SNAP_DATE) from V2RETAIL.PULSE.INV_GRID_MIS_DAY) group by MJ),
b  as (select ltrim(ARTICLE, '0') A, max(SSN) SSN from V2RETAIL.SILVER.V_DC_BIN_STOCK_CLASS group by 1),
bm as (select MAJ_CAT, mode(SSN) SSN from V2RETAIL.SILVER.V_DC_BIN_STOCK_CLASS group by 1),
s as (
  select v.*, coalesce(b.SSN, g1.SSN, g2.SSN, bm.SSN, '(BLANK)') SSN
  from v
  left join V2RETAIL.SILVER.DIM_MERCH_HIERARCHY h on h.MATKL = v.MC_CODE
  left join g g1 on g1.MJ = h.WGBEZ
  left join g g2 on g2.MJ = v.MAJ_CAT
  left join b on b.A = ltrim(v.ARTICLE, '0')
  left join bm on bm.MAJ_CAT = v.MAJ_CAT
),
hs as (   -- one season per real HU with >1-day qty
  select PLANT, HU, SSN
  from s
  where HU <> '(no HU)' and QTY_OVER_1D > 0
  group by PLANT, HU, SSN
  qualify row_number() over (partition by PLANT, HU order by sum(QTY_OVER_1D) desc, SSN) = 1
)
select s.PLANT ST_CD, s.SSN,
       sum(s.QTY_OVER_1D) Q1, sum(s.VALUE_OVER_1D) V1, sum(s.QTY) Q,
       count(distinct hs.HU) HU1, max(s.LAST_REFRESHED) L
from s
left join hs on hs.PLANT = s.PLANT and hs.HU = s.HU and hs.SSN = s.SSN
group by 1, 2;

grant ownership on view V2RETAIL.PULSE.V_RODASH_V01_SSN to role DATA_PLATFORM_ADMIN copy current grants;

-- Check (expect HU1 = HUS, other figures as before):
-- select sum(Q1), sum(HU1), sum(V1), sum(Q) from V2RETAIL.PULSE.V_RODASH_V01_SSN;
-- select count(distinct PLANT || '|' || HU) HUS from V2RETAIL.PULSE.V_CO_V01_PENDING_BI
--  where PLANT_TYPE = 'STORE' and ROW_TYPE = 'HU' and HU <> '(no HU)' and QTY_OVER_1D > 0;
