-- VEHICLE IN OUT - STORE / HUB / DC (2 KM GEOFENCE): whether the vehicle is V2's own, and if not, whose (21-Dec-2026, V64150: "add a
-- column: vehicle is of V2 or from transport"; then "I need the transporter name instead of only TRANSPORT").
-- V_SCM_VEHICLE_HALT_IN_OUT_FILLED (the dashboard's old source, not changed) plus:
--   VEHICLE_OF    'V2'               the vehicle number is in the V2 vehicle master (PULSE.SCM_VEHICLE_MASTER_RPT, all owner
--                                    V2 RETAIL LTD, or PULSE.HUB_MST_V2_VEHICLE)
--                 <transporter name> any other vehicle: its latest transporter in SAP gate exits (GOLD.SCM_HIRED_VEHICLE,
--                                    PULSE.V_WM_HUB_DISPATCH_VEHICLE, BRONZE.FAST_BI_AUDIT_VEHICLE_ONE_LINER)
--                 'TRANSPORT'        not V2 and no transporter found
--   TRANSPORTER   'V2 RETAIL' for V2 vehicles, else the transporter name (NULL when not known)
-- SAP keeps the transporter as vendor name + city run together and cut at 35 characters ("QS SUPPLY CHAIN SOLUTION LLPKOLKATA",
-- "...LLP,KOLKAT"). The text is matched to the SAP vendor master (SILVER.VW_SRM_VENDOR_MASTER: name + city starts with it) for the
-- clean vendor name. Only vendors with a numeric code are transporters; V2's own sites in that field (FRK-HUB DH27, PATNA-HUB DB03,
-- BASTI HU59, V2 RETAIL LTD ...) are skipped. Text with no vendor match: the part before the first comma.
-- Vehicle numbers are matched on letters and digits only (spaces / dashes ignored).
-- Dataset scm_store_geofence_in_out reads it (pulse/modules/scm_geofence_vehicle_of.py, at start-up). Run once in Snowflake (mis profile).
-- Undo: point the dataset back to V_SCM_VEHICLE_HALT_IN_OUT_FILLED, then DROP VIEW.
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT_OWNER COPY GRANTS
COMMENT = 'VEHICLE IN OUT (2 KM GEOFENCE) source: V_SCM_VEHICLE_HALT_IN_OUT_FILLED + VEHICLE_OF (V2 / transporter name / TRANSPORT) and TRANSPORTER.'
AS
WITH v2 AS (
  SELECT DISTINCT UPPER(REGEXP_REPLACE(VEHICLE_NO, '[^A-Za-z0-9]', '')) AS VN FROM V2RETAIL.PULSE.SCM_VEHICLE_MASTER_RPT
  WHERE VEHICLE_NO IS NOT NULL
  UNION
  SELECT DISTINCT UPPER(REGEXP_REPLACE(VEHICLE_NO, '[^A-Za-z0-9]', '')) FROM V2RETAIL.PULSE.HUB_MST_V2_VEHICLE
  WHERE VEHICLE_NO IS NOT NULL),
sap AS (   -- every vehicle / transporter text / date seen in SAP gate exits
  SELECT UPPER(REGEXP_REPLACE(VEHICLE_NO, '[^A-Za-z0-9]', '')) AS VN, UPPER(TRIM(TRANSPORTER)) AS T, TRY_TO_DATE(EXIT_DATE::VARCHAR) AS D
  FROM V2RETAIL.GOLD.SCM_HIRED_VEHICLE
  UNION ALL
  SELECT UPPER(REGEXP_REPLACE(VEHICLE_NO, '[^A-Za-z0-9]', '')), UPPER(TRIM(TRANSPORTER)), TRY_TO_DATE(GATE_EXIT_DATE::VARCHAR)
  FROM V2RETAIL.PULSE.V_WM_HUB_DISPATCH_VEHICLE
  UNION ALL
  SELECT UPPER(REGEXP_REPLACE(VEHICLE_NO, '[^A-Za-z0-9]', '')), UPPER(TRIM(TRANSPORTER_NAME)), TRY_TO_DATE(EXIT_DATE::VARCHAR)
  FROM V2RETAIL.BRONZE.FAST_BI_AUDIT_VEHICLE_ONE_LINER),
txt AS (SELECT DISTINCT T, REGEXP_REPLACE(T, '[^A-Z0-9]', '') AS TK FROM sap WHERE NULLIF(T, '') IS NOT NULL),
vend AS (
  SELECT DISTINCT VENDOR_CODE, UPPER(TRIM(VENDOR_NAME)) AS NM,
         REGEXP_REPLACE(UPPER(COALESCE(VENDOR_NAME, '') || COALESCE(VENDOR_CITY, '')), '[^A-Z0-9]', '') AS VK
  FROM V2RETAIL.SILVER.VW_SRM_VENDOR_MASTER WHERE VENDOR_NAME IS NOT NULL),
clean AS (   -- transporter text -> clean name; NULL for V2 sites / V2 RETAIL
  SELECT txt.T,
         CASE WHEN COUNT(DISTINCT vend.NM) = 1 THEN
                IFF(BOOLAND_AGG(TRY_TO_NUMBER(vend.VENDOR_CODE) IS NOT NULL), MAX(vend.NM), NULL)
              WHEN COUNT(DISTINCT vend.NM) = 0 AND txt.T NOT ILIKE 'V2 RETAIL%' THEN TRIM(SPLIT_PART(txt.T, ',', 1))
         END AS NAME
  FROM txt LEFT JOIN vend ON LENGTH(txt.TK) >= 8 AND STARTSWITH(vend.VK, txt.TK)
  GROUP BY txt.T),
tr AS (      -- each vehicle's latest transporter
  SELECT sap.VN, clean.NAME AS TRANSPORTER
  FROM sap JOIN clean ON clean.T = sap.T
  WHERE clean.NAME IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY sap.VN ORDER BY sap.D DESC NULLS LAST, clean.NAME) = 1)
SELECT h.*,
       CASE WHEN v2.VN IS NOT NULL THEN 'V2' ELSE COALESCE(tr.TRANSPORTER, 'TRANSPORT') END AS VEHICLE_OF,
       IFF(v2.VN IS NOT NULL, 'V2 RETAIL', tr.TRANSPORTER) AS TRANSPORTER
FROM V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT_FILLED h
LEFT JOIN v2 ON v2.VN = UPPER(REGEXP_REPLACE(h.VEHICLE_NO, '[^A-Za-z0-9]', ''))
LEFT JOIN tr ON tr.VN = UPPER(REGEXP_REPLACE(h.VEHICLE_NO, '[^A-Za-z0-9]', ''));
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT_OWNER TO ROLE PULSE_SVC_ROLE
