-- V2Pulse: dataset views behind the B&M report dashboards. Generated from pulse/modules/bm_dashboards.py.
use role ACCOUNTADMIN;
use warehouse COMPUTE_WH;

create or replace view V2RETAIL.PULSE.V_BI_BM_DISPLAY_GAP
  comment = 'V2Pulse dataset: Display GAP'
as select to_date(r.REPORT_MONTH || '-01') AS_OF, r.REPORT_MONTH, r.PLAN_MONTH, r.STORE_CODE, r.STORE_NAME, r.STATE,
       r.ZONE_CODE, coalesce(h.REGION_CODE, 'Unmapped') REGION_CODE, coalesce(h.CLUSTER_CODE, 'Unmapped') CLUSTER_CODE, r.RDC, r.STORE_STATUS ST_STATUS, r.SEGMENT SEG, r.DIVISION, r.SUB_DIVISION SUB_DIV,
       r.MAJOR_CATEGORY, r.SEASON SSN, r.FIX_LAST_SEPT FIX_PRIOR, r.FIX_CURRENT_OCT FIX_PLAN, r.FIX_LYSP, r.FIX_LYSP_AUTO FIX_AUTO,
       r.GAP_FIX_VS_SEPT GAP_FIX_PRIOR, r.GAP_FIX_VS_LYSP GAP_FIX_LYSP, r.GAP_FIX_VS_AUTO GAP_FIX_AUTO, r.MBQ_LAST_SEPT MBQ_PRIOR,
       r.MBQ_CURRENT_OCT MBQ_PLAN, r.MBQ_LYSP, r.GAP_QTY_VS_LYSP GAP_QTY_LYSP,
       iff(r.FLAG_FIX_VS_SEPT = 'GAP', 1, 0) GAP_PRIOR_F, iff(r.FLAG_FIX_VS_LYSP = 'GAP', 1, 0) GAP_LYSP_F,
       iff(r.FLAG_FIX_VS_AUTO = 'GAP', 1, 0) GAP_AUTO_F, iff(r.FLAG_QTY_VS_LYSP = 'GAP', 1, 0) GAP_QTY_F,
       iff(r.ANY_GAP, 1, 0) ANY_GAP_F, iff(r.ANY_GAP, 'Gap', 'No gap') GAP_STATUS,
       iff(r.FLAG_FIX_VS_SEPT = 'GAP', 'Gap', 'OK') FLAG_PRIOR, iff(r.FLAG_FIX_VS_LYSP = 'GAP', 'Gap', 'OK') FLAG_LYSP,
       iff(r.FLAG_FIX_VS_AUTO = 'GAP', 'Gap', 'OK') FLAG_AUTO, iff(r.FLAG_QTY_VS_LYSP = 'GAP', 'Gap', 'OK') FLAG_QTY, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_BM_DISPLAY_GAP r left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = r.STORE_CODE
where r.REPORT_MONTH = (select max(REPORT_MONTH) from V2RETAIL.PULSE.V_RPT_BM_DISPLAY_GAP);
grant select on view V2RETAIL.PULSE.V_BI_BM_DISPLAY_GAP to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_BM_SALE_GAP
  comment = 'V2Pulse dataset: Sale Gap'
as select r.ANCHOR_DT AS_OF, r.STORE_CODE, r.STORE_NAME, r.ZONE_CODE, coalesce(h.REGION_CODE, 'Unmapped') REGION_CODE, coalesce(h.CLUSTER_CODE, 'Unmapped') CLUSTER_CODE, r.ST_STATUS, r.SEG, r.DIVISION, r.SUB_DIV,
       r.MAJOR_CATEGORY, r.SSN, r.SALE_L7D, r.BGT_AVG_L7D BGT_L7D, r.SALE_L4WK, r.BGT_AVG_L4WK BGT_L4WK,
       iff(r.AVG_SALE_L7D_LYSP is not null, r.AVG_SALE_L7D, null) AVG_L7D_M, r.AVG_SALE_L7D_LYSP AVG_L7D_LY,
       iff(r.AVG_SALE_L4WK_LYSP is not null, r.AVG_SALE_L4WK, null) AVG_L4W_M, r.AVG_SALE_L4WK_LYSP AVG_L4W_LY,
       iff(r.AVG_SALE_LYSP_SSN is not null, r.AVG_SALE_SSN, null) AVG_SSN_M, r.AVG_SALE_LYSP_SSN AVG_SSN_LY,
       iff(r.FLAG_L7D_ACH = 'GAP', 1, 0) GAP_L7D_F, iff(r.FLAG_L4WK_ACH = 'GAP', 1, 0) GAP_L4W_F,
       iff(r.FLAG_L7D_VS_LYSP = 'GAP', 1, 0) GAP_L7D_LY_F, iff(r.FLAG_L4WK_VS_LYSP = 'GAP', 1, 0) GAP_L4W_LY_F,
       iff(r.FLAG_SSN_VS_LYSP_SSN = 'GAP', 1, 0) GAP_SSN_F,
       iff(r.FLAG_L7D_ACH = 'GAP', 'Gap', 'OK') FLAG_L7D, iff(r.FLAG_L4WK_ACH = 'GAP', 'Gap', 'OK') FLAG_L4W,
       case when r.BGT_AVG_L7D is null or r.BGT_AVG_L7D <= 0 then '9 · No budget'
            when r.SALE_L7D / r.BGT_AVG_L7D < 0.5 then '1 · Under 50%' when r.SALE_L7D / r.BGT_AVG_L7D < 0.8 then '2 · 50-80%'
            when r.SALE_L7D / r.BGT_AVG_L7D < 1 then '3 · 80-100%' else '4 · 100% and more' end ACH_BAND, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_BM_SALE_GAP r left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = r.STORE_CODE;
grant select on view V2RETAIL.PULSE.V_BI_BM_SALE_GAP to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_BM_ARS_GAP
  comment = 'V2Pulse dataset: ARS gap'
as select r.APPROVED_AT::date AS_OF, r.SESSION_ID, r.STORE_CODE, r.STORE_NAME, r.ZONE_CODE, coalesce(h.REGION_CODE, 'Unmapped') REGION_CODE, coalesce(h.CLUSTER_CODE, 'Unmapped') CLUSTER_CODE, r.RDC, r.ST_STATUS,
       r.SEG, r.DIVISION, r.SUB_DIV, r.MAJOR_CATEGORY, r.SSN, r.MBQ, r.DISP_Q, r.STOCK_BEFORE, r.ALLOCATED, r.STOCK_AFTER,
       r.SHORT_AFTER, r.EXCESS_AFTER, least(r.STOCK_BEFORE, coalesce(r.MBQ, 0)) FILL_BEFORE, least(r.STOCK_AFTER, coalesce(r.MBQ, 0)) FILL_AFTER,
       r.SALE_Q_L7D, r.DC_STOCK_LEFT, r.HOLD_Q, iff(r.SHORT_AFTER > 0, 1, 0) SHORT_F, iff(r.EXCESS_AFTER > 0, 1, 0) EXCESS_F,
       case when coalesce(r.MBQ, 0) <= 0 then '9 · No MBQ' when r.STOCK_AFTER < 0.85 * r.MBQ then '1 · Short (<85%)'
            when r.STOCK_AFTER < r.MBQ then '2 · 85-100%' when r.STOCK_AFTER <= 1.1 * r.MBQ then '3 · In band (100-110%)'
            else '4 · Excess (>110%)' end FILL_BAND, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_BM_ARS_GAP r left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = r.STORE_CODE;
grant select on view V2RETAIL.PULSE.V_BI_BM_ARS_GAP to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_BM_MRST_TTL_SCM
  comment = 'V2Pulse dataset: MR-ST-TTL-SCM'
as select r.ANCHOR_DT AS_OF, r.STORE_CODE, r.STORE_NAME, r.ZONE_CODE, coalesce(h.REGION_CODE, 'Unmapped') REGION_CODE,
       coalesce(r.CLUSTER, h.CLUSTER_CODE, 'Unmapped') CLUSTER_CODE, r.STATE, r.RDC_NM, coalesce(r.ST_STATUS, 'Blank') ST_STATUS,
       r.SEG, r.DIVISION, r.SUB_DIV, r.MAJOR_CATEGORY, r.SSN, r.PLAN_STATUS, r.FINAL_ST_MODEL_FIX, r.PLAN_GND, r.PRV_FIX, r.LY_FIX,
       r.DISPLAY_STK, r.BGT_SALE_V, r.PLAN_BGT_SALE_V, r.BGT_DISP_Q, r.TD_SALE_V, r.MTD_SALE_V, r.MTD_GM_V, r.L7D_SALE_V,
       r.L4WK_SALE_V, r.LYMTH_SALE_V, r.K0001_Q, r.HUBPRD_Q, r.DCPRD_Q, r.PTL_Q, r.TTL_STK_Q, r.TTL_STK_V, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_BM_MRST_TTL_SCM r left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = r.STORE_CODE;
grant select on view V2RETAIL.PULSE.V_BI_BM_MRST_TTL_SCM to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_BM_MRDC_MJ
  comment = 'V2Pulse dataset: MRDC MJ daily'
as select r.REPORT_DATE AS_OF, r.STORE_CODE, r.STORE_NAME, r.ZONE_CODE, coalesce(h.REGION_CODE, 'Unmapped') REGION_CODE, coalesce(h.CLUSTER_CODE, 'Unmapped') CLUSTER_CODE, r.STATE, r.RDC,
       r.SEGMENT SEG, r.DIVISION, r.SUB_DIVISION SUB_DIV, r.MAJOR_CATEGORY,
       r.SEASON_NAME SSN, r.TD_SALE_VAL, r.MTD_SALE_VAL, r.L7D_SALE_VAL, r.L30D_SALE_VAL, r.YTD_SALE_VAL, r.LYSM_SALE_VAL,
       r.MTD_GM_VAL, r.STK_QTY, r.STK_VAL, r.PROJ_FULL_MONTH_V, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_BM_MRDC_MJ r left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = r.STORE_CODE;
grant select on view V2RETAIL.PULSE.V_BI_BM_MRDC_MJ to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_BM_AUTO_SALE
  comment = 'V2Pulse dataset: Auto Sale'
as select r.MONTH_DATE AS_OF, r.MONTH_YEAR, r.STORE_CODE, r.STORE_NAME, r.ZONE_CODE, coalesce(h.REGION_CODE, 'Unmapped') REGION_CODE, coalesce(h.CLUSTER_CODE, 'Unmapped') CLUSTER_CODE, coalesce(r.STAT, 'Blank') ST_STATUS,
       r.SEG, r.DIVISION, r.SUB_DIV, r.MAJOR_CATEGORY, r.SSN, r.BGT_V, r.BGT_Q, r.MTD_V, r.MTD_Q, r.AUTO_V, r.AUTO_Q, r.FINAL_V,
       r.FINAL_Q, r.DISP_QTY, r.STK_0001_Q, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_BM_AUTO_SALE r left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = r.STORE_CODE;
grant select on view V2RETAIL.PULSE.V_BI_BM_AUTO_SALE to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_BM_ART_COLOUR_STOCK
  comment = 'V2Pulse dataset: Article-colour stock'
as select r.STOCK_DATE AS_OF, r.GEN_ART, coalesce(r.GEN_ART_DESC, r.GEN_ART) GEN_ART_DESC, r.COLOR_NAME,
       coalesce(r.SEG, 'Unmapped') SEG, coalesce(r.DIVISION, 'Unmapped') DIVISION, coalesce(r.SUB_DIV, 'Unmapped') SUB_DIV,
       coalesce(r.MAJOR_CATEGORY, 'Unmapped') MAJOR_CATEGORY, r.MRP,
       case when r.MRP is null then '9 · Unknown' when r.MRP < 300 then '1 · Under 300' when r.MRP < 600 then '2 · 300-599'
            when r.MRP < 1000 then '3 · 600-999' when r.MRP < 2000 then '4 · 1000-1999' else '5 · 2000 and more' end MRP_BAND,
       case when coalesce(r.STORE_STK_Q, 0) > 0 and coalesce(r.MSA_STK_Q, 0) > 0 then '1 · Stores and DC'
            when coalesce(r.STORE_STK_Q, 0) > 0 then '2 · Stores only' when coalesce(r.MSA_STK_Q, 0) > 0 then '3 · DC only'
            else '4 · No stock' end STOCK_WHERE,
       r.STK_0001_Q, r.STK_0002_Q, r.STK_0006_Q, r.STORE_STK_Q, r.STORE_STK_V, r.MSA_STK_Q, r.MSA_STK_V, r.CO_STK_QTY, r.CO_STK_VAL, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_BM_ART_COLOUR_STOCK r;
grant select on view V2RETAIL.PULSE.V_BI_BM_ART_COLOUR_STOCK to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_SRM_PPT_PENDING
  comment = 'V2Pulse dataset: PPT PO Routing Pending'
as select r.SNAPSHOT_DATE AS_OF, r.PPT_NUMBER, r.PPT_TYPE, r.VENDOR_CODE, r.VENDOR_NAME, r.SEGMENT SEG, r.DIVISION,
       r.SUB_DIVISION SUB_DIV, r.MAJOR_CATEGORY, lpad(r.CURRENT_PENDING_STEP_NO::string, 2, '0') || ' · ' || r.CURRENT_STATUS STEP,
       coalesce(r.SRM_STATUS, 'Blank') SRM_STATUS, r.LOT_AGEING, r.PROCESS_AGEING, r.STEPS_DONE,
       case when r.LOT_AGEING is null then '9 · Unknown' when r.LOT_AGEING <= 7 then '1 · 0-7 days' when r.LOT_AGEING <= 15 then '2 · 8-15 days' when r.LOT_AGEING <= 30 then '3 · 16-30 days' when r.LOT_AGEING <= 60 then '4 · 31-60 days' else '5 · Over 60 days' end AGE_BAND, iff(r.LOT_AGEING > 30, 1, 0) OVER30_F,
       iff(coalesce(r.PO_NUMBER::string, '') <> '', 1, 0) PO_F, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_SRM_PPT_PENDING r;
grant select on view V2RETAIL.PULSE.V_BI_SRM_PPT_PENDING to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_SRM_ASN_READY
  comment = 'V2Pulse dataset: Ready for ASN'
as select r.SNAPSHOT_DATE AS_OF, r.PO_NUMBER, r.PO_TYPE, r.VENDOR_CODE, r.VENDOR_NAME, r.VENDOR_CITY, r.DIVISION,
       r.SUB_DIVISION SUB_DIV, r.MAJOR_CATEGORY, r.TOTAL_QTY, r.ARTICLE_COUNT, coalesce(nullif(r.SAP_STATUS, ''), 'Blank') SAP_STATUS,
       coalesce(nullif(r.PACKING_LIST::string, ''), 'Blank') PACKING_LIST, r.DAYS_READY,
       case r.READY_BUCKET when '0-3 days' then '1 · 0-3 days' when '4-7 days' then '2 · 4-7 days' when '8-15 days' then '3 · 8-15 days'
            when '16+ days' then '4 · 16+ days' else coalesce(r.READY_BUCKET, '9 · Unknown') end READY_BUCKET,
       iff(r.DAYS_READY > 15, 1, 0) OVER15_F, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_SRM_ASN_READY r;
grant select on view V2RETAIL.PULSE.V_BI_SRM_ASN_READY to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_SRM_FABRIC_ROUTING
  comment = 'V2Pulse dataset: Fabric Routing Pending'
as select r.SNAPSHOT_DATE AS_OF, r.PPT_NO, r.PPT_TYPE, r.VENDOR_CODE, r.VENDOR_NAME, r.CITY, r.DIVISION, r.SUB_DIVISION SUB_DIV,
       r.MAJOR_CATEGORY, r.SSN, r.DESIGN_NO, r.FABRIC, r.PRICE, coalesce(r.ROUTING_STATUS, 'Blank') ROUTING_STATUS,
       coalesce(r.CURRENT_STEP, 'Blank') CURRENT_STEP, coalesce(r.PENDING_WITH, 'Blank') PENDING_WITH,
       coalesce(r.PENDING_PORTAL, 'Blank') PENDING_PORTAL, r.STEPS_DONE, r.TOTAL_STEPS, r.PCT_COMPLETE, r.AGEING_DAYS,
       case when r.AGEING_DAYS is null then '9 · Unknown' when r.AGEING_DAYS <= 7 then '1 · 0-7 days' when r.AGEING_DAYS <= 15 then '2 · 8-15 days' when r.AGEING_DAYS <= 30 then '3 · 16-30 days' when r.AGEING_DAYS <= 60 then '4 · 31-60 days' else '5 · Over 60 days' end AGE_BAND, iff(r.AGEING_DAYS > 15, 1, 0) OVER15_F, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_SRM_FABRIC_ROUTING r;
grant select on view V2RETAIL.PULSE.V_BI_SRM_FABRIC_ROUTING to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_SRM_ROUTING_SUMMARY
  comment = 'V2Pulse dataset: Routing Summary'
as select r.SNAPSHOT_DATE AS_OF, r.MACRO_SEQ || ' · ' || r.MACRO_ROUTING MACRO, upper(r.MICRO_ROUTING) MICRO,
       coalesce(nullif(r.MTH_KEY, 'N/A'), 'No date') DELIVERY_MONTH, r.NO_OF_PO, r.PO_QTY, r.OVERAGEING_NO_OF_PO, r.OVERAGEING_PO_QTY,
       r.AVG_OVERAGEING_DAYS * r.OVERAGEING_NO_OF_PO OVER_DAYS
from V2RETAIL.PULSE.V_RPT_SRM_ROUTING_SUMMARY r;
grant select on view V2RETAIL.PULSE.V_BI_SRM_ROUTING_SUMMARY to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_BI_SRM_GRC_PEND
  comment = 'V2Pulse dataset: GRC-PEND PO-wise (T&A)'
as select r.SNAPSHOT_DATE AS_OF, r.PO_NUMBER, r.SITE_CD, r.VENDOR_CODE, r.VENDOR_NAME, r.VND_CITY, coalesce(r.ZONE_HEAD, 'Blank') ZONE_HEAD,
       coalesce(r.TA_NAME, 'Blank') TA_NAME, r.SSN, r.SEG, r.DIVISION, r.SUB_DIV, r.MAJOR_CATEGORY, r.PO_TYPE,
       coalesce(r.CRNT_STAT, 'Blank') STATUS, coalesce(r.STAGE_REACHED, 0) STAGE_REACHED,
       case when r.CRNT_DEL_AGING is null then '9 · No date' when r.CRNT_DEL_AGING > 0 then '1 · Overdue'
            when r.CRNT_DEL_AGING > -8 then '2 · Due in 7 days' when r.CRNT_DEL_AGING > -31 then '3 · Due in 8-30 days'
            else '4 · Due later' end DELIVERY_BAND,
       to_char(r.CUR_DELIVERY_DATE, 'YYYY-MM') DELIVERY_MONTH, r.PO_QTY, r.PO_VAL, r.GRC_QTY, r.PEND_PO_QTY, r.PEND_PO_VAL,
       iff(r.CRNT_DEL_AGING > 0, r.PEND_PO_VAL, 0) OVERDUE_V, iff(r.CRNT_DEL_AGING > 0, r.PEND_PO_QTY, 0) OVERDUE_Q,
       iff(r.CRNT_STAT_OVER_AGING > 0, 1, 0) OVER_STAT_F, r.CRNT_STAT_AGEING, r.NO_OF_EXTENSION, 1 ROW_F
from V2RETAIL.PULSE.V_RPT_SRM_GRC_PEND r;
grant select on view V2RETAIL.PULSE.V_BI_SRM_GRC_PEND to role PULSE_SVC_ROLE;
