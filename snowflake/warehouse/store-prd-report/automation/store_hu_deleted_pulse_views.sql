-- STORE PRD-0005 dashboard 746b5d32 (user 16-11-2026): HUs deleted at stores + stock transfer 0005 -> 0001
-- Data GOLD.STORE_HU_DELETED_DETAIL (build_store_hu_deleted.py, run by build_store_hu_closing.py 07:30). Statements split by double semicolons.
create or replace view V2RETAIL.PULSE.V_WM_STORE_HU_DELETED copy grants comment = 'Store HUs deleted (SAP status 0060) + stock transfer 0005 to 0001, HU x article' as
select EVENT, EVENT_DATE, to_varchar(EVENT_DATE, 'DD-MM-YYYY') as EVENT_DATE_TXT,
       case when EVENT_DATE = convert_timezone('Asia/Kolkata', current_timestamp())::date - 1 then 'D-1'
            when EVENT_DATE = convert_timezone('Asia/Kolkata', current_timestamp())::date - 2 then 'D-2' else 'EARLIER' end as DAY_FLAG,
       STORE_CODE, STORE_NAME, STORE_CODE || ' - ' || coalesce(STORE_NAME, '') as STORE, ZONE, REGION, STATE, STORE_STATUS,
       nvl(HU, '') as HU, HU_CREATED_DATE, to_varchar(HU_CREATED_DATE, 'DD-MM-YYYY') as HU_CREATED_DATE_TXT,
       datediff(day, HU_CREATED_DATE, EVENT_DATE) as DAYS_IN_PRD, '0005 TO 0001' as SLOC,
       ARTICLE, ARTICLE_DESC, SEG, DIV, SUB_DIV, MAJ_CAT, MC_DESC, GEN_ART, COLOR, SIZE,
       iff(EVENT = 'HU DELETED', HU, null) as DELETED_HU, nvl(DELETED_QTY, 0) as DELETED_QTY,
       nvl(TR_MATCHED_QTY, 0) as TR_MATCHED_QTY, nvl(TR_QTY, 0) as TR_QTY,
       to_varchar(REFRESHED_AT, 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED
  from V2RETAIL.GOLD.STORE_HU_DELETED_DETAIL;;
grant select on view V2RETAIL.PULSE.V_WM_STORE_HU_DELETED to role PULSE_SVC_ROLE;;
create or replace view V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI copy grants comment = 'STORE PRD-0005 dashboard dataset: ROW_TYPE CLOSING (V_WM_STORE_PRD_0005_HU_ART) + ROW_TYPE TD HU (V_WM_STORE_HU_TD) + ROW_TYPE HU DELETED (V_WM_STORE_HU_DELETED)' as
select 'CLOSING' as ROW_TYPE, c.*,
       null::varchar as EVENT, null::date as EVENT_DATE, null::varchar as EVENT_DATE_TXT, null::varchar as EVENT_TIME,
       null::varchar as DAY_FLAG, null::varchar as HU_CREATED_TIME, null::varchar as CREATED_BY, null::varchar as DISPATCH_STAGE,
       null::varchar as DELIVERY, null::varchar as DLV_TYPE, null::varchar as TO_PLANT, null::varchar as TO_PLANT_NAME,
       null::varchar as PGI_DATE, null::varchar as INVOICE, null::varchar as GATE_PASS, null::varchar as GATE_EXIT_NO,
       null::varchar as EXIT_DATE, null::varchar as EXIT_TIME, null::varchar as VEHICLE, null::varchar as SLOC,
       null::varchar as CREATED_HU, null::float as CREATED_QTY, null::varchar as DISPATCHED_HU, null::float as DISPATCHED_QTY,
       null::varchar as IN_PROCESS_HU, null::float as IN_PROCESS_QTY,
       null::varchar as DELETED_HU, null::float as DELETED_QTY, null::float as TR_MATCHED_QTY, null::float as TR_QTY
  from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART c
union all
select 'TD HU', null::date as CLOSING_DATE, null::varchar as CLOSING_DATE_TXT, t.STORE_CODE as STORE_CODE, t.STORE_NAME as STORE_NAME, t.STORE as STORE, t.ZONE as ZONE, t.REGION as REGION, t.STATE as STATE, t.STORE_STATUS as STORE_STATUS, null::varchar as STOCK_TYPE, t.HU as HU, null::date as HU_DATE, t.HU_CREATED_DATE as HU_DATE_TXT, null::varchar as PACK_OBJECT, null::varchar as PACK_MAT, null::number(38,3) as AGING_DAYS, null::varchar as AGING_BUCKET, t.SEG as SEG, t.DIV as DIV, t.SUB_DIV as SUB_DIV, t.MAJ_CAT as MAJ_CAT, null::varchar as MC_CODE, t.MC_DESC as MC_DESC, null::varchar as SSN, t.GEN_ART as GEN_ART, t.ARTICLE as ARTICLE, t.ARTICLE_DESC as ARTICLE_DESC, t.COLOR as COLOR, t.SIZE as SIZE, null::number(38,3) as MRP, null::number(38,3) as HU_PACKED_QTY, null::number(38,3) as QTY, null::number(38,3) as RATE, null::number(38,3) as VALUE, null::timestamp_ntz as REFRESHED_AT, t.LAST_REFRESHED as LAST_REFRESHED,
       t.EVENT, t.EVENT_DATE, t.EVENT_DATE_TXT, t.EVENT_TIME, t.DAY_FLAG, t.HU_CREATED_TIME, t.CREATED_BY, t.DISPATCH_STAGE,
       t.DELIVERY, t.DLV_TYPE, t.TO_PLANT, t.TO_PLANT_NAME, t.PGI_DATE, t.INVOICE, t.GATE_PASS, t.GATE_EXIT_NO, t.EXIT_DATE,
       t.EXIT_TIME, t.VEHICLE, t.SLOC, t.CREATED_HU, t.CREATED_QTY, t.DISPATCHED_HU, t.DISPATCHED_QTY, t.IN_PROCESS_HU,
       t.IN_PROCESS_QTY,
       null::varchar as DELETED_HU, null::float as DELETED_QTY, null::float as TR_MATCHED_QTY, null::float as TR_QTY
  from V2RETAIL.PULSE.V_WM_STORE_HU_TD t
union all
select 'HU DELETED', null::date, null::varchar, x.STORE_CODE, x.STORE_NAME, x.STORE, x.ZONE, x.REGION, x.STATE, x.STORE_STATUS,
       null::varchar, x.HU, x.HU_CREATED_DATE, x.HU_CREATED_DATE_TXT, null::varchar, null::varchar, x.DAYS_IN_PRD::number(38,3),
       null::varchar, x.SEG, x.DIV, x.SUB_DIV, x.MAJ_CAT, null::varchar, x.MC_DESC, null::varchar, x.GEN_ART, x.ARTICLE,
       x.ARTICLE_DESC, x.COLOR, x.SIZE, null::number(38,3), null::number(38,3), null::number(38,3), null::number(38,3),
       null::number(38,3), null::timestamp_ntz, x.LAST_REFRESHED,
       x.EVENT, x.EVENT_DATE, x.EVENT_DATE_TXT, null, x.DAY_FLAG, null, null, null, null, null, null, null, null, null, null,
       null, null, null, null, x.SLOC, null, null::float, null, null::float, null, null::float,
       x.DELETED_HU, x.DELETED_QTY, x.TR_MATCHED_QTY, x.TR_QTY
  from V2RETAIL.PULSE.V_WM_STORE_HU_DELETED x;;
grant select on view V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI to role PULSE_SVC_ROLE