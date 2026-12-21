-- VEHICLE HOLDING REPORT Dashboard - holding counted on every day a vehicle is inside (21-Dec-2026, V64150: "the holding vehicle
-- count is wrong, also it shows the wrong count after the date filter").
-- V_SCM_LOGI_HOLDING_BI (the dashboard's old source, not changed) has one row per stay, dated by the day the vehicle went IN: a vehicle
-- that came in on 19-Dec and was still inside on 20-Dec was not counted on 20-Dec, and its 30 hours all fell on 19-Dec
-- (20-Dec: 69 vehicles by in-date, 90 actually holding that day; 21-Dec: 19 against 71).
-- This view has one row per stay per day it covers (in day .. out day; an open stay up to its last GPS reading):
--   HOLD_DATE           the day
--   HOLDING_MINUTES / HOLDING_HRS   the time inside on that day (sums to the stay's time over its days)
--   STAY_ID             the stay (vehicle + location + in time): "Stays" counts distinct stays, so a 3-day stay is one stay
--   STAY_HOLDING_HRS    the whole stay's hours: "Max holding hrs" and HOLD_BUCKET use it
--   IN_TIME / OUT_TIME / HOLDING_TIME_HHMM / STATUS / SOURCE / INSIDE_VEHICLE  the stay's, on each of its days
-- Dataset scm_logi_holding reads it (pulse/modules/scm_logi_holding_day.py, at start-up). Run once in Snowflake (mis profile).
-- Undo: point the dataset back to V_SCM_LOGI_HOLDING_BI (and its Stays / Max measures to STAY / HOLDING_HRS), then DROP VIEW.
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_SCM_LOGI_HOLDING_BI_DAY COPY GRANTS
COMMENT = 'VEHICLE HOLDING REPORT Dashboard source: one row per vehicle stay per day it covers (V_SCM_LOGI_HOLDING_BI split by day), so a date filter counts every vehicle holding that day.'
AS
WITH s AS (
  SELECT h.*,
         TO_TIMESTAMP_NTZ(h.IN_TIME, 'YYYY-MM-DD HH24:MI') AS T_IN,
         DATEADD(MINUTE, h.HOLDING_MINUTES, TO_TIMESTAMP_NTZ(h.IN_TIME, 'YYYY-MM-DD HH24:MI')) AS T_OUT,
         h.VEHICLE_NUMBER || '|' || h.LOCATION || '|' || h.IN_TIME AS STAY_ID
  FROM V2RETAIL.PULSE.V_SCM_LOGI_HOLDING_BI h
  WHERE h.IN_TIME IS NOT NULL),
d AS (
  SELECT s.*, DATEADD(DAY, f.VALUE::INT, s.T_IN::DATE) AS DAY_D
  FROM s, LATERAL FLATTEN(INPUT => ARRAY_GENERATE_RANGE(0, DATEDIFF(DAY, s.T_IN::DATE, s.T_OUT::DATE) + 1)) f)
SELECT DAY_D AS HOLD_DATE, VEHICLE_NUMBER, LOCATION, LOCATION_TYPE, STATE, IN_TIME, OUT_TIME, HOLDING_TIME_HHMM,
       DATEDIFF(MINUTE, GREATEST(T_IN, DAY_D::TIMESTAMP_NTZ), LEAST(T_OUT, DATEADD(DAY, 1, DAY_D)::TIMESTAMP_NTZ)) AS HOLDING_MINUTES,
       STATUS, SOURCE, LAST_REFRESHED, STAY,
       ROUND(DATEDIFF(MINUTE, GREATEST(T_IN, DAY_D::TIMESTAMP_NTZ), LEAST(T_OUT, DATEADD(DAY, 1, DAY_D)::TIMESTAMP_NTZ)) / 60, 2) AS HOLDING_HRS,
       INSIDE_VEHICLE, HOLD_BUCKET, STAY_ID, HOLDING_HRS AS STAY_HOLDING_HRS
FROM d;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_SCM_LOGI_HOLDING_BI_DAY TO ROLE PULSE_SVC_ROLE
