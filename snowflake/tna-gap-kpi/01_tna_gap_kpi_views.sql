create or replace view V2RETAIL.PULSE.V_TNA_GAP_NAME
  comment = 'T&A gap master: business name, KPI measure and sort order per GAP_CODE of GOLD.TNA_GAP_HIST'
as select * from values
  (1,  'VND_CONF_2D',   'Vendor PO confirmation pending > 2 days', 'Days since PO / status'),
  (2,  'RAISED_LT7',    'PO raised with delivery lead time < 7 days', 'Lead time (days)'),
  (3,  'PROC_7D',       'Process status overageing > 7 days', 'Days over routing TAT'),
  (4,  'CITY_STAT_OVR', 'City-wise status overdue', 'Days over routing TAT'),
  (5,  'ASN_HOLD',      'ASN on hold', 'Days on hold'),
  (6,  'ASN_APPR_4D',   'ASN approved, not dispatched > 4 days', 'Days since approval'),
  (7,  'TRANSIT_3D',    'In transit > 3 days', 'Days in transit'),
  (8,  'GATE_2D',       'Gate entry, GRC pending > 2 days', 'Days at gate'),
  (9,  'DEL_OVR',       'PO delivery overdue', 'Days past ex-factory date'),
  (10, 'DEL_EXT_3',     'PO delivery date extended > 3 times', 'No. of extensions')
  as t(GAP_SEQ, GAP_CODE, GAP_NAME, MEASURE_NAME);

create or replace view V2RETAIL.PULSE.V_TNA_GAP_PO
  comment = 'T&A gap at PO grain (one row per snapshot x gap x PO). Routing status is PO-level, so articles are rolled up into ARTICLES / qty / value. Source GOLD.TNA_GAP_HIST.'
as
select g.SNAPSHOT_DATE, n.GAP_SEQ, g.GAP_CODE, n.GAP_NAME, n.MEASURE_NAME,
       g.PO_NUMBER,
       any_value(g.SITE_CD)   as SITE_CD,
       any_value(g.VND_CD)    as VENDOR_CODE,
       any_value(g.VND_NM)    as VENDOR_NAME,
       any_value(g.VND_CITY)  as VENDOR_CITY,
       any_value(g.TA_NAME)   as TA_NAME,
       any_value(g.DIV)       as DIVISION,
       any_value(g.SUB_DIV)   as SUB_DIVISION,
       any_value(g.MAJ_CAT)   as MAJOR_CATEGORY,
       any_value(g.PO_TYPE)   as PO_TYPE,
       any_value(g.CRNT_STAT) as ROUTING_STAGE,
       min(g.C_STAT_DATE)     as STAGE_SINCE,
       any_value(g.ROUTING_BGT_TAT) as STAGE_TAT_DAYS,
       min(g.DOC_DT)          as PO_DATE,
       min(g.EX_FACTORY_DEL_DT) as EX_FACTORY_DATE,
       max(g.GAP_DAYS)        as GAP_DAYS,
       max_by(g.GAP_BUCKET, g.GAP_DAYS) as GAP_BUCKET,
       count(distinct g.GEN_ART) as ARTICLES,
       sum(g.PEND_PO_QTY)     as PEND_QTY,
       sum(g.PEND_PO_VAL)     as PEND_VALUE
from V2RETAIL.GOLD.TNA_GAP_HIST g
join V2RETAIL.PULSE.V_TNA_GAP_NAME n on n.GAP_CODE = g.GAP_CODE
group by g.SNAPSHOT_DATE, n.GAP_SEQ, g.GAP_CODE, n.GAP_NAME, n.MEASURE_NAME, g.PO_NUMBER;

create or replace view V2RETAIL.PULSE.V_TNA_GAP_KPI
  comment = 'T&A gap KPI scorecard: one row per snapshot x gap. POs / vendors / qty / value in gap, share of total pending, severity, bucket split, movement vs previous snapshot and vs 7 days ago.'
as
with pend as (
  select SNAPSHOT_DATE, count(distinct PO_NUMBER) TOTAL_PENDING_POS, count(distinct VND_CD) TOTAL_PENDING_VENDORS,
         sum(PEND_PO_QTY) TOTAL_PENDING_QTY, sum(PEND_PO_VAL) TOTAL_PENDING_VALUE
  from V2RETAIL.GOLD.TNA_GRC_PEND_PO_WISE_HIST group by 1),
k as (
  select SNAPSHOT_DATE, GAP_SEQ, GAP_CODE, GAP_NAME, MEASURE_NAME,
         count(*) POS_IN_GAP,
         count(distinct VENDOR_CODE) VENDORS_IN_GAP,
         count(distinct TA_NAME) TA_MEMBERS_IN_GAP,
         sum(PEND_QTY) PEND_QTY_IN_GAP,
         sum(PEND_VALUE) PEND_VALUE_IN_GAP,
         round(avg(GAP_DAYS), 1) AVG_GAP_DAYS,
         max(GAP_DAYS) MAX_GAP_DAYS,
         count_if(left(GAP_BUCKET, 1) = '1') POS_BUCKET_1,
         count_if(left(GAP_BUCKET, 1) = '2') POS_BUCKET_2,
         count_if(left(GAP_BUCKET, 1) = '3') POS_BUCKET_3,
         min(iff(left(GAP_BUCKET, 1) = '1', GAP_BUCKET, null)) BUCKET_1,
         min(iff(left(GAP_BUCKET, 1) = '2', GAP_BUCKET, null)) BUCKET_2,
         min(iff(left(GAP_BUCKET, 1) = '3', GAP_BUCKET, null)) BUCKET_3
  from V2RETAIL.PULSE.V_TNA_GAP_PO group by 1, 2, 3, 4, 5),
mv as (
  select c.SNAPSHOT_DATE, c.GAP_CODE,
         count_if(p.PO_NUMBER is null) NEW_POS,
         count_if(p.PO_NUMBER is not null) CARRIED_POS
  from V2RETAIL.PULSE.V_TNA_GAP_PO c
  left join V2RETAIL.PULSE.V_TNA_GAP_PO p
    on p.GAP_CODE = c.GAP_CODE and p.PO_NUMBER = c.PO_NUMBER and p.SNAPSHOT_DATE = dateadd(day, -1, c.SNAPSHOT_DATE)
  group by 1, 2)
select k.SNAPSHOT_DATE, k.GAP_SEQ, k.GAP_CODE, k.GAP_NAME, k.MEASURE_NAME,
       k.POS_IN_GAP,
       round(100 * k.POS_IN_GAP / nullif(pd.TOTAL_PENDING_POS, 0), 1) PCT_OF_PENDING_POS,
       k.VENDORS_IN_GAP,
       k.TA_MEMBERS_IN_GAP,
       k.PEND_QTY_IN_GAP,
       k.PEND_VALUE_IN_GAP,
       round(k.PEND_VALUE_IN_GAP / 1e7, 2) PEND_VALUE_CR,
       round(100 * k.PEND_VALUE_IN_GAP / nullif(pd.TOTAL_PENDING_VALUE, 0), 1) PCT_OF_PENDING_VALUE,
       k.AVG_GAP_DAYS, k.MAX_GAP_DAYS,
       k.BUCKET_1, k.POS_BUCKET_1, k.BUCKET_2, k.POS_BUCKET_2, k.BUCKET_3, k.POS_BUCKET_3,
       iff(y.POS_IN_GAP is null, null, mv.NEW_POS) NEW_POS_TODAY,
       iff(y.POS_IN_GAP is null, null, y.POS_IN_GAP - mv.CARRIED_POS) POS_CLEARED_TODAY,
       k.POS_IN_GAP - y.POS_IN_GAP POS_CHANGE_VS_PREV_DAY,
       k.POS_IN_GAP - w.POS_IN_GAP POS_CHANGE_VS_7_DAYS,
       round(k.PEND_VALUE_IN_GAP / 1e7 - w.PEND_VALUE_IN_GAP / 1e7, 2) VALUE_CR_CHANGE_VS_7_DAYS,
       case when w.POS_IN_GAP is null then 'NO HISTORY'
            when k.POS_IN_GAP < w.POS_IN_GAP then 'IMPROVING'
            when k.POS_IN_GAP > w.POS_IN_GAP then 'WORSENING'
            else 'FLAT' end TREND_7D,
       pd.TOTAL_PENDING_POS, round(pd.TOTAL_PENDING_VALUE / 1e7, 2) TOTAL_PENDING_VALUE_CR
from k
join pend pd on pd.SNAPSHOT_DATE = k.SNAPSHOT_DATE
left join mv on mv.SNAPSHOT_DATE = k.SNAPSHOT_DATE and mv.GAP_CODE = k.GAP_CODE
left join k y on y.GAP_CODE = k.GAP_CODE and y.SNAPSHOT_DATE = dateadd(day, -1, k.SNAPSHOT_DATE)
left join k w on w.GAP_CODE = k.GAP_CODE and w.SNAPSHOT_DATE = dateadd(day, -7, k.SNAPSHOT_DATE);

create or replace view V2RETAIL.PULSE.V_TNA_GAP_KPI_VENDOR
  comment = 'T&A gap KPIs per snapshot x gap x vendor (POs, value, avg/max days) for vendor accountability.'
as
select SNAPSHOT_DATE, GAP_SEQ, GAP_CODE, GAP_NAME, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY,
       count(*) POS_IN_GAP, sum(PEND_QTY) PEND_QTY_IN_GAP, sum(PEND_VALUE) PEND_VALUE_IN_GAP,
       round(sum(PEND_VALUE) / 1e7, 2) PEND_VALUE_CR, round(avg(GAP_DAYS), 1) AVG_GAP_DAYS, max(GAP_DAYS) MAX_GAP_DAYS,
       listagg(distinct TA_NAME, ', ') TA_NAMES
from V2RETAIL.PULSE.V_TNA_GAP_PO group by 1, 2, 3, 4, 5, 6, 7;

grant select on view V2RETAIL.PULSE.V_TNA_GAP_NAME to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_TNA_GAP_PO to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_TNA_GAP_KPI to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_TNA_GAP_KPI_VENDOR to role PULSE_SVC_ROLE;

select GAP_NAME, POS_IN_GAP, PCT_OF_PENDING_POS, VENDORS_IN_GAP, PEND_VALUE_CR, PCT_OF_PENDING_VALUE, AVG_GAP_DAYS, MAX_GAP_DAYS,
       POS_BUCKET_1, POS_BUCKET_2, POS_BUCKET_3, NEW_POS_TODAY, POS_CLEARED_TODAY, POS_CHANGE_VS_PREV_DAY, POS_CHANGE_VS_7_DAYS, TREND_7D
from V2RETAIL.PULSE.V_TNA_GAP_KPI where SNAPSHOT_DATE = '2026-11-18' order by GAP_SEQ;
