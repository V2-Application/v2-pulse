-- 22-Dec-2026 (V64150): GAP versions of the GRC vs Putaway Pending reports (RDC-OPS > REPORTS > INBOUND > GRC vs Putaway, Gap side).
-- Gap = a crate scanned at GRC whose putaway is still pending more than 1 day later (AGEING_DAYS > 1).
-- 24-Dec-2026 (V64150, approved by Anupam Singh): sources switched to the MBLNR-not-blank views (_MBLNR, built by
-- snowflake/grc-vs-putaway-mblnr/grc_putaway_mblnr.py): only SAP ZWM_ITEM_PUTWAY lines with their own GRC no, no EKBE fill.

-- GRC vs Putaway Pending GAP Dashboard (BI dataset wm_grc_vs_putaway_gap): the dashboard's own lines, gap rows only
create or replace view V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_LINES_GAP
  COMMENT='GRC vs Putaway GAP: V_WM_GRC_VS_PUTAWAY_LINES_MBLNR (MBLNR not blank), pending crates over 1 day only (CRATE_STATUS PENDING, AGEING_DAYS > 1)'
as
select * from V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_LINES_MBLNR
where CRATE_STATUS = 'PENDING' and AGEING_DAYS > 1;

-- GRC vs Putaway - Date wise GAP (master wm-grc-vs-putaway-date-gap): dates that still have crates pending over 1 day
create or replace view V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_DATE_GAP
  COMMENT='GRC vs Putaway GAP date wise: V_WM_GRC_VS_PUTAWAY_DATE_MBLNR (MBLNR not blank) rows with crates pending (CRATES_PENDING > 0) and AGEING_DAYS > 1'
as
select * from V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_DATE_MBLNR
where CRATES_PENDING > 0 and AGEING_DAYS > 1;

-- GRC vs Putaway - PO wise GAP (master wm-grc-vs-putaway-po-gap): PO / GRC rows that still have crates pending over 1 day
create or replace view V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_PO_GAP
  COMMENT='GRC vs Putaway GAP PO wise: V_WM_GRC_VS_PUTAWAY_PO_SEG_MBLNR (MBLNR not blank) rows with crates pending (CRATES_PENDING > 0) and AGEING_DAYS > 1'
as
select * from V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_PO_SEG_MBLNR
where CRATES_PENDING > 0 and AGEING_DAYS > 1;

-- Putaway Pending Crates GAP (master wm-putaway-pending-crates-gap): Putaway Pending Crates, gap rows only;
-- crate codes up to SB, as the dashboard (crate <= 'SB~')
create or replace view V2RETAIL.PULSE.V_WM_PUTAWAY_PENDING_CRATES_GAP
  COMMENT='GRC vs Putaway GAP detailed: V_WM_PUTAWAY_PENDING_CRATES_SEG_MBLNR (MBLNR not blank), crates pending putaway over 1 day (AGEING_DAYS > 1, crate <= SB~)'
as
select * from V2RETAIL.PULSE.V_WM_PUTAWAY_PENDING_CRATES_SEG_MBLNR
where AGEING_DAYS > 1 and CRATE <= 'SB~';
