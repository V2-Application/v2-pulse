create or replace view V2RETAIL.PULSE.V_SCM_HU_JOURNEY
comment='HU JOURNEY (01-RDC TO HUB TO STR HU WISE SUMMARY REPORT format): one row per HU sent RDC -> hub (GOLD.RDC_INV_HUB_GRC_HU, rolling last 30 days of RDC gate exit) with hub GRC (GOLD.HUB_GRC_HU_ART), hub -> store dispatch (GOLD.HUB_DISPATCH_HU) and store GRC (GOLD.HUB_DISPATCH_STORE_GRC; store GRC qty = HU pack qty when all items received, source GR_QTY is per delivery line). Budget TAT = BRONZE.SCM_RDC_HUB_TAT days x 24. No source: batch no, driver no, vehicle arrival / unloading / manpower, store gate entry, hub->store e-way bill. 15-Dec-2026.'
as
with today as (select convert_timezone('Asia/Kolkata', current_timestamp())::date d),
r as (select * from GOLD.RDC_INV_HUB_GRC_HU),
hk as (select ltrim(HU,'0') HUK from r),
vk as (select VENUM, coalesce(try_to_date(ERDAT,'YYYYMMDD'), try_to_date(left(ERDAT,10))) ERDT
       from BRONZE.VEKP where VENUM in (select VENUM from r)
       qualify row_number() over (partition by VENUM order by _LOADED_AT desc) = 1),
gx as (select GATE_EXIT_NO, INVOICE_NO, max(nullif(EWAY_BILL_NO,'')) EWAY from GOLD.RDC_GATE_EXIT_DETAIL group by 1,2),
hg as (select ltrim(HU,'0') HUK, max(GRC_NO) GRC_NO, max(GRC_DATE) GRC_DATE, max(GRC_TIME) GRC_TIME, max(GRC_BY) GRC_BY, sum(QTY) QTY, sum(VALUE) VAL
       from GOLD.HUB_GRC_HU_ART where ltrim(HU,'0') in (select HUK from hk) group by 1),
pr as (select distinct ltrim(HU,'0') HUK from GOLD.HUB_PRD_LIVE where ltrim(HU,'0') in (select HUK from hk)),
d as (select ltrim(HU,'0') HUK, * from GOLD.HUB_DISPATCH_HU where ltrim(HU,'0') in (select HUK from hk)
      qualify row_number() over (partition by ltrim(HU,'0') order by GATE_EXIT_DATE desc, GATE_EXIT_TIME desc) = 1),
s as (select ltrim(HU,'0') HUK, * from GOLD.HUB_DISPATCH_STORE_GRC where ltrim(HU,'0') in (select HUK from hk)),
t as (select RDC_CD, HUB_CODE, max(TAT_DAYS) TAT_DAYS from BRONZE.SCM_RDC_HUB_TAT group by 1,2),
j as (
select r.*, ltrim(r.HU,'0') HUK, vk.ERDT, gx.EWAY, t.TAT_DAYS,
       hg.GRC_NO H_GRC_NO, hg.GRC_DATE H_GRC_DATE, hg.GRC_TIME H_GRC_TIME, hg.GRC_BY H_GRC_BY, hg.QTY H_QTY, hg.VAL H_VAL, pr.HUK PRD_HUK,
       d.HUK D_HUK, d.GATE_EXIT_DATE D_GX_DATE, d.GATE_EXIT_TIME D_GX_TIME, d.GATE_EXIT_NO D_GX_NO, d.HUB_TO_ST_INV_NO D_INV_NO, d.HUB_TO_ST_INV_DATE D_INV_DATE,
       d.QTY D_QTY, d.VALUE D_VAL, d.LR_NO D_LR, d.SEAL_NO D_SEAL, d.VEHICLE_NO D_VEH, d.TRANSPORTER D_TPT, d.DRIVER D_DRV, d.STORE_CODE D_STORE,
       s.STORE_GRC_DOC S_GRC_NO, s.STORE_GRC_DATE S_GRC_DATE, s.STORE_GRC_TIME S_GRC_TIME, case when s.STORE_GRC_STATUS='GRC DONE' then s.PACK_QTY end S_QTY, s.ITEMS S_ITEMS, s.GR_ITEMS S_GR_ITEMS, s.STORE_GRC_STATUS S_STATUS
from r
left join vk on vk.VENUM = r.VENUM
left join gx on gx.GATE_EXIT_NO = r.GATE_EXIT_NO and gx.INVOICE_NO = r.INVOICE_NO
left join t on t.RDC_CD = r.RDC_CODE and t.HUB_CODE = r.HUB_CODE
left join hg on hg.HUK = ltrim(r.HU,'0')
left join pr on pr.HUK = ltrim(r.HU,'0')
left join d on d.HUK = ltrim(r.HU,'0')
left join s on s.HUK = d.HUK and s.HUB_TO_ST_DELIVERY = d.HUB_TO_ST_DELIVERY),
k as (
select j.*,
  case when S_STATUS = 'GRC DONE' then 'STORE GRC DONE'
       when S_STATUS = 'GRC PARTIAL' then 'STORE GRC PARTIAL'
       when D_HUK is not null then 'INT- HUB TO STR'
       when coalesce(H_GRC_NO, nullif(GRC_NO,'')) is not null or PRD_HUK is not null then 'HUB PRD'
       when HU_STATUS = 'SHORT AT HUB' then 'SHORT AT HUB'
       when nullif(GATE_ENTRY_NO,'') is not null then 'GE DONE, GRC PEND'
       else 'INT-RDC TO HUB' end CURR_PROCESS,
  coalesce(H_GRC_DATE, GRC_DATE) HUB_GRC_DT
from j)
select
  case when CURR_PROCESS = 'STORE GRC DONE' then 'DONE' else 'PEND' end as SHEET,
  RDC_CODE as RDC_CD, RDC_NAME as RDC_NM, HUB_CODE as HUB_CD, HUB_NAME as HUB_NM, STORE as ST_CD, STORE_NAME as ST_NM,
  ERDT as HU_CR_DATE, HUK as HU_NO, nullif(ltrim(EXTERNAL_HU,'0'),'') as EX_HU_NO, HU_QTY as QTY, HU_VALUE as VALUE,
  CURR_PROCESS,
  datediff(day, case CURR_PROCESS when 'STORE GRC DONE' then D_GX_DATE when 'STORE GRC PARTIAL' then D_GX_DATE when 'INT- HUB TO STR' then D_GX_DATE
                     when 'HUB PRD' then coalesce(HUB_GRC_DT, ENTRY_DATE, EXIT_DATE) when 'GE DONE, GRC PEND' then ENTRY_DATE when 'SHORT AT HUB' then ENTRY_DATE else EXIT_DATE end,
                case when CURR_PROCESS = 'STORE GRC DONE' then S_GRC_DATE else (select d from today) end) as CURR_PROCESS_AGING,
  datediff(day, coalesce(ERDT, EXIT_DATE), case when CURR_PROCESS = 'STORE GRC DONE' then S_GRC_DATE else (select d from today) end) as TTL_HU_AGING,
  GATE_EXIT_NO, EXIT_DATE as DISPATCH_DATE, EXIT_TIME as DISPATCH_TM, VEHICLE_NO, TRANSPORTER as TRANSPORTER_NAME,
  INVOICE_DATE as RDC_TO_HUB_INV_DATE, INVOICE_NO as RDC_TO_HUB_INV_NO, EWAY as EWAY_BILL_NO, ltrim(SEAL_NO,'0') as SEAL_NO, ltrim(LR_NO,'0') as LR_NO, DRIVER_NAME,
  TAT_DAYS * 24 as HUB_TAT_BGT_HRS, TRANSIT_HOURS as HUB_TAT_ACT_HRS, TRANSIT_HOURS - TAT_DAYS * 24 as HUB_TAT_DIFF_HRS,
  nullif(GATE_ENTRY_NO,'') as HUB_GATE_ENTRY_NO, ENTRY_DATE as HUB_GATE_ENTRY_DT, nullif(ENTRY_TIME,'') as HUB_GATE_ENTRY_TM,
  coalesce(H_GRC_NO, nullif(GRC_NO,'')) as HUB_GRC_NO, HUB_GRC_DT, coalesce(H_GRC_TIME, nullif(GRC_TIME,'')) as HUB_GRC_TM, coalesce(H_GRC_BY, nullif(GRC_BY,'')) as HUB_GRC_BY,
  H_QTY as HUB_GRC_QTY, H_VAL as HUB_GRC_VAL,
  case when H_QTY is not null then HU_QTY - H_QTY end as HUB_DIFF_QTY, case when H_VAL is not null then HU_VALUE - H_VAL end as HUB_DIFF_VAL,
  D_INV_NO as HUB_TO_ST_INV_NO, D_INV_DATE as HUB_TO_ST_INV_DATE, D_QTY as HUB_TO_ST_QTY, D_VAL as HUB_TO_ST_VAL,
  D_GX_NO as HUB_GATE_EXIT_NO, D_GX_DATE as HUB_GATE_EXIT_DT, D_GX_TIME as HUB_GATE_EXIT_TM,
  ltrim(D_LR,'0') as HUB_LR_NO, ltrim(D_SEAL,'0') as HUB_SEAL_NO, D_VEH as HUB_VEHICLE_NO, D_TPT as HUB_TRANSPORTER_NM, D_DRV as HUB_DRIVER_NM,
  S_GRC_NO as ST_GRC_NO, S_GRC_DATE as ST_GRC_DT, S_GRC_TIME as ST_GRC_TM, S_QTY as ST_GRC_QTY, case when S_QTY is not null then D_VAL end as ST_GRC_VAL,
  case when S_QTY is not null then D_QTY - S_QTY end as ST_DIFF_QTY, S_ITEMS as ST_HU_ITEMS, S_GR_ITEMS as ST_GRC_ITEMS, S_STATUS as ST_GRC_STATUS,
  case when coalesce(H_GRC_NO, nullif(GRC_NO,'')) is not null or PRD_HUK is not null or D_HUK is not null then 1 else 0 end as F_HUB_GRC,
  case when D_HUK is not null then 1 else 0 end as F_HUB_DISP,
  case when S_STATUS = 'GRC DONE' then 1 else 0 end as F_ST_GRC,
  1 - F_HUB_GRC as DIFF_RDC_TO_HUB, F_HUB_GRC - F_HUB_DISP as DIFF_HUB_DISP, F_HUB_DISP - F_ST_GRC as DIFF_ST_GRC,
  case when CURR_PROCESS = 'STORE GRC DONE' then '0) DONE' when CURR_PROCESS_AGING <= 1 then '1) 0-1 DAY' when CURR_PROCESS_AGING <= 3 then '2) 2-3 DAYS'
       when CURR_PROCESS_AGING <= 7 then '3) 4-7 DAYS' else '4) 8+ DAYS' end as CURR_AGE_BUCKET,
  to_char(REFRESHED_AT, 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED
from k;
grant select on view V2RETAIL.PULSE.V_SCM_HU_JOURNEY to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_SCM_HU_JOURNEY to role PROGRAMMER_DEV_ROLE;
