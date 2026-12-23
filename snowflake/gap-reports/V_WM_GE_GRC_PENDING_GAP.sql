-- 22-Dec-2026 (V64150): GAP versions of the GATE ENTRY GRC PENDING reports (RDC-OPS > REPORTS > INBOUND > RDC-FLOOR PENDING-RPT,
-- Gap side). Gap = gate entry done, GRC still pending more than 2 days later (PENDING_DAYS > 2, PENDING_DAYS = days from the gate
-- entry date to today).

-- GATE ENTRY GRC PENDING GAP Dashboard (dataset wm_ge_grc_pending_gap) and GE GRC PENDING - Article details GAP
create or replace view V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_DETAIL_GAP
  COMMENT='GE GRC PENDING GAP: V_WM_GE_GRC_PENDING_DETAIL, gate entries with GRC pending more than 2 days (PENDING_DAYS > 2)'
as
select * from V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_DETAIL where PENDING_DAYS > 2;

-- GE GRC PENDING - Gate entry / PO wise GAP
create or replace view V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_GE_GAP
  COMMENT='GE GRC PENDING GAP gate entry / PO wise: V_WM_GE_GRC_PENDING_GE, PENDING_DAYS > 2'
as
select * from V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_GE where PENDING_DAYS > 2;

-- GE GRC PENDING - Day wise GAP
create or replace view V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_DATE_GAP
  COMMENT='GE GRC PENDING GAP day wise: V_WM_GE_GRC_PENDING_DATE, gate entry days pending more than 2 days (PENDING_DAYS > 2)'
as
select * from V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_DATE where PENDING_DAYS > 2;
