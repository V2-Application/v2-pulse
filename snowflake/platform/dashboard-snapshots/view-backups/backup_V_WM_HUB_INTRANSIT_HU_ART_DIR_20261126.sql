create or replace view V_WM_HUB_INTRANSIT_HU_ART_DIR(
	HUB_CODE,
	HUB_NAME,
	HUB,
	G_FATHER,
	FATHER_INT,
	CHILD_INT,
	CHILD_IN_MASTER,
	HIER_SEQ,
	SENDING_PLANT,
	SENDING_PLANT_NAME,
	SENDING_ROLE,
	FINAL_DEST,
	FINAL_DEST_NAME,
	FINAL_DEST_TYPE,
	HU,
	HU_STAGE,
	DELIVERY,
	DLV_TYPE,
	STO,
	HU_DATE,
	PGI_DATE,
	INV_NO,
	INV_DATE,
	VEHICLE_NO,
	LR_NO,
	TRANSPORTER,
	DRIVER,
	GATE_EXIT_DATE,
	INVOICE,
	PGI_DATE_TXT,
	INV_DATE_TXT,
	GATE_EXIT_TXT,
	HU_DATE_TXT,
	AGING_DAYS,
	AGING_BUCKET,
	SEG,
	DIV,
	SUB_DIV,
	MAJ_CAT,
	MC_CODE,
	MC_DESC,
	GEN_ART,
	ARTICLE,
	ARTICLE_DESC,
	COLOR,
	SIZE,
	MRP,
	QTY,
	MAP,
	VALUE,
	REFRESHED_AT,
	LAST_REFRESHED,
	DIRECTION,
	RECEIVING_PLANT,
	ROW_SOURCE,
	DLV_QTY_SENT,
	DLV_QTY_RECEIVED_BY_STORE,
	DLV_QTY_IN_TRANSIT,
	DLV_QTY_SHORT_NOT_ACCOUNTED,
	DLV_LAST_STORE_GR_DATE,
	DLV_FIRST_ROW,
	SENT_QTY_ONCE,
	RECD_QTY_ONCE,
	SHORT_QTY_ONCE,
	FROM_PLANT,
	FROM_TYPE,
	TO_PLANT,
	TO_TYPE,
	FROM_TO,
	RECEIVING_PLANT_NAME,
	FINAL_DEST_FULL,
	GATE_ENTRY_NO,
	GATE_ENTRY_DATE,
	DLV_GRC_NO,
	DLV_GRC_DATE,
	GRC_STATUS,
	TAT_DAYS,
	TAT_BASIS,
	OVER_AGEING_DAYS,
	OVER_AGEING,
	OVER_AGED_HU,
	GE_DONE_GRC_PEND_HU
) COMMENT='HUB IN-TRANSIT HU x article (master wm-hub-intransit-hu-art, dataset wm_hub_intransit). ROW_SOURCE HUB RECEIVING = GOLD.HUB_INTRANSIT_HU_ART (same rows/columns as PULSE.V_WM_HUB_INTRANSIT_HU_ART: in-transit HUs by receiving hub); DLV_QTY_* (HUB TO STORE only, per delivery, repeated on each row; DLV_FIRST_ROW = 1 on one row per delivery for totals): sent = LIPS, received by store = EKBE goods receipts on the delivery, in transit, short / not accounted = sent - received - in transit. ROW_SOURCE OTHER LANES = GOLD.CO_INTRANSIT_HU_ART lanes HUB > STORE, HUB > RDC, HUB > HUB, STORE > STORE (HUB_CODE = sending hub, or receiving plant for STORE > STORE). DIRECTION = RDC TO HUB / HUB TO STORE / STORE TO HUB / HUB TO RDC / HUB TO HUB / STORE TO STORE (other combinations named the same way). RECEIVING_PLANT added. 05-Nov-2026 user request.'
 as
with dv as (
  select distinct ltrim(DELIVERY, '0') as D from V2RETAIL.GOLD.CO_INTRANSIT_HU_ART where SENDING_ROLE = 'HUB' and RECEIVING_ROLE = 'STORE'
), dl as (
  select ltrim(VBELN, '0') as D, sum(try_to_number(LFIMG::varchar, 18, 3)) as DLV_QTY from V2RETAIL.BRONZE.LIPS
  where ltrim(VBELN, '0') in (select D from dv) group by 1
), gr as (
  select ltrim(VBELN_ST, '0') as D, sum(iff(SHKZG = 'H', -1, 1) * try_to_number(MENGE::varchar, 18, 3)) as GR_QTY, max(try_to_date(BUDAT::varchar, 'YYYYMMDD')) as LAST_GR
  from V2RETAIL.BRONZE.EKBE where BEWTP = 'E' and ltrim(VBELN_ST, '0') in (select D from dv) group by 1
), itq as (
  select ltrim(DELIVERY, '0') as D, sum(QTY) as IT_QTY from V2RETAIL.GOLD.CO_INTRANSIT_HU_ART where SENDING_ROLE = 'HUB' and RECEIVING_ROLE = 'STORE' group by 1
), ge as (   -- gate entry at the receiving plant (live in-transit data)
  select ltrim(HU, '0') as GE_HU, max(nullif(GATE_ENTRY_NO, '')) as GATE_ENTRY_NO, max(GATE_ENTRY_DATE) as GATE_ENTRY_DATE
  from V2RETAIL.GOLD.CO_INTRANSIT_HU_ART group by 1
), dgrc as (  -- latest GRC (goods receipt) already posted on the delivery
  select ltrim(VBELN_ST, '0') as GD, max_by(BELNR, BUDAT) as GRC_NO, max(try_to_date(BUDAT::varchar, 'YYYYMMDD')) as GRC_DATE
  from V2RETAIL.BRONZE.EKBE where BEWTP = 'E' and SHKZG = 'S'
    and ltrim(VBELN_ST, '0') in (select distinct ltrim(DELIVERY, '0') from V2RETAIL.GOLD.CO_INTRANSIT_HU_ART)
  group by 1
), tat as (   -- SCM journey master TAT, RDC <-> hub (same TAT both ways)
  select RDC_CD as T_RDC, HUB_CODE as T_HUB, max(try_to_number(TAT_DAYS::varchar)) as T_DAYS from V2RETAIL.BRONZE.SCM_VEHICLE_JOURNEY_MASTER group by 1, 2
), base as (
  select g.HUB_CODE, g.HUB_NAME, g.G_FATHER, g.FATHER_INT, g.CHILD_INT, g.CHILD_IN_MASTER, g.HIER_SEQ, g.SENDING_PLANT, g.SENDING_PLANT_NAME,
         g.SENDING_ROLE, g.FINAL_DEST, g.FINAL_DEST_NAME, g.FINAL_DEST_TYPE, g.HU, g.HU_STAGE, g.DELIVERY, g.DLV_TYPE, g.STO, g.HU_DATE, g.PGI_DATE,
         g.INV_NO, g.INV_DATE, g.VEHICLE_NO, g.LR_NO, g.TRANSPORTER, g.DRIVER, g.GATE_EXIT_DATE, g.AGING_DAYS, g.SEG, g.DIV, g.SUB_DIV, g.MAJ_CAT,
         g.MC_CODE, g.MC_DESC, g.GEN_ART, g.ARTICLE, g.ARTICLE_DESC, g.COLOR, g.SIZE, g.MRP, g.QTY, g.MAP, g.VALUE, g.REFRESHED_AT,
         'HUB RECEIVING' as ROW_SOURCE, g.HUB_CODE as RECEIVING_PLANT, 'HUB' as RECEIVING_ROLE, g.HUB_NAME as RECEIVING_PLANT_NAME
  from V2RETAIL.GOLD.HUB_INTRANSIT_HU_ART g
  union all
  select iff(c.SENDING_ROLE = 'HUB', c.SENDING_PLANT, c.RECEIVING_PLANT), iff(c.SENDING_ROLE = 'HUB', c.SENDING_PLANT_NAME, c.RECEIVING_PLANT_NAME),
         c.G_FATHER, c.FATHER_INT, c.CHILD_INT, c.CHILD_IN_MASTER, c.HIER_SEQ, c.SENDING_PLANT, c.SENDING_PLANT_NAME,
         c.SENDING_ROLE, c.FINAL_DEST, c.FINAL_DEST_NAME, c.FINAL_DEST_TYPE, c.HU, c.HU_STAGE, c.DELIVERY, c.DLV_TYPE, c.STO, c.HU_DATE, c.PGI_DATE,
         c.INV_NO, c.INV_DATE, c.VEHICLE_NO, c.LR_NO, c.TRANSPORTER, c.DRIVER, c.GATE_EXIT_DATE, c.AGING_DAYS, c.SEG, c.DIV, c.SUB_DIV, c.MAJ_CAT,
         c.MC_CODE, c.MC_DESC, c.GEN_ART, c.ARTICLE, c.ARTICLE_DESC, c.COLOR, c.SIZE, c.MRP, c.QTY, c.MAP, c.VALUE, c.REFRESHED_AT,
         'OTHER LANES', c.RECEIVING_PLANT, c.RECEIVING_ROLE, c.RECEIVING_PLANT_NAME
  from V2RETAIL.GOLD.CO_INTRANSIT_HU_ART c
  where (c.SENDING_ROLE = 'HUB' and c.RECEIVING_ROLE in ('STORE', 'RDC', 'HUB')) or (c.SENDING_ROLE = 'STORE' and c.RECEIVING_ROLE = 'STORE')
)
select HUB_CODE, HUB_NAME, HUB_CODE || ' - ' || HUB_NAME as HUB, G_FATHER, FATHER_INT, CHILD_INT, CHILD_IN_MASTER, HIER_SEQ,
       SENDING_PLANT, SENDING_PLANT_NAME, SENDING_ROLE, FINAL_DEST, FINAL_DEST_NAME, FINAL_DEST_TYPE, HU, HU_STAGE, DELIVERY, DLV_TYPE, STO,
       HU_DATE, PGI_DATE, INV_NO, INV_DATE, coalesce(nullif(VEHICLE_NO, ''), 'NO GATE EXIT') as VEHICLE_NO, LR_NO, TRANSPORTER, DRIVER, GATE_EXIT_DATE, coalesce(nullif(INV_NO, ''), 'NOT INVOICED') as INVOICE,
       to_char(PGI_DATE, 'DD-MM-YYYY') as PGI_DATE_TXT, to_char(INV_DATE, 'DD-MM-YYYY') as INV_DATE_TXT,
       to_char(GATE_EXIT_DATE, 'DD-MM-YYYY') as GATE_EXIT_TXT, to_char(HU_DATE, 'DD-MM-YYYY') as HU_DATE_TXT, AGING_DAYS,
       case when AGING_DAYS <= 2 then '0-2 DAYS' when AGING_DAYS <= 5 then '3-5 DAYS' when AGING_DAYS <= 10 then '6-10 DAYS' else '10+ DAYS' end as AGING_BUCKET,
       SEG, DIV, SUB_DIV, MAJ_CAT, MC_CODE, MC_DESC, GEN_ART, ARTICLE, ARTICLE_DESC, COLOR, SIZE, MRP, QTY, MAP, VALUE, REFRESHED_AT,
       to_char(REFRESHED_AT, 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED,
       iff(SENDING_ROLE = 'DC', 'RDC', SENDING_ROLE) || ' TO ' || RECEIVING_ROLE as DIRECTION, RECEIVING_PLANT, ROW_SOURCE,
       iff(DIRECTION = 'HUB TO STORE', dl.DLV_QTY, null) as DLV_QTY_SENT,
       iff(DIRECTION = 'HUB TO STORE', coalesce(gr.GR_QTY, 0), null) as DLV_QTY_RECEIVED_BY_STORE,
       iff(DIRECTION = 'HUB TO STORE', itq.IT_QTY, null) as DLV_QTY_IN_TRANSIT,
       iff(DIRECTION = 'HUB TO STORE', dl.DLV_QTY - coalesce(gr.GR_QTY, 0) - itq.IT_QTY, null) as DLV_QTY_SHORT_NOT_ACCOUNTED,
       iff(DIRECTION = 'HUB TO STORE', gr.LAST_GR, null) as DLV_LAST_STORE_GR_DATE,
       iff(DIRECTION = 'HUB TO STORE' and row_number() over (partition by base.DELIVERY order by base.HU, base.ARTICLE) = 1, 1, 0) as DLV_FIRST_ROW,
       iff(DLV_FIRST_ROW = 1, DLV_QTY_SENT, 0) as SENT_QTY_ONCE, iff(DLV_FIRST_ROW = 1, DLV_QTY_RECEIVED_BY_STORE, 0) as RECD_QTY_ONCE,
       iff(DLV_FIRST_ROW = 1, DLV_QTY_SHORT_NOT_ACCOUNTED, 0) as SHORT_QTY_ONCE,
       base.SENDING_PLANT || ' - ' || coalesce(base.SENDING_PLANT_NAME, '') as FROM_PLANT, iff(base.SENDING_ROLE = 'DC', 'RDC', base.SENDING_ROLE) as FROM_TYPE,
       base.RECEIVING_PLANT || ' - ' || coalesce(base.RECEIVING_PLANT_NAME, '') as TO_PLANT, base.RECEIVING_ROLE as TO_TYPE,
       FROM_PLANT || '  >  ' || TO_PLANT as FROM_TO, base.RECEIVING_PLANT_NAME,
       base.FINAL_DEST || ' - ' || coalesce(base.FINAL_DEST_NAME, '') as FINAL_DEST_FULL,
       ge.GATE_ENTRY_NO, ge.GATE_ENTRY_DATE, dgrc.GRC_NO as DLV_GRC_NO, dgrc.GRC_DATE as DLV_GRC_DATE,
       case when ge.GATE_ENTRY_NO is not null then 'GATE ENTRY DONE - GRC PENDING'
            when dgrc.GRC_NO is not null then 'PART OF DELIVERY GRC DONE - HU IN TRANSIT'
            else 'IN TRANSIT - GATE ENTRY PENDING' end as GRC_STATUS,
       coalesce(t1.T_DAYS, t2.T_DAYS, 3) as TAT_DAYS,
       iff(coalesce(t1.T_DAYS, t2.T_DAYS) is null, 'DEFAULT 3 DAYS', 'SCM JOURNEY MASTER') as TAT_BASIS,
       greatest(base.AGING_DAYS - coalesce(t1.T_DAYS, t2.T_DAYS, 3), 0) as OVER_AGEING_DAYS,
       iff(base.AGING_DAYS > coalesce(t1.T_DAYS, t2.T_DAYS, 3), 'OVER-AGED', 'WITHIN TAT') as OVER_AGEING,
       iff(base.AGING_DAYS > coalesce(t1.T_DAYS, t2.T_DAYS, 3), base.HU, null) as OVER_AGED_HU,
       iff(ge.GATE_ENTRY_NO is not null, base.HU, null) as GE_DONE_GRC_PEND_HU
from base
left join ge on ge.GE_HU = ltrim(base.HU, '0')
left join dgrc on dgrc.GD = ltrim(base.DELIVERY, '0')
left join tat t1 on t1.T_RDC = base.SENDING_PLANT and t1.T_HUB = base.RECEIVING_PLANT
left join tat t2 on t2.T_RDC = base.RECEIVING_PLANT and t2.T_HUB = base.SENDING_PLANT
left join dl on dl.D = ltrim(base.DELIVERY, '0')
left join gr on gr.D = ltrim(base.DELIVERY, '0')
left join itq on itq.D = ltrim(base.DELIVERY, '0');