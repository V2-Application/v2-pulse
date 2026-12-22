-- =============================================================================================
-- 02_bd_rent_report_views.sql  (17-Dec-2026)
--
-- Why: same request as 01 (BD payment reports on V2Pulse), for Rent and Advance rent.
-- What: two read-only views over the BD share sheets in GOLD, one line per site, with BD manager,
--   zone (GOLD.DIM_ORG_STORE_HIERARCHY) and state.
--   PULSE.V_BD_RENT_REPORT          <- GOLD.BDM_PAYMENT_MASTER__RENT      (96 sites)
--   PULSE.V_BD_ADVANCE_RENT_REPORT  <- GOLD.BDM_PAYMENT_MASTER__ADV_RENT  (16 sites)
-- Rules:
--   Rent: the sheet's own columns, nothing computed. The six month columns (C_2026_07_01... etc.) are
--     left out: their names change with the sheet and they are all empty on 17-Dec.
--     On 17-Dec only 18 of 96 sites have a rent figure; the rest carry DATA_NOTE 'RENT NOT FILLED IN SHEET'.
--   Advance rent: ADJUSTED_AMNT holds an amount on one line and 1 / 0.63 (a flag or share) on five
--     others, so it counts as an amount only above 1.01; those five lines carry a DATA_NOTE.
--     BALANCE_TO_ADJUST = advance paid - adjusted amount - received back, never negative.
--     This rule is an assumption (not confirmed by BD).
-- Nothing in the sheets is corrected here.
-- Owner DATA_PLATFORM_ADMIN (creator); SELECT reaches PULSE_SVC_ROLE through the schema's future grants.
-- Undo: drop view V2RETAIL.PULSE.V_BD_RENT_REPORT; drop view V2RETAIL.PULSE.V_BD_ADVANCE_RENT_REPORT;
-- =============================================================================================

create view if not exists V2RETAIL.PULSE.V_BD_RENT_REPORT
  comment = 'BD rent report, one line per site (BD manager / zone / state added). Source: GOLD.BDM_PAYMENT_MASTER__RENT. See snowflake/bd-sd-report.'
as
with zone as (
  select STORE_CODE, ZONE_CODE from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY
), r as (
  select r.*, upper(trim(r.ST_CD)) CODE, count(*) over (partition by upper(trim(r.ST_CD))) CODE_LINES
  from V2RETAIL.GOLD.BDM_PAYMENT_MASTER__RENT r where r.SR_NO is not null
)
select row_number() over (order by r.ROW_NUM) SR_NO,
       r.SITE_NAME, r.CODE SITE_CODE, r.BD_RM_NAME BD_MANAGER_NM, zone.ZONE_CODE ZONE, r.STATE,
       r.ST_OP_DATE ST_OP_DT, r.MOU_RENT, r.FNL_RENT, r.NO_OF_MNTH,
       r.RENT_TO_BE_PAID, r.RENT_PAID, r.DIFF, r.RENT_STATUS, r.REMARKS,
       nullif(array_to_string(array_construct_compact(
         iff(r.CODE is null, 'NO STORE CODE', null),
         iff(r.CODE is not null and r.CODE_LINES > 1, 'CODE REPEATED IN SHEET', null),
         iff(r.MOU_RENT is null and r.FNL_RENT is null, 'RENT NOT FILLED IN SHEET', null),
         iff(r.BD_RM_NAME is null, 'NO BD MANAGER', null)), '; '), '') DATA_NOTE,
       r.LAST_REFRESHED
from r left join zone on zone.STORE_CODE = r.CODE
order by SR_NO;

create view if not exists V2RETAIL.PULSE.V_BD_ADVANCE_RENT_REPORT
  comment = 'BD advance rent report, one line per site (BD manager / zone / state added). Source: GOLD.BDM_PAYMENT_MASTER__ADV_RENT. See snowflake/bd-sd-report.'
as
with zone as (
  select STORE_CODE, ZONE_CODE from V2RETAIL.GOLD.DIM_ORG_STORE_HIERARCHY
), a as (
  select a.*, upper(trim(a.ST_CD)) CODE, count(*) over (partition by upper(trim(a.ST_CD))) CODE_LINES,
         iff(a.ADJUSTED_AMNT > 1.01, a.ADJUSTED_AMNT, null) ADJUSTED
  from V2RETAIL.GOLD.BDM_PAYMENT_MASTER__ADV_RENT a where a.SR_NO is not null
)
select row_number() over (order by a.ROW_NUM) SR_NO,
       a.SITE_NAME, a.CODE SITE_CODE, a.BD_RM_NAME BD_MANAGER_NM, zone.ZONE_CODE ZONE, a.STATE,
       a.ST_OP_DATE ST_OP_DT, a.MOU_RENT, a.FNL_RENT,
       a.ADV_RENT_PAID TTL_ADV_RENT_PAID, a.NO_OF_MONTH NO_OF_MNTH,
       a.ADJUSTED ADJUSTED_AMOUNT, a.ADV_RENT_RECEIVED RECEIVED_BACK,
       iff(a.ADV_RENT_PAID is null, null,
           greatest(a.ADV_RENT_PAID - coalesce(a.ADJUSTED, 0) - coalesce(a.ADV_RENT_RECEIVED, 0), 0)) BALANCE_TO_ADJUST,
       a.REMARKS,
       nullif(array_to_string(array_construct_compact(
         iff(a.CODE is null, 'NO STORE CODE', null),
         iff(a.CODE is not null and a.CODE_LINES > 1, 'CODE REPEATED IN SHEET', null),
         iff(a.ADV_RENT_PAID is null, 'NO ADVANCE AMOUNT IN SHEET', null),
         iff(a.ADJUSTED_AMNT between 0 and 1.01, 'ADJUSTED COLUMN HOLDS ' || to_varchar(a.ADJUSTED_AMNT) || ', NOT AN AMOUNT', null)), '; '), '') DATA_NOTE,
       a.LAST_REFRESHED
from a left join zone on zone.STORE_CODE = a.CODE
order by SR_NO;
