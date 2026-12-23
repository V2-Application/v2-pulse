-- 23-Dec-2026 (V64150): GAP of DO PENDING - dashboard / DO wise (full export) / DH24 / DW01 (WAREHOUSE > ... > DO VS SCAN PENDING >
-- DO PEND RPT, Gap side): "DO CREATED PICKING PENDING > 1 DAY". Both pending types (user's choice): PICKING NOT STARTED and
-- PARTIALLY PICKED - DO OPEN. Age = AGE_DAYS (days from DO date to today), > 1 = a DO dated 2+ days ago (a DO has one DO date,
-- so the whole DO is in or out and the whole-DO qty columns still add up).
-- Read only: V_WM_DO_PEND_LINES_PT (the dashboards' view) is read, never changed. The DO wise export's own view
-- (V_WM_DO_PEND_DO_WISE, Anupam's) is not readable here: its gap is the same grouping (from its definition) over the gap lines.

create or replace view V2RETAIL.PULSE.V_WM_DO_PEND_LINES_PT_GAP copy grants
  COMMENT='DO PENDING GAP: pending DO lines (picking not started + partially picked, DO open) whose DO is more than 1 day old (AGE_DAYS > 1)'
as
select * from V2RETAIL.PULSE.V_WM_DO_PEND_LINES_PT
 where AGE_DAYS > 1 and ROW_PEND_STATUS = 'PENDING';

grant select on view V2RETAIL.PULSE.V_WM_DO_PEND_LINES_PT_GAP to role PULSE_SVC_ROLE;

create or replace view V2RETAIL.PULSE.V_WM_DO_PEND_DO_WISE_GAP copy grants
  COMMENT='DO PENDING GAP - DO wise: one row per DC x DO x segment x picker of the gap lines (DO pending picking > 1 day), the DO wise export columns'
as
select DC, DO_NO, SEG as SEGMENT, DO_DATE, AGEING, PEND_TYPE, SITE as STORE_CODE, STORE_NM as STORE_NAME,
       case STORE_STATUS when 'ACT' then 'ACTIVE' when 'IN-ACT' then 'INACTIVE' else STORE_STATUS end as STORE_STATUS,
       PICKER, count(*) as LINES, sum(DO_QTY) as DO_QTY, sum(SCAN_QTY) as SCANNED_QTY, sum(PEND_QTY) as PENDING_QTY,
       round(sum(PEND_QTY) / nullif(sum(DO_QTY), 0) * 100, 1) as PENDING_PCT, max(AGE_DAYS) as MAX_AGE_DAYS,
       max(LAST_REFRESHED) as LAST_REFRESHED
  from V2RETAIL.PULSE.V_WM_DO_PEND_LINES_PT_GAP
 group by DC, DO_NO, SEG, DO_DATE, AGEING, PEND_TYPE, SITE, STORE_NM, STORE_STATUS, PICKER;

grant select on view V2RETAIL.PULSE.V_WM_DO_PEND_DO_WISE_GAP to role PULSE_SVC_ROLE
