-- =====================================================================================
-- Retail Ops GAP sheets - ACTUAL REMARKS (typed on the page)
-- Applied in Snowflake on 11-Dec-2026 (shared by local, dev and live).
--
-- First sheet: Emp Wise Yes/No > GAP - STORE WISE (pack eyn, sheet GAP_ST): a last column
-- ACTUAL REMARKS, one remark per store and report date (AS_OF), typed in the grid and saved
-- by PUT /api/v1/emp-wise-yn/GAP_ST/remark (pulse/modules/sopchk.py, REMARK_SHEETS).
-- The app writes as PULSE_SVC_ROLE; every save is also logged here and audited (ro.gap_remark).
-- =====================================================================================
-- 11-Dec-2026 later: NO LONGER USED. The user preferred a system-written remark
-- ("WHY IN GAP", built in pulse/modules/sopchk.py _eyn_gap_why from the report's own figures),
-- so the typed column and PUT /remark were removed. These two tables hold only 2 test log rows
-- and no remark; they can be dropped:
--   drop table V2RETAIL.PULSE.RO_GAP_REMARK;  drop table V2RETAIL.PULSE.RO_GAP_REMARK_LOG;
-- =====================================================================================

create table if not exists V2RETAIL.PULSE.RO_GAP_REMARK (
  PACK varchar not null, SHEET varchar not null, ST varchar not null, AS_OF date not null,
  REMARK varchar(500), UPDATED_BY varchar(20), UPDATED_BY_NAME varchar(120), UPDATED_AT timestamp_ntz
) comment = 'V2Pulse Retail Ops GAP sheets: ACTUAL REMARKS typed on the page, one per report pack / sheet / store / report date (AS_OF). First: Emp Wise Yes/No GAP - STORE WISE (eyn / GAP_ST). Written by the app as PULSE_SVC_ROLE; every save also in RO_GAP_REMARK_LOG. UPDATED_AT IST. 11-Dec-2026.';

create table if not exists V2RETAIL.PULSE.RO_GAP_REMARK_LOG (
  PACK varchar, SHEET varchar, ST varchar, AS_OF date, OLD_REMARK varchar(500), NEW_REMARK varchar(500),
  UPDATED_BY varchar(20), UPDATED_BY_NAME varchar(120), UPDATED_AT timestamp_ntz
) comment = 'Every save of PULSE.RO_GAP_REMARK (old and new remark, who, when IST). 11-Dec-2026.';

grant ownership on table V2RETAIL.PULSE.RO_GAP_REMARK to role DATA_PLATFORM_ADMIN copy current grants;
grant ownership on table V2RETAIL.PULSE.RO_GAP_REMARK_LOG to role DATA_PLATFORM_ADMIN copy current grants;
grant select, insert, update on table V2RETAIL.PULSE.RO_GAP_REMARK to role PULSE_SVC_ROLE;
grant select, insert on table V2RETAIL.PULSE.RO_GAP_REMARK_LOG to role PULSE_SVC_ROLE;

-- Who wrote what:
-- select * from V2RETAIL.PULSE.RO_GAP_REMARK_LOG order by UPDATED_AT desc;
