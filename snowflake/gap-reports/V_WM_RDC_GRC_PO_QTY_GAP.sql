-- 23-Dec-2026 (V64150): GAP of RDC GRC - Document / PO wise (SCM > RDC-OPS > REPORTS > INBOUND > RDC-GRC-RPT, Gap side):
-- "the condition is PO qty VS ACT QTY MISMATCH". Rule (user's choice: PO total vs all GRCs): PO QTY = the PO's ordered qty in SAP
-- (BRONZE.EKPO, deleted lines left out), ACT QTY = the PO's net GRC qty over all its GRC documents (GRCs from 01-04-2026).
-- Every GRC document row of a PO whose two differ shows, with PO QTY, ACT QTY, DIFF QTY (ACT - PO: - short, + excess)
-- and STATUS (SHORT / EXCESS). Partly received open POs show as SHORT.
--
-- Built from the same source as the original report: V_WM_RDC_GRC_DOC is V_WM_RDC_GRC_DETAIL grouped per GRC document, and
-- V_WM_RDC_GRC_DETAIL is a plain select from GOLD.DT_RDC_GRC_DAILY (snowflake/warehouse/rdc-grc-report/automation/
-- rdc_grc_pulse_views.sql). The doc CTE below repeats that grouping on GOLD.DT_RDC_GRC_DAILY with the same columns and formats,
-- so this view needs no read grant on V_WM_RDC_GRC_DETAIL (owned by ACCOUNTADMIN since 10-Nov-2026).
-- If V_WM_RDC_GRC_DOC's columns change, change the doc CTE to match.

create or replace view V2RETAIL.PULSE.V_WM_RDC_GRC_PO_QTY_GAP copy grants
  COMMENT='RDC GRC GAP Document / PO wise: GRC documents (as V_WM_RDC_GRC_DOC) of POs whose ordered qty (EKPO) differs from their total net GRC qty (PO QTY vs ACT QTY mismatch)'
as
with det as (
  select RDC_CODE, RDC, to_varchar(GRC_DATE, 'YYYY-MM-DD') as GRC_DATE, GRC_TIME, GRC_USER, MAT_DOC, MAT_DOC_YEAR, GRC_TYPE,
         PO_NO, PO_TYPE, to_varchar(PO_DATE, 'YYYY-MM-DD') as PO_DATE, PURCH_GROUP, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY,
         DELIVERY_NOTE, GATE_ENTRY_NO, to_varchar(GATE_ENTRY_DATE, 'YYYY-MM-DD') as GATE_ENTRY_DATE, VEHICLE_NO, GE_TO_GRC_DAYS,
         LINE_STATUS, ARTICLE, GRC_QTY, REVERSAL_QTY, NET_QTY, NET_VALUE,
         to_varchar(REFRESHED_AT, 'DD-MM-YYYY HH24:MI') as LAST_REFRESHED
    from V2RETAIL.GOLD.DT_RDC_GRC_DAILY),
doc as (
  select RDC_CODE, RDC, GRC_DATE, GRC_TIME, GRC_USER, MAT_DOC, MAT_DOC_YEAR, GRC_TYPE, PO_NO, PO_TYPE, PO_DATE,
         PURCH_GROUP, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY, DELIVERY_NOTE, GATE_ENTRY_NO, GATE_ENTRY_DATE, VEHICLE_NO,
         max(GE_TO_GRC_DAYS) as GE_TO_GRC_DAYS, max(iff(LINE_STATUS = 'REVERSED', 'Y', 'N')) as HAS_REVERSAL,
         count(distinct ARTICLE) as ARTICLES, sum(GRC_QTY) as GRC_QTY, sum(REVERSAL_QTY) as REVERSAL_QTY, sum(NET_QTY) as NET_QTY,
         sum(NET_VALUE) as NET_VALUE, max(LAST_REFRESHED) as LAST_REFRESHED
    from det
   group by RDC_CODE, RDC, GRC_DATE, GRC_TIME, GRC_USER, MAT_DOC, MAT_DOC_YEAR, GRC_TYPE, PO_NO, PO_TYPE, PO_DATE,
         PURCH_GROUP, VENDOR_CODE, VENDOR_NAME, VENDOR_CITY, DELIVERY_NOTE, GATE_ENTRY_NO, GATE_ENTRY_DATE, VEHICLE_NO),
po as (
  select ltrim(EBELN, '0') as PO_NO, sum(MENGE) as PO_QTY
    from V2RETAIL.BRONZE.EKPO
   where nvl(LOEKZ, '') = ''
   group by 1),
act as (
  select ltrim(PO_NO, '0') as PO_NO, sum(NET_QTY) as ACT_QTY
    from V2RETAIL.GOLD.DT_RDC_GRC_DAILY
   group by 1)
select d.*, po.PO_QTY, act.ACT_QTY, act.ACT_QTY - po.PO_QTY as DIFF_QTY,
       iff(act.ACT_QTY < po.PO_QTY, 'SHORT', 'EXCESS') as STATUS
  from doc d
  join po  on po.PO_NO  = ltrim(d.PO_NO, '0')
  join act on act.PO_NO = ltrim(d.PO_NO, '0')
 where round(act.ACT_QTY, 3) <> round(po.PO_QTY, 3);

grant select on view V2RETAIL.PULSE.V_WM_RDC_GRC_PO_QTY_GAP to role PULSE_SVC_ROLE;

-- 23-Dec-2026 (V64150: "create a one-liner dashboard of this gap report"): one row per gap PO for the dashboard, so the PO-level
-- PO QTY / ACT QTY / DIFF QTY add up once per PO (on the document view above they repeat on each GRC document row of the PO).
-- RDC = the RDC of the PO's first GRC (2 POs were received at both RDCs), dates as dates for the period slicer.
-- RECEIVED_BAND = ACT QTY as a % of PO QTY.
create or replace view V2RETAIL.PULSE.V_WM_RDC_GRC_PO_QTY_GAP_PO copy grants
  COMMENT='RDC GRC GAP PO qty vs ACT qty, one row per mismatched PO (one-liner dashboard): PO QTY, ACT QTY, DIFF, SHORT / EXCESS, received % band'
as
select min_by(RDC_CODE, GRC_DATE) as RDC_CODE, min_by(RDC, GRC_DATE) as RDC, PO_NO,
       max(PO_TYPE) as PO_TYPE, max(GRC_TYPE) as GRC_TYPE, to_date(max(PO_DATE)) as PO_DATE,
       max(VENDOR_CODE) as VENDOR_CODE, max(VENDOR_NAME) as VENDOR_NAME,
       to_date(min(GRC_DATE)) as FIRST_GRC_DATE, to_date(max(GRC_DATE)) as LAST_GRC_DATE,
       count(distinct MAT_DOC) as GRC_DOCS,
       max(PO_QTY) as PO_QTY, max(ACT_QTY) as ACT_QTY, max(DIFF_QTY) as DIFF_QTY,
       iff(max(DIFF_QTY) < 0, -max(DIFF_QTY), 0) as SHORT_QTY, iff(max(DIFF_QTY) > 0, max(DIFF_QTY), 0) as EXCESS_QTY,
       max(STATUS) as STATUS, iff(max(STATUS) = 'SHORT', 1, 0) as SHORT_PO, iff(max(STATUS) = 'EXCESS', 1, 0) as EXCESS_PO,
       case when max(PO_QTY) is null or max(PO_QTY) = 0 then '6. PO qty 0'
            when max(ACT_QTY) / max(PO_QTY) < 0.5 then '1. Below 50%'
            when max(ACT_QTY) / max(PO_QTY) < 0.9 then '2. 50% - 90%'
            when max(ACT_QTY) / max(PO_QTY) < 1   then '3. 90% - 100%'
            when max(ACT_QTY) / max(PO_QTY) <= 1.1 then '4. 100% - 110%'
            else '5. Above 110%' end as RECEIVED_BAND,
       max(LAST_REFRESHED) as LAST_REFRESHED
  from V2RETAIL.PULSE.V_WM_RDC_GRC_PO_QTY_GAP
 group by PO_NO;

grant select on view V2RETAIL.PULSE.V_WM_RDC_GRC_PO_QTY_GAP_PO to role PULSE_SVC_ROLE
