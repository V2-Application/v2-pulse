create or replace view V_WM_HUB_PRD_HU_ART_OD(
	PUR_DATE,
	SWERKS,
	SRC_NAME,
	HUB,
	HUB_NAME,
	STORE_WERKS,
	STORE_NAME,
	DELIVERY,
	HU,
	HU_TYPE,
	GRC_MBLNR,
	GRC_DATE,
	GRC_TIME,
	GRC_BY,
	AGING,
	HUB_DO,
	SEG,
	DIV,
	SUB_DIV,
	MAJ_CAT,
	MC_CODE,
	MC_DESC,
	SSN,
	GEN_ART,
	ARTICLE,
	ARTICLE_DESC,
	COLOR,
	SIZE,
	MRP,
	QTY,
	MAP,
	VALUE,
	AGING_BUCKET,
	HU_0_3,
	HU_4P,
	VALUE_0_3,
	VALUE_4P,
	LAST_REFRESHED,
	HU_CREATED_DATE,
	ORIGINAL_HU_CREATED_DATE,
	SWAPPED_HU,
	OLD_HU,
	DAYS_SINCE_ORIGINAL_HU
) COMMENT='HUB PRD report (master wm-hub-prd) = GOLD.V_HUB_PRD_HU_ART + the PULSE.V_WM_HUB_PRD_HU_ART columns (AGING_BUCKET 01) 0-3 days / 02) 4+ days, HU_0_3 / HU_4P, VALUE_0_3 / VALUE_4P, LAST_REFRESHED from GOLD.HUB_PRD_LIVE) + HU_CREATED_DATE (SAP BRONZE.VEKP), ORIGINAL_HU_CREATED_DATE (HUs created by an HU swap = old HU SAP creation date, else HU_CREATED_DATE), SWAPPED_HU (Y/N), OLD_HU, DAYS_SINCE_ORIGINAL_HU. 05-Nov-2026 user request.'
 as
with sw as (
  select ltrim(s.NEW_HU, '0') as NEW_HU, any_value(ltrim(s.OLD_HU, '0')) as OLD_HU, min(try_to_date(v.ERDAT, 'YYYYMMDD')) as OLD_ERDAT
  from V2RETAIL.GOLD.V_HU_SWAP_DETAIL s
  left join V2RETAIL.BRONZE.VEKP v on ltrim(v.EXIDV, '0') = ltrim(s.OLD_HU, '0')
  group by 1
), hu as (
  select ltrim(v.EXIDV, '0') as HU, min(try_to_date(v.ERDAT, 'YYYYMMDD')) as ERDAT
  from V2RETAIL.BRONZE.VEKP v
  where ltrim(v.EXIDV, '0') in (select distinct ltrim(HU, '0') from V2RETAIL.GOLD.V_HUB_PRD_HU_ART)
  group by 1
), rf as (
  select to_char(max(REFRESHED_AT), 'DD-MM-YYYY HH24:MI') || ' (live SAP, every 30 min)' as LAST_REFRESHED from V2RETAIL.GOLD.HUB_PRD_LIVE
)
select g.*,
       iff(g.AGING <= 3, '01) 0-3 days', '02) 4+ days') as AGING_BUCKET,
       iff(g.AGING <= 3, g.HU, null) as HU_0_3,
       iff(g.AGING <= 3, null, g.HU) as HU_4P,
       iff(g.AGING <= 3, g.VALUE, 0) as VALUE_0_3,
       iff(g.AGING <= 3, 0, g.VALUE) as VALUE_4P,
       rf.LAST_REFRESHED,
       hu.ERDAT as HU_CREATED_DATE,
       iff(sw.NEW_HU is null, hu.ERDAT, least(coalesce(sw.OLD_ERDAT, hu.ERDAT), coalesce(hu.ERDAT, sw.OLD_ERDAT))) as ORIGINAL_HU_CREATED_DATE,
       iff(sw.NEW_HU is null, 'N', 'Y') as SWAPPED_HU,
       sw.OLD_HU,
       datediff(day, ORIGINAL_HU_CREATED_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) as DAYS_SINCE_ORIGINAL_HU
from V2RETAIL.GOLD.V_HUB_PRD_HU_ART g
cross join rf
left join hu on hu.HU = ltrim(g.HU, '0')
left join sw on sw.NEW_HU = ltrim(g.HU, '0');