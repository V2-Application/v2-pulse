-- 28-Dec-2026: GAP versions of the GRT putaway reports (SCM > RDC-OPS > REPORTS > MSA > RDC-GRT-PUTAWAY-RPT, Gap side).
-- Gap = "GRT PUTAWAY PENDING > 1 DAY": a store-GRT crate line scanned at the RDC with no storage bin yet (putaway pending)
-- more than 1 day after its scan date (AGEING_DAYS = today IST - scan date > 1, i.e. scanned 2+ days ago), as the GRC vs Putaway gap.

-- GRT Scanning & Putaway GAP Dashboard (BI dataset wm_grt_putway_gap): the dashboard's own rows, gap rows only
create or replace view V2RETAIL.PULSE.V_WM_GRT_PUTWAY_BI3_GAP
  COMMENT='GRT putaway GAP: V_WM_GRT_PUTWAY_BI3 (snapshot, 30 min) pending crates over 1 day only (PUTAWAY_STATUS PENDING, AGEING_DAYS > 1)'
as
select * from V2RETAIL.PULSE.V_WM_GRT_PUTWAY_BI3
where PUTAWAY_STATUS = 'PENDING' and AGEING_DAYS > 1;

-- GRT Putaway GAP (master wm-grt-putway-gap): the SE16 ZWM_GRT_PUTWAY lines (master wm-grt-putway's columns) of the gap,
-- + AGEING_DAYS (pending = no storage bin, as the dashboard)
create or replace view V2RETAIL.PULSE.V_WM_GRT_PUTWAY_GAP
  COMMENT='GRT putaway GAP detailed: V_WM_GRT_PUTWAY lines with no storage bin (putaway pending) scanned more than 1 day ago (AGEING_DAYS > 1)'
as
select v.*, datediff(day, v.SCAN_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) as AGEING_DAYS
from V2RETAIL.PULSE.V_WM_GRT_PUTWAY v
where nullif(trim(v.STOR_BIN), '') is null
  and datediff(day, v.SCAN_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) > 1;
