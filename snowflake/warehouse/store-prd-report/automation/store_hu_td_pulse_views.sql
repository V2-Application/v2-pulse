-- STORE PRD-0005 dashboard 746b5d32 (user 12-11, Snowflake closing D-1 via build_store_hu_closing.py): HU created at store / TD HU dispatched from store (PGI + invoice +
-- gate exit) / dispatch in process. Data GOLD.STORE_HU_TD_DETAIL (load_store_hu_td.py, live SAP).
-- Dataset wm_store_prd_0005 reads V_WM_STORE_PRD_0005_BI = closing rows (ROW_TYPE CLOSING) + HU event rows (ROW_TYPE TD HU);
-- every dashboard page filters one ROW_TYPE.
create or replace view V2RETAIL.PULSE.V_WM_STORE_HU_TD copy grants comment = 'Store HU created / dispatched (PGI + invoice + gate exit) / in process, HU x article, live SAP' as
select EVENT, EVENT_DATE, to_varchar(EVENT_DATE, 'DD-MM-YYYY') as EVENT_DATE_TXT, EVENT_TIME,
       case when EVENT_DATE = convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 then 'D-1'
            when EVENT_DATE = convert_timezone('Asia/Kolkata', current_timestamp())::date - 2 then 'D-2' else 'EARLIER' end as DAY_FLAG,
       STORE_CODE, STORE_NAME, STORE_CODE || ' - ' || coalesce(STORE_NAME, '') as STORE, ZONE, REGION, STATE, STORE_STATUS,
       HU, to_varchar(HU_CREATED_DATE, 'DD-MM-YYYY') as HU_CREATED_DATE, HU_CREATED_TIME, CREATED_BY,
       nvl(DISPATCH_STAGE, '') as DISPATCH_STAGE, nvl(DELIVERY, '') as DELIVERY, nvl(DLV_TYPE, '') as DLV_TYPE,
       nvl(TO_PLANT, '') as TO_PLANT, nvl(TO_PLANT_NAME, '') as TO_PLANT_NAME, to_varchar(PGI_DATE, 'DD-MM-YYYY') as PGI_DATE,
       nvl(INVOICE, '') as INVOICE, nvl(GATE_PASS, '') as GATE_PASS, nvl(GATE_EXIT_NO, '') as GATE_EXIT_NO,
       to_varchar(EXIT_DATE, 'DD-MM-YYYY') as EXIT_DATE, nvl(EXIT_TIME, '') as EXIT_TIME, nvl(VEHICLE, '') as VEHICLE,
       nvl(SLOC, '') as SLOC, ARTICLE, ARTICLE_DESC, SEG, DIV, SUB_DIV, MAJ_CAT, MC_DESC, GEN_ART, COLOR, SIZE, QTY,
       iff(EVENT = 'CREATED', HU, null) as CREATED_HU, iff(EVENT = 'CREATED', QTY, 0) as CREATED_QTY,
       iff(EVENT = 'DISPATCHED', HU, null) as DISPATCHED_HU, iff(EVENT = 'DISPATCHED', QTY, 0) as DISPATCHED_QTY,
       iff(EVENT = 'IN PROCESS', HU, null) as IN_PROCESS_HU, iff(EVENT = 'IN PROCESS', QTY, 0) as IN_PROCESS_QTY,
       to_varchar(REFRESHED_AT, 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED
  from V2RETAIL.GOLD.STORE_HU_TD_DETAIL;

create or replace view V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI copy grants comment = 'STORE PRD-0005 dashboard dataset: ROW_TYPE CLOSING (V_WM_STORE_PRD_0005_HU_ART) + ROW_TYPE TD HU (V_WM_STORE_HU_TD)' as
select 'CLOSING' as ROW_TYPE, c.*,
       null::varchar as EVENT, null::date as EVENT_DATE, null::varchar as EVENT_DATE_TXT, null::varchar as EVENT_TIME,
       null::varchar as DAY_FLAG, null::varchar as HU_CREATED_TIME, null::varchar as CREATED_BY, null::varchar as DISPATCH_STAGE,
       null::varchar as DELIVERY, null::varchar as DLV_TYPE, null::varchar as TO_PLANT, null::varchar as TO_PLANT_NAME,
       null::varchar as PGI_DATE, null::varchar as INVOICE, null::varchar as GATE_PASS, null::varchar as GATE_EXIT_NO,
       null::varchar as EXIT_DATE, null::varchar as EXIT_TIME, null::varchar as VEHICLE, null::varchar as SLOC,
       null::varchar as CREATED_HU, null::float as CREATED_QTY, null::varchar as DISPATCHED_HU, null::float as DISPATCHED_QTY,
       null::varchar as IN_PROCESS_HU, null::float as IN_PROCESS_QTY
  from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART c
union all
select 'TD HU', null::date as CLOSING_DATE, null::varchar as CLOSING_DATE_TXT, t.STORE_CODE as STORE_CODE, t.STORE_NAME as STORE_NAME, t.STORE as STORE, t.ZONE as ZONE, t.REGION as REGION, t.STATE as STATE, t.STORE_STATUS as STORE_STATUS, null::varchar as STOCK_TYPE, t.HU as HU, null::date as HU_DATE, t.HU_CREATED_DATE as HU_DATE_TXT, null::varchar as PACK_OBJECT, null::varchar as PACK_MAT, null::number(38,3) as AGING_DAYS, null::varchar as AGING_BUCKET, t.SEG as SEG, t.DIV as DIV, t.SUB_DIV as SUB_DIV, t.MAJ_CAT as MAJ_CAT, null::varchar as MC_CODE, t.MC_DESC as MC_DESC, null::varchar as SSN, t.GEN_ART as GEN_ART, t.ARTICLE as ARTICLE, t.ARTICLE_DESC as ARTICLE_DESC, t.COLOR as COLOR, t.SIZE as SIZE, null::number(38,3) as MRP, null::number(38,3) as HU_PACKED_QTY, null::number(38,3) as QTY, null::number(38,3) as RATE, null::number(38,3) as VALUE, null::timestamp_ntz as REFRESHED_AT, t.LAST_REFRESHED as LAST_REFRESHED,
       t.EVENT, t.EVENT_DATE, t.EVENT_DATE_TXT, t.EVENT_TIME, t.DAY_FLAG, t.HU_CREATED_TIME, t.CREATED_BY, t.DISPATCH_STAGE,
       t.DELIVERY, t.DLV_TYPE, t.TO_PLANT, t.TO_PLANT_NAME, t.PGI_DATE, t.INVOICE, t.GATE_PASS, t.GATE_EXIT_NO, t.EXIT_DATE,
       t.EXIT_TIME, t.VEHICLE, t.SLOC, t.CREATED_HU, t.CREATED_QTY, t.DISPATCHED_HU, t.DISPATCHED_QTY, t.IN_PROCESS_HU,
       t.IN_PROCESS_QTY
  from V2RETAIL.PULSE.V_WM_STORE_HU_TD t;

grant select on view V2RETAIL.PULSE.V_WM_STORE_HU_TD to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI to role PULSE_SVC_ROLE;
