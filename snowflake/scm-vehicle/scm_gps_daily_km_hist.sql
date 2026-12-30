-- GPS daily km history for LORRY RUNNING KM (24-Dec-2026, piyush)
--
-- Why: SRM_OPS.SP_SCM_GPS_PULL deletes and reloads BRONZE.SCM_GPS_DAILY_KM whole, and the
-- Vehicle Log app only sends the last ~30 days. Every day the oldest day dropped out of the
-- report (Oct and 1-15 Nov are already lost). GOLD.SCM_GPS_DAILY_KM_HIST was a one-off copy
-- taken 16-Dec (16-Nov..16-Dec) with no job behind it.
--
-- What:
--   1. MERGE the reloaded BRONZE table into the history table: new lorry-days are added,
--      changed ones updated (corrections made in the app within 30 days flow through),
--      nothing is ever deleted.
--   2. Task T_SCM_GPS_KM_HIST runs that MERGE at 03:15 and 13:00 IST, after the 02:30 and
--      12:00 pulls (the pull retries for up to ~8 minutes).
--   3. SILVER.V_SCM_LORRY_RUNNING_KM reads BRONZE first and the history table only for the
--      days older than the oldest BRONZE day. Rows for days still in BRONZE are unchanged.
--      PULSE.V_SCM_LORRY_RUNNING_KM_GPSFIX is not changed (it reads BRONZE only for the last
--      load time).
--
-- Run as ACCOUNTADMIN (owner of the view and of the SRM_OPS GPS tasks).
-- Backup of the view before this change:
--   backup/V_SCM_LORRY_RUNNING_KM_SILVER_20261224_before_hist.sql

-- 1. merge (also the task body)
merge into V2RETAIL.GOLD.SCM_GPS_DAILY_KM_HIST h
using V2RETAIL.BRONZE.SCM_GPS_DAILY_KM b
   on h.VEHICLE_NO = b.VEHICLE_NO and h.REPORT_DATE = b.REPORT_DATE
when matched and (h.LOADED_AT is distinct from b.LOADED_AT) then update set
     RUNNING_KM = b.RUNNING_KM, AVG_SPEED = b.AVG_SPEED, MAX_SPEED = b.MAX_SPEED,
     MOTION_MIN = b.MOTION_MIN, IDLE_MIN = b.IDLE_MIN, STOP_MIN = b.STOP_MIN,
     CONTINUOUS_HALT_MIN = b.CONTINUOUS_HALT_MIN, ODOMETER = b.ODOMETER,
     SOURCE_USED = b.SOURCE_USED, CONFIDENCE = b.CONFIDENCE, LOADED_AT = b.LOADED_AT
when not matched then insert
     (VEHICLE_NO, REPORT_DATE, RUNNING_KM, AVG_SPEED, MAX_SPEED, MOTION_MIN, IDLE_MIN, STOP_MIN,
      CONTINUOUS_HALT_MIN, ODOMETER, SOURCE_USED, CONFIDENCE, LOADED_AT)
     values
     (b.VEHICLE_NO, b.REPORT_DATE, b.RUNNING_KM, b.AVG_SPEED, b.MAX_SPEED, b.MOTION_MIN, b.IDLE_MIN, b.STOP_MIN,
      b.CONTINUOUS_HALT_MIN, b.ODOMETER, b.SOURCE_USED, b.CONFIDENCE, b.LOADED_AT);

-- 2. task
create or replace task V2RETAIL.SRM_OPS.T_SCM_GPS_KM_HIST
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 15 3,13 * * * Asia/Kolkata'
  comment = '24-Dec-2026 piyush: keeps GOLD.SCM_GPS_DAILY_KM_HIST (all lorry-days ever loaded) from BRONZE.SCM_GPS_DAILY_KM, which the GPS pull reloads with only ~30 days. Runs after T_SCM_GPS_FULL (02:30) and T_SCM_GPS_FULL_NOON (12:00). Read by SILVER.V_SCM_LORRY_RUNNING_KM for days older than BRONZE. Repo snowflake/scm-vehicle/scm_gps_daily_km_hist.sql.'
as
merge into V2RETAIL.GOLD.SCM_GPS_DAILY_KM_HIST h
using V2RETAIL.BRONZE.SCM_GPS_DAILY_KM b
   on h.VEHICLE_NO = b.VEHICLE_NO and h.REPORT_DATE = b.REPORT_DATE
when matched and (h.LOADED_AT is distinct from b.LOADED_AT) then update set
     RUNNING_KM = b.RUNNING_KM, AVG_SPEED = b.AVG_SPEED, MAX_SPEED = b.MAX_SPEED,
     MOTION_MIN = b.MOTION_MIN, IDLE_MIN = b.IDLE_MIN, STOP_MIN = b.STOP_MIN,
     CONTINUOUS_HALT_MIN = b.CONTINUOUS_HALT_MIN, ODOMETER = b.ODOMETER,
     SOURCE_USED = b.SOURCE_USED, CONFIDENCE = b.CONFIDENCE, LOADED_AT = b.LOADED_AT
when not matched then insert
     (VEHICLE_NO, REPORT_DATE, RUNNING_KM, AVG_SPEED, MAX_SPEED, MOTION_MIN, IDLE_MIN, STOP_MIN,
      CONTINUOUS_HALT_MIN, ODOMETER, SOURCE_USED, CONFIDENCE, LOADED_AT)
     values
     (b.VEHICLE_NO, b.REPORT_DATE, b.RUNNING_KM, b.AVG_SPEED, b.MAX_SPEED, b.MOTION_MIN, b.IDLE_MIN, b.STOP_MIN,
      b.CONTINUOUS_HALT_MIN, b.ODOMETER, b.SOURCE_USED, b.CONFIDENCE, b.LOADED_AT);

alter task V2RETAIL.SRM_OPS.T_SCM_GPS_KM_HIST resume;

-- 3. view: in SILVER.V_SCM_LORRY_RUNNING_KM the G step becomes (rest of the view unchanged,
--    created with COPY GRANTS from the backup DDL):
--
-- G AS (SELECT UPPER(TRIM(VEHICLE_NO)) AS LORRY_NO, REPORT_DATE, RUNNING_KM, AVG_SPEED, MAX_SPEED, MOTION_MIN, IDLE_MIN, STOP_MIN, CONTINUOUS_HALT_MIN, ODOMETER, SOURCE_USED, CONFIDENCE
--       FROM (SELECT VEHICLE_NO, REPORT_DATE, RUNNING_KM, AVG_SPEED, MAX_SPEED, MOTION_MIN, IDLE_MIN, STOP_MIN, CONTINUOUS_HALT_MIN, ODOMETER, SOURCE_USED, CONFIDENCE
--             FROM V2RETAIL.BRONZE.SCM_GPS_DAILY_KM
--             UNION ALL   -- days the GPS pull no longer reloads (24-Dec-2026)
--             SELECT VEHICLE_NO, REPORT_DATE, RUNNING_KM, AVG_SPEED, MAX_SPEED, MOTION_MIN, IDLE_MIN, STOP_MIN, CONTINUOUS_HALT_MIN, ODOMETER, SOURCE_USED, CONFIDENCE
--             FROM V2RETAIL.GOLD.SCM_GPS_DAILY_KM_HIST
--             WHERE REPORT_DATE < (SELECT COALESCE(MIN(REPORT_DATE), '9999-12-31'::DATE) FROM V2RETAIL.BRONZE.SCM_GPS_DAILY_KM))),
