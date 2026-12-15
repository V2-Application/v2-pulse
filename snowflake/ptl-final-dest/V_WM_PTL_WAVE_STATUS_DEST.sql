create or replace view V_WM_PTL_WAVE_STATUS_DEST(
	PTL_TYPE,
	DC,
	STORAGE_TYPE,
	STORAGE_TYPE_NM,
	WAVE_DT,
	WAVE_DAY,
	WAVE_MONTH,
	WAVE_YEAR,
	WAVE,
	ZONE,
	LOCATION,
	BIN,
	CRATE,
	BIN_STATUS,
	ARTICLES,
	QTY_BGT,
	QTY_DONE,
	QTY_SHORT,
	QTY_PENDING,
	LAST_REFRESHED,
	BIN_DONE_KEY,
	BIN_PEND_KEY,
	PEND_AGE_DAYS,
	ROW_SRC,
	FLOW_TYPE,
	FLOW_STEP,
	FLOW_NEXT,
	FLOW_QTY,
	FLOW_ARTS,
	FLOW_LAST_MOVE,
	FLOW_AGE_DAYS,
	FLOW_QTY_AGE,
	FLOW_AGE_BUCKET,
	FLOW_BIN_KEY,
	FINAL_DEST,
	FINAL_DEST_ALL,
	FINAL_DEST_CNT
) COMMENT='PTL picking dashboard f38db886: V_WM_PTL_WAVE_STATUS + FINAL_DEST (destination store list from ZWM_WAVE_ZONE_OD DWERKS / ZGRT_BINPICK RWERKS) 15-Dec-2026'
 as
with dg as (
  select to_varchar(WAVE) W, LGPLA, ltrim(CRATE,'0') CR, listagg(distinct DWERKS, ', ') within group (order by DWERKS) D, array_agg(distinct DWERKS) within group (order by DWERKS) A, count(distinct DWERKS) N
  from V2RETAIL.BRONZE.ZWM_WAVE_ZONE_OD
  where WAVE in (select distinct WAVE from V2RETAIL.GOLD.PTL_WAVE_STATUS) and nullif(trim(DWERKS),'') is not null
  group by 1,2,3),
db as (
  select ltrim(PICKLIST,'0') W, LGPLA, listagg(distinct RWERKS, ', ') within group (order by RWERKS) D, array_agg(distinct RWERKS) within group (order by RWERKS) A, count(distinct RWERKS) N
  from V2RETAIL.BRONZE.ZGRT_BINPICK where nullif(trim(RWERKS),'') is not null group by 1,2)
select v.*,
  case when v.ROW_SRC <> 'STATUS' then null
       when coalesce(b.N, g.N, 0) = 0 then '(not found)'
       when coalesce(b.N, g.N) <= 3 then coalesce(b.D, g.D)
       else array_to_string(array_slice(coalesce(b.A, g.A), 0, 3), ', ') || ' +' || (coalesce(b.N, g.N) - 3) || ' more' end as FINAL_DEST,
  case when v.ROW_SRC <> 'STATUS' then null else coalesce(b.D, g.D, '(not found)') end as FINAL_DEST_ALL,
  case when v.ROW_SRC = 'STATUS' then coalesce(iff(v.PTL_TYPE = 'PTL-BIN TO BIN', b.N, g.N), 0) end as FINAL_DEST_CNT
from V2RETAIL.PULSE.V_WM_PTL_WAVE_STATUS v
left join dg g on v.PTL_TYPE <> 'PTL-BIN TO BIN' and g.W = to_varchar(v.WAVE) and g.LGPLA = v.BIN and g.CR = v.CRATE
left join db b on v.PTL_TYPE = 'PTL-BIN TO BIN' and b.W = ltrim(to_varchar(v.WAVE),'0') and b.LGPLA = v.BIN;