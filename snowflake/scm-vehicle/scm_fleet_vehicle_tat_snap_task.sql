-- VEHICLE TAT (master scm-vehicle-tat) page reads this table, not the view: PULSE.V_SCM_FLEET_VEHICLE_TAT takes ~60 s
-- (GPS geofence trip logic) and the V2Pulse rows call gives up after 45 s (23-Dec-2026: "Could not load rows").
-- Rebuilt every 30 min 06:00-23:30 IST on SHARED_XS_WH (~1 min a run). INSERT OVERWRITE keeps the table and its grants;
-- after changing the view's columns, recreate the table once with the CREATE below.
create table if not exists V2RETAIL.PULSE.SCM_FLEET_VEHICLE_TAT_SNAP as
  select * from V2RETAIL.PULSE.V_SCM_FLEET_VEHICLE_TAT;

create or replace task V2RETAIL.PULSE.TASK_SCM_FLEET_VEHICLE_TAT_SNAP
  warehouse = SHARED_XS_WH
  schedule = 'USING CRON 0,30 6-23 * * * Asia/Kolkata'
  comment = 'V2Pulse FLEET MANAGEMENT > VEHICLE TAT: snapshot PULSE.V_SCM_FLEET_VEHICLE_TAT into PULSE.SCM_FLEET_VEHICLE_TAT_SNAP every 30 min (view ~60 s, page limit 45 s). Source: snowflake/scm-vehicle/scm_fleet_vehicle_tat_snap_task.sql'
as
  insert overwrite into V2RETAIL.PULSE.SCM_FLEET_VEHICLE_TAT_SNAP
  select * from V2RETAIL.PULSE.V_SCM_FLEET_VEHICLE_TAT;

alter task V2RETAIL.PULSE.TASK_SCM_FLEET_VEHICLE_TAT_SNAP resume;
