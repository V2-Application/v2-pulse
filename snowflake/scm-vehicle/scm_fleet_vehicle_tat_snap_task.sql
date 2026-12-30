-- VEHICLE TAT, date-wise since 28-Dec-2026: the report's table (mst.master scm-vehicle-tat), its 4 KPI cards (bi.dataset scm_vehicle_tat) and the
-- one-liner dashboard (/vehicle-tat-oneliner) all read ONE table, PULSE.SCM_FLEET_VEHICLE_TAT_SNAP (one row per trip from 01-Nov-2026), not the
-- views: the GPS geofence trip logic is too slow for a page (45 s limit, 23-Dec-2026: "Could not load rows").
-- Rebuilt every 30 min 06:00-23:30 IST on SHARED_XS_WH, in 3 steps:
--   1. SCM_VEHICLE_GATE_PASS_HIST  the days GOLD.RDC_GATE_EXIT_DETAIL has (last 30) are replaced by its current rows; older days stay as they are
--   2. SCM_VEHICLE_TAT_DROP_TMP    trip x drop rows, stored: read inline by the big view they are computed again and again (> 5 min instead of ~25 s)
--   3. SCM_FLEET_VEHICLE_TAT_SNAP  the report's rows
-- First run, as DATA_PLATFORM_ADMIN, in this order: scm_vehicle_gate_pass_hist.sql, v_scm_vehicle_tat_drop_hist.sql, the CREATE of the drop table below,
-- v_scm_fleet_vehicle_tat.sql, then the rest of this file.
create or replace table V2RETAIL.PULSE.SCM_VEHICLE_TAT_DROP_TMP as select * from V2RETAIL.PULSE.V_SCM_VEHICLE_TAT_DROP_HIST;

create or replace table V2RETAIL.PULSE.SCM_FLEET_VEHICLE_TAT_SNAP copy grants as select * from V2RETAIL.PULSE.V_SCM_FLEET_VEHICLE_TAT;
grant select on table V2RETAIL.PULSE.SCM_FLEET_VEHICLE_TAT_SNAP to role PULSE_SVC_ROLE;

create or replace task V2RETAIL.PULSE.TASK_SCM_FLEET_VEHICLE_TAT_SNAP
  warehouse = SHARED_XS_WH
  schedule = 'USING CRON 0,30 6-23 * * * Asia/Kolkata'
  comment = 'V2Pulse FLEET MANAGEMENT > VEHICLE TAT (report, KPI cards, one-liner): gate pass history -> trip drops -> PULSE.SCM_FLEET_VEHICLE_TAT_SNAP every 30 min. Source: snowflake/scm-vehicle/scm_fleet_vehicle_tat_snap_task.sql'
as
begin
  create or replace temporary table V2RETAIL.PULSE.TMP_SCM_GATE_PASS_NOW as
    select * from V2RETAIL.PULSE.V_SCM_VEHICLE_GATE_PASS_SRC where exit_date >= (select min(exit_date) from V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL);
  begin transaction;
  delete from V2RETAIL.PULSE.SCM_VEHICLE_GATE_PASS_HIST where exit_date >= (select min(exit_date) from V2RETAIL.PULSE.TMP_SCM_GATE_PASS_NOW);
  insert into V2RETAIL.PULSE.SCM_VEHICLE_GATE_PASS_HIST select * from V2RETAIL.PULSE.TMP_SCM_GATE_PASS_NOW;
  commit;
  insert overwrite into V2RETAIL.PULSE.SCM_VEHICLE_TAT_DROP_TMP select * from V2RETAIL.PULSE.V_SCM_VEHICLE_TAT_DROP_HIST;
  insert overwrite into V2RETAIL.PULSE.SCM_FLEET_VEHICLE_TAT_SNAP select * from V2RETAIL.PULSE.V_SCM_FLEET_VEHICLE_TAT;
end;

alter task V2RETAIL.PULSE.TASK_SCM_FLEET_VEHICLE_TAT_SNAP resume;
