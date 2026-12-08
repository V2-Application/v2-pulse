create or replace view V_WM_RDC_PRD_HU_ART_OD4(
	RUN_DATE,
	RDC,
	RDC_NAME,
	STORE,
	STORE_NAME,
	VIA_HUB,
	VIA_HUB_NAME,
	SLOC,
	DELIVERY,
	DO_DATE,
	HU,
	EXT_HU,
	HU_CREATED_DATE,
	AGING,
	AGING_BUCKET,
	DCLA_STATUS,
	DCLA_DATE,
	PALETTE,
	CLA_BIN,
	SEG,
	DIV,
	SUB_DIV,
	MAJ_CAT,
	MC_CODE,
	MC_DESC,
	ARTICLE,
	ARTICLE_DESC,
	COLOR,
	SIZE,
	MRP,
	QTY,
	RATE,
	VALUE,
	DCLA_DONE_HU,
	DCLA_PEND_HU,
	STORE_STATUS,
	STORE_TYPE,
	STORE_CATEGORY,
	LAST_REFRESHED,
	ORIGINAL_HU_CREATED_DATE,
	SWAPPED_HU,
	OLD_HU,
	AGING_ORIGINAL,
	AGING_ORIGINAL_BUCKET,
	SWAPPED_HU_NO,
	HU_TYPE,
	AGING_BUCKET_DTL
) COMMENT='RDC PRD dashboard (dataset wm_rdc_prd): same definition as PULSE.V_WM_RDC_PRD_HU_ART_OD (10-Nov version; that view is owned by ACCOUNTADMIN so it cannot be referenced) + AGING_BUCKET_DTL (0-1 DAYS = aging 0-1, 2-3 DAYS = aging 2-3 (label 1-3 -> 2-3 on 19-Nov-2026), 4-7, 8+; snapshot data has no aging 0). 16-Nov-2026 user request. Keep in sync if OD changes.'
 as
with sw as (
  select ltrim(s.NEW_HU, '0') as NEW_HU, any_value(ltrim(s.OLD_HU, '0')) as OLD_HU, min(try_to_date(v.ERDAT, 'YYYYMMDD')) as OLD_ERDAT
  from V2RETAIL.GOLD.V_HU_SWAP_DETAIL s
  left join V2RETAIL.BRONZE.VEKP v on ltrim(v.EXIDV, '0') = ltrim(s.OLD_HU, '0')
  group by 1
),
gr as (select distinct ltrim(SAP_HU_ID, '0') as HU from V2RETAIL.BRONZE.ZGRT_ORDCONF_OPEN where nvl(ltrim(SAP_HU_ID, '0'), '') <> ''),
lt as (select to_char(convert_timezone('Asia/Kolkata', to_timestamp_ltz(SYSTEM$LAST_CHANGE_COMMIT_TIME('V2RETAIL.BRONZE.ZWM_PRD_DATE1')::number, 9)), 'DD-MM-YYYY HH24:MI') as LOADED_IST)
select g.RUN_DATE, g.RDC, g.RDC_NAME, g.STORE, g.STORE_NAME,
       coalesce(nullif(g.VIA_HUB, ''), 'DIRECT') as VIA_HUB,
       iff(nullif(g.VIA_HUB, '') is null, 'DIRECT TO STORE', g.VIA_HUB_NAME) as VIA_HUB_NAME,
       g.SLOC, g.DELIVERY, g.DO_DATE, g.HU, g.EXT_HU, g.HU_CREATED_DATE, g.AGING, g.AGING_BUCKET, g.DCLA_STATUS, g.DCLA_DATE,
       g.PALETTE, g.CLA_BIN, g.SEG, g.DIV, g.SUB_DIV, g.MAJ_CAT, g.MC_CODE, g.MC_DESC, g.ARTICLE, g.ARTICLE_DESC, g.COLOR, g.SIZE,
       g.MRP, g.QTY, g.RATE, g.VALUE,
       iff(g.DCLA_STATUS = 'DCLA DONE', g.HU, null) as DCLA_DONE_HU,
       iff(g.DCLA_STATUS = 'DCLA DONE', null, g.HU) as DCLA_PEND_HU,
       m.ST_STAT as STORE_STATUS, m.ST_TYP as STORE_TYPE, coalesce(nullif(m.OLD_NEW, ''), 'NA') as STORE_CATEGORY,
       coalesce(lt.LOADED_IST || ' IST', 'NA') || ' | SAP snapshot ' || to_char(g.RUN_DATE, 'DD-MM-YYYY') as LAST_REFRESHED,
       least(g.HU_CREATED_DATE, coalesce(sw.OLD_ERDAT, g.HU_CREATED_DATE)) as ORIGINAL_HU_CREATED_DATE,
       iff(sw.NEW_HU is null, 'N', 'Y') as SWAPPED_HU,
       sw.OLD_HU,
       datediff(day, ORIGINAL_HU_CREATED_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) as AGING_ORIGINAL,
       case when AGING_ORIGINAL <= 3 then '0-3 DAYS' when AGING_ORIGINAL <= 7 then '4-7 DAYS' else '8+ DAYS' end as AGING_ORIGINAL_BUCKET,
       iff(sw.NEW_HU is null, null, g.HU) as SWAPPED_HU_NO,
       iff(gr.HU is null, 'FRESH', 'GRT') as HU_TYPE,
       case when g.AGING <= 1 then '0-1 DAYS' when g.AGING <= 3 then '2-3 DAYS' when g.AGING <= 7 then '4-7 DAYS' else '8+ DAYS' end as AGING_BUCKET_DTL
from V2RETAIL.GOLD.V_RDC_PRD_HU_ART g
cross join lt
left join V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER m on m.ST_CD = g.STORE
left join sw on sw.NEW_HU = ltrim(g.HU, '0')
left join gr on gr.HU = ltrim(g.HU, '0');