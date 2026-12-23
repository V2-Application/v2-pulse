CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI COPY GRANTS
COMMENT='STORE PRD-0005 dashboard dataset: ROW_TYPE CLOSING (V_WM_STORE_PRD_0005_HU_ART) + ROW_TYPE TD HU (V_WM_STORE_HU_TD) + ROW_TYPE HU DELETED (V_WM_STORE_HU_DELETED); REV_CORR_* = reversed 0005->0001 corrections (GOLD.STORE_0005_REV_CORR, 19-11-2026); MOVED_IN_* = last date stock entered 0005, loose rows only (GOLD.STORE_0005_LAST_IN)'
AS
SELECT b.*,
       CASE WHEN b.ROW_TYPE <> 'CLOSING' THEN NULL WHEN r.STORE IS NULL THEN 'NO' ELSE 'YES - CORRECTION REVERSED' END AS REV_CORR_FLAG,
       IFF(b.ROW_TYPE = 'CLOSING', r.CORR_QTY, NULL) AS REV_CORR_POSTED_QTY,
       IFF(b.ROW_TYPE = 'CLOSING', r.REV_QTY, NULL) AS REV_CORR_REVERSED_QTY,
       IFF(b.ROW_TYPE = 'CLOSING', TO_VARCHAR(r.LAST_CORR_DATE, 'DD-MM-YYYY'), NULL) AS REV_CORR_LAST_POSTED,
       IFF(b.ROW_TYPE = 'CLOSING', TO_VARCHAR(r.LAST_REV_DATE, 'DD-MM-YYYY'), NULL) AS REV_CORR_REVERSED_ON,
       IFF(b.ROW_TYPE = 'CLOSING', r.LAST_REV_DOC, NULL) AS REV_CORR_REV_DOC,
       IFF(b.ROW_TYPE = 'CLOSING', r.REV_BY, NULL) AS REV_CORR_REV_BY,
       li.LAST_IN_DATE AS MOVED_IN_DATE,                                          -- 19-11-2026: date / month filter
       TO_VARCHAR(li.LAST_IN_DATE, 'YYYY-MM-DD') AS MOVED_IN_DATE_TXT,
       TO_VARCHAR(li.LAST_IN_DATE, 'YYYY-MM (MON)') AS MOVED_IN_MONTH,
       li.LAST_IN_FROM AS MOVED_IN_FROM_SLOC
FROM (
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
  from V2RETAIL.PULSE.V_WM_STORE_HU_DELETED x
) b
LEFT JOIN V2RETAIL.GOLD.STORE_0005_REV_CORR r
  ON b.ROW_TYPE = 'CLOSING' AND r.STORE = b.STORE_CODE AND r.ART = LTRIM(b.ARTICLE, '0')
LEFT JOIN V2RETAIL.GOLD.STORE_0005_LAST_IN li
  ON b.ROW_TYPE = 'CLOSING' AND b.STOCK_TYPE LIKE 'LOOSE%' AND li.STORE = b.STORE_CODE AND li.ART = LTRIM(b.ARTICLE, '0')