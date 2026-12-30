-- 23-Dec-2026 piyush: FLEET - Vehicle Online Paper Master (V2Pulse report a1497f6c-b646-403d-8c69-6162f645d478) now reads the
-- Vehicle Log app (transport.v2retail.net, Supabase evlog) instead of only the 06-Nov load of the SCM Excel.
--
-- Source: BRONZE.SCM_GPS_APP_RAW SRC = 'vehicles' / 'drivers' (SRM_OPS.SP_SCM_GPS_PULL('full'), 02:30 and 12:00 IST), plus the
-- Excel BRONZE.SCM_VEHICLE_PAPER_MASTER for the columns the app does not have (rent, avg km, physical papers, tools, NP AUTH).
--
-- ROW_TYPE = 'VEHICLE': one row per vehicle (Excel list + any ACTIVE app vehicle not in the Excel). Online paper dates
--   (fitness, PUCC, road tax, insurance, permit) = the app's date, else the Excel's. APP_STATUS = app ACTIVE / INACTIVE / NOT IN APP.
--   The first 57 columns are the old view's, same names and order.
-- ROW_TYPE = 'ALERT': the app's Compliance screen (AdminDashboard ?view=compliance), row for row: every ACTIVE app vehicle's
--   insurance / road tax / fitness / pollution date and every active driver's licence date with DAYS_LEFT < 30, where
--   DAYS_LEFT = expiry - today (IST). EXPIRED < 0, URGENT 0-15, WARNING (the app's SOON) 16-29. Vehicle flags F_* = 0 on these rows.
--   Status words chosen so they sort in the app's order (EXPIRED, URGENT, WARNING).
-- 28-Dec-2026: the app's Compliance screen got Permit and National Permit (evlog.vehicles permit_expiry_date and the new
--   national_permit_no / national_permit_expiry_date, exported by public.scm_gps_export 'vehicles'): ALERT rows of paper PERMIT and
--   NATIONAL PERMIT, same rules. Vehicle rows: ON_NP_AUTH = the app's national permit date, else the Excel's NP AUTH. No new
--   columns (the report's A_PER / A_NP come from PAPER in 04_*.sql), so the daily SP and table are unchanged.
create or replace view V2RETAIL.PULSE.V_SCM_VEHICLE_PAPER_MASTER copy grants
comment = 'V2Pulse SCM > LOG-OPS > FLEET MANAGEMENT: FLEET - Vehicle Online Paper Master (live view; the report reads the daily snapshot GOLD.SCM_VEHICLE_PAPER_DAILY built from it). 23-Dec-2026: online paper dates from the Vehicle Log app (BRONZE.SCM_GPS_APP_RAW vehicles, pulled 02:30 / 12:00 IST), Excel BRONZE.SCM_VEHICLE_PAPER_MASTER for rent / avg / physical papers / tools / NP AUTH. ROW_TYPE VEHICLE = one row per vehicle (APP_STATUS ACTIVE / INACTIVE / NOT IN APP); ROW_TYPE ALERT = the app Compliance screen rows (active vehicles insurance / road tax / fitness / pollution / permit / national permit + active drivers licence, DAYS_LEFT < 30: EXPIRED < 0, URGENT 0-15, WARNING 16-29). 28-Dec-2026: + PERMIT / NATIONAL PERMIT alerts, ON_NP_AUTH from the app national permit date first.'
as
WITH td AS (SELECT CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS T),
av AS (
  SELECT REGEXP_REPLACE(UPPER(ROW_DATA:registration_no::STRING), '[^A-Z0-9]', '') VNO, ROW_DATA R, LOADED_AT APP_LOADED_AT
  FROM V2RETAIL.BRONZE.SCM_GPS_APP_RAW WHERE SRC = 'vehicles' AND ROW_DATA:registration_no::STRING IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY VNO ORDER BY IFF(ROW_DATA:status::STRING = 'ACTIVE', 0, 1), ROW_DATA:updated_at::STRING DESC) = 1),
dr AS (
  SELECT ROW_DATA R FROM V2RETAIL.BRONZE.SCM_GPS_APP_RAW WHERE SRC = 'drivers'),
ex AS (
  SELECT p.*, REGEXP_REPLACE(UPPER(p.VEHICLE_NO), '[^A-Z0-9]', '') VNO FROM V2RETAIL.BRONZE.SCM_VEHICLE_PAPER_MASTER p),
b AS (
  SELECT ex.S_NO, ex.VEHICLE_STATION, NVL(ex.VEHICLE_NO, a.R:registration_no::STRING) VEHICLE_NO,
         NVL(ex.SIZE, a.R:size_of_vehicle::STRING) SIZE, ex.TANK_SIZE, ex.VEH_AVG_KM, ex.VEH_UREA_AVG_KM, ex.MONTHLY_RENT, ex.PER_DAY_RENT,
         NVL(ex.VEHICLE_OWNER, a.R:owner_name::STRING) VEHICLE_OWNER, NVL(ex.CHASIS_NUMBER, a.R:chassis_no::STRING) CHASIS_NUMBER,
         NVL(ex.ENGINE_NUMBER, a.R:engine_no::STRING) ENGINE_NUMBER, NVL(ex.MODEL_NO, a.R:model::STRING) MODEL_NO,
         NVL(ex.FUEL, a.R:fuel_type::STRING) FUEL, NVL(ex.MODEL_YEAR, a.R:year::STRING) MODEL_YEAR, ex.REGN_START_DATE, ex.REGN_END_DATE,
         ex.ON_FITNESS X_FIT, ex.ON_PUCC X_PUCC, ex.ON_ROAD_TAX X_TAX, ex.ON_INSURANCE X_INS, ex.ON_PERMIT X_PER, ex.ON_NP_AUTH,
         ex.PH_RC_STATUS, ex.PH_PUCC, ex.PH_ROAD_TAX, ex.PH_INSURANCE, ex.PH_PERMIT, ex.PH_NP_PERMIT, ex.PH_HSRP, ex.PH_REFLECTOR,
         ex.TL_STPNY, ex.TL_JACK, ex.TL_ROD, ex.TL_SEAL_CUTTER, ex.TL_TOOL_KIT, ex.LOADED_AT,
         NVL(ex.VNO, a.VNO) VNO, IFF(a.VNO IS NULL, 'NOT IN APP', NVL(a.R:status::STRING, 'NOT IN APP')) APP_STATUS, a.APP_LOADED_AT,
         NVL(a.R:fitness_receipt_expiry_date::DATE, TRY_TO_DATE(ex.ON_FITNESS)) D_FIT,
         NVL(a.R:pollution_certificate_expiry_date::DATE, TRY_TO_DATE(ex.ON_PUCC)) D_PUCC,
         NVL(a.R:road_tax_expiry_date::DATE, TRY_TO_DATE(ex.ON_ROAD_TAX)) D_TAX,
         NVL(a.R:insurance_expiry_date::DATE, TRY_TO_DATE(ex.ON_INSURANCE)) D_INS,
         NVL(a.R:permit_expiry_date::DATE, TRY_TO_DATE(ex.ON_PERMIT)) D_PER,
         NVL(a.R:national_permit_expiry_date::DATE, TRY_TO_DATE(ex.ON_NP_AUTH)) D_NP
  FROM ex FULL JOIN (SELECT * FROM av WHERE R:status::STRING = 'ACTIVE' OR VNO IN (SELECT VNO FROM ex)) a ON a.VNO = ex.VNO),
d AS (SELECT b.*, td.T FROM b CROSS JOIN td),
s AS (
  SELECT d.*,
    ARRAY_CONSTRUCT_COMPACT(IFF(D_FIT < T, 'FITNESS ' || TO_CHAR(D_FIT, 'DD-MM-YYYY'), NULL), IFF(D_PUCC < T, 'PUCC ' || TO_CHAR(D_PUCC, 'DD-MM-YYYY'), NULL),
                            IFF(D_TAX < T, 'ROAD TAX ' || TO_CHAR(D_TAX, 'DD-MM-YYYY'), NULL), IFF(D_INS < T, 'INSURANCE ' || TO_CHAR(D_INS, 'DD-MM-YYYY'), NULL),
                            IFF(D_PER < T, 'PERMIT ' || TO_CHAR(D_PER, 'DD-MM-YYYY'), NULL), IFF(D_NP < T, 'NP AUTH ' || TO_CHAR(D_NP, 'DD-MM-YYYY'), NULL)) EXP_A,
    ARRAY_CONSTRUCT_COMPACT(IFF(D_FIT BETWEEN T AND T + 30, 'FITNESS ' || TO_CHAR(D_FIT, 'DD-MM-YYYY'), NULL), IFF(D_PUCC BETWEEN T AND T + 30, 'PUCC ' || TO_CHAR(D_PUCC, 'DD-MM-YYYY'), NULL),
                            IFF(D_TAX BETWEEN T AND T + 30, 'ROAD TAX ' || TO_CHAR(D_TAX, 'DD-MM-YYYY'), NULL), IFF(D_INS BETWEEN T AND T + 30, 'INSURANCE ' || TO_CHAR(D_INS, 'DD-MM-YYYY'), NULL),
                            IFF(D_PER BETWEEN T AND T + 30, 'PERMIT ' || TO_CHAR(D_PER, 'DD-MM-YYYY'), NULL), IFF(D_NP BETWEEN T AND T + 30, 'NP AUTH ' || TO_CHAR(D_NP, 'DD-MM-YYYY'), NULL)) DUE_A,
    LEAST(NVL(D_FIT, '9999-12-31'), NVL(D_PUCC, '9999-12-31'), NVL(D_TAX, '9999-12-31'), NVL(D_INS, '9999-12-31'), NVL(D_PER, '9999-12-31'), NVL(D_NP, '9999-12-31')) NXT,
    ARRAY_CONSTRUCT_COMPACT(IFF(PH_RC_STATUS NOT IN ('CARD RC', 'NA'), 'RC ' || PH_RC_STATUS, NULL), IFF(PH_PUCC NOT IN ('OK', 'NA', 'NOT REQ'), 'PUCC ' || PH_PUCC, NULL),
                            IFF(PH_ROAD_TAX NOT IN ('OK', 'NA'), 'ROAD TAX ' || PH_ROAD_TAX, NULL), IFF(PH_INSURANCE NOT IN ('OK', 'NA'), 'INSURANCE ' || PH_INSURANCE, NULL),
                            IFF(PH_PERMIT NOT IN ('OK', 'NA', '_'), 'PERMIT ' || PH_PERMIT, NULL), IFF(PH_NP_PERMIT NOT IN ('OK', 'NA', '_'), 'NP PERMIT ' || PH_NP_PERMIT, NULL),
                            IFF(PH_HSRP NOT IN ('OK', 'NA'), 'HSRP ' || PH_HSRP, NULL)) PH_A,
    IFF(PH_RC_STATUS IS NULL AND PH_INSURANCE IS NULL, 1, 0) PH_BLANK,
    IFF(TL_STPNY IS NULL OR TL_JACK IS NULL OR TL_ROD IS NULL OR TL_TOOL_KIT IS NULL, 1, 0) TL_BLANK
  FROM d),
g AS (SELECT REPLACE(UPPER(VEH_NO), ' ', '') VNO, MAX(GPS_STATUS) GPS_STATUS, MAX(GPS_AT) GPS_AT, MAX(TRIP_STATUS) TRIP_STATUS, MAX(CURR_LOC) CURR_LOC
      FROM V2RETAIL.GOLD.SCM_VEHICLE_CURRENT_STATUS GROUP BY 1),
o AS (
  SELECT s.*, g.GPS_STATUS G_STATUS, g.GPS_AT G_AT, g.TRIP_STATUS G_TRIP, g.CURR_LOC G_LOC,
         CASE WHEN ARRAY_SIZE(EXP_A) > 0 THEN 'EXPIRED' WHEN ARRAY_SIZE(DUE_A) > 0 THEN 'DUE <= 30 DAYS' ELSE 'VALID' END ONLINE_ST,
         CASE WHEN PH_BLANK = 1 THEN 'NOT FILLED' WHEN ARRAY_SIZE(PH_A) > 0 THEN ARRAY_TO_STRING(PH_A, ', ') ELSE 'OK' END PHYS_ST
  FROM s LEFT JOIN g ON g.VNO = s.VNO),
-- the app's Compliance screen: active vehicles (app dates only) + active drivers
drv_by_veh AS (
  SELECT R:assigned_vehicle_id::STRING VID, LISTAGG(DISTINCT R:name::STRING, ', ') WITHIN GROUP (ORDER BY R:name::STRING) DRIVER_NAME
  FROM dr WHERE R:is_active::BOOLEAN AND R:assigned_vehicle_id::STRING IS NOT NULL GROUP BY 1),
-- 23-Dec-2026: a driver the app has not assigned to a vehicle gets the fleet vehicle of his latest SAP gate exit (BRONZE.ZGEHD,
-- driver name DRNAM / DRNAM1 = the app's name, last 12 months, only vehicles of this fleet list). The station is that vehicle's.
sg AS (
  SELECT g.NM, g.VNO FROM (
    SELECT REGEXP_REPLACE(UPPER(TRIM(DRNAM)), '\\s+', ' ') NM, REGEXP_REPLACE(UPPER(LRNO), '[^A-Z0-9]', '') VNO, EXDATE, EXTIME
    FROM V2RETAIL.BRONZE.ZGEHD WHERE NULLIF(TRIM(DRNAM), '') IS NOT NULL
    UNION ALL
    SELECT REGEXP_REPLACE(UPPER(TRIM(DRNAM1)), '\\s+', ' '), REGEXP_REPLACE(UPPER(LRNO), '[^A-Z0-9]', ''), EXDATE, EXTIME
    FROM V2RETAIL.BRONZE.ZGEHD WHERE NULLIF(TRIM(DRNAM1), '') IS NOT NULL) g
  JOIN (SELECT DISTINCT VNO FROM b) f ON f.VNO = g.VNO
  WHERE g.EXDATE >= TO_CHAR(DATEADD(month, -12, CURRENT_DATE()), 'YYYYMMDD')
  QUALIFY ROW_NUMBER() OVER (PARTITION BY g.NM ORDER BY g.EXDATE DESC, g.EXTIME DESC) = 1),
va AS (
  SELECT a.VNO, a.R, a.R:registration_no::STRING VEHICLE_NO, NVL(db.DRIVER_NAME, 'UNASSIGNED') DRIVER_NAME
  FROM av a LEFT JOIN drv_by_veh db ON db.VID = a.R:id::STRING
  WHERE a.R:status::STRING = 'ACTIVE'),
ap AS (
  SELECT VNO, VEHICLE_NO, DRIVER_NAME, 'INSURANCE' PAPER, R:insurance_policy_no::STRING DOC_NO, R:insurance_expiry_date::DATE EXP_DATE FROM va
  UNION ALL SELECT VNO, VEHICLE_NO, DRIVER_NAME, 'ROAD TAX', R:road_tax_no::STRING, R:road_tax_expiry_date::DATE FROM va
  UNION ALL SELECT VNO, VEHICLE_NO, DRIVER_NAME, 'FITNESS TEST', R:fitness_receipt_no::STRING, R:fitness_receipt_expiry_date::DATE FROM va
  UNION ALL SELECT VNO, VEHICLE_NO, DRIVER_NAME, 'POLLUTION CERT.', R:pollution_certificate_no::STRING, R:pollution_certificate_expiry_date::DATE FROM va
  UNION ALL SELECT VNO, VEHICLE_NO, DRIVER_NAME, 'PERMIT', R:permit_no::STRING, R:permit_expiry_date::DATE FROM va
  UNION ALL SELECT VNO, VEHICLE_NO, DRIVER_NAME, 'NATIONAL PERMIT', R:national_permit_no::STRING, R:national_permit_expiry_date::DATE FROM va
  UNION ALL
  SELECT NVL(av2.VNO, sg.VNO), NVL(av2.R:registration_no::STRING, sg.VNO), d.R:name::STRING, 'DRIVER LICENSE', d.R:license_no::STRING,
         d.R:license_expiry_date::DATE
  FROM dr d LEFT JOIN av av2 ON av2.R:id::STRING = d.R:assigned_vehicle_id::STRING
  LEFT JOIN sg ON sg.NM = REGEXP_REPLACE(UPPER(TRIM(d.R:name::STRING)), '\\s+', ' ')
  WHERE d.R:is_active::BOOLEAN AND d.R:license_expiry_date::DATE IS NOT NULL),
al AS (
  SELECT ap.*, DATEDIFF(day, td.T, ap.EXP_DATE) DAYS_LEFT, td.T,
         CASE WHEN DATEDIFF(day, td.T, ap.EXP_DATE) < 0 THEN 'EXPIRED' WHEN DATEDIFF(day, td.T, ap.EXP_DATE) <= 15 THEN 'URGENT 0-15 D'
              ELSE 'WARNING 16-29 D' END ALERT_STATUS
  FROM ap CROSS JOIN td
  WHERE ap.EXP_DATE IS NOT NULL AND DATEDIFF(day, td.T, ap.EXP_DATE) < 30)
SELECT TRY_TO_NUMBER(S_NO) S_NO, VEHICLE_STATION, VEHICLE_NO, SIZE, TANK_SIZE, VEH_AVG_KM, VEH_UREA_AVG_KM,
       TRY_TO_NUMBER(MONTHLY_RENT) MONTHLY_RENT, ROUND(TRY_TO_NUMBER(PER_DAY_RENT, 18, 4), 2) PER_DAY_RENT, VEHICLE_OWNER, CHASIS_NUMBER, ENGINE_NUMBER, MODEL_NO, FUEL, MODEL_YEAR,
       NVL(TO_CHAR(TRY_TO_DATE(REGN_START_DATE), 'DD-MM-YYYY'), REGN_START_DATE) REGN_START_DATE, NVL(TO_CHAR(TRY_TO_DATE(REGN_END_DATE), 'DD-MM-YYYY'), REGN_END_DATE) REGN_END_DATE,
       NVL(TO_CHAR(D_FIT, 'DD-MM-YYYY'), X_FIT) ON_FITNESS, NVL(TO_CHAR(D_PUCC, 'DD-MM-YYYY'), X_PUCC) ON_PUCC, NVL(TO_CHAR(D_TAX, 'DD-MM-YYYY'), X_TAX) ON_ROAD_TAX,
       NVL(TO_CHAR(D_INS, 'DD-MM-YYYY'), X_INS) ON_INSURANCE, NVL(TO_CHAR(D_PER, 'DD-MM-YYYY'), X_PER) ON_PERMIT, NVL(TO_CHAR(D_NP, 'DD-MM-YYYY'), ON_NP_AUTH) ON_NP_AUTH,
       PH_RC_STATUS, PH_PUCC, PH_ROAD_TAX, PH_INSURANCE, PH_PERMIT, PH_NP_PERMIT, PH_HSRP, PH_REFLECTOR,
       TL_STPNY, TL_JACK, TL_ROD, TL_SEAL_CUTTER, TL_TOOL_KIT,
       ONLINE_ST ONLINE_PAPER_STATUS, NULLIF(ARRAY_TO_STRING(EXP_A, ', '), '') EXPIRED_PAPERS, NULLIF(ARRAY_TO_STRING(DUE_A, ', '), '') DUE_IN_30_DAYS,
       IFF(NXT = '9999-12-31', NULL, NXT) NEXT_EXPIRY_DATE, IFF(NXT = '9999-12-31', NULL, DATEDIFF(day, T, NXT)) DAYS_TO_NEXT_EXPIRY,
       PHYS_ST PHYSICAL_PAPER_STATUS, IFF(TL_BLANK = 1, 'NOT FILLED', 'OK') TOOL_STATUS,
       NVL(G_STATUS, 'NO GPS IN 24H') GPS_STATUS, G_AT LAST_GPS_AT, G_TRIP TRIP_STATUS, G_LOC CURRENT_LOCATION,
       1 F_VEH, IFF(ONLINE_ST = 'VALID', 1, 0) F_VALID, IFF(ONLINE_ST = 'DUE <= 30 DAYS', 1, 0) F_DUE30, IFF(ONLINE_ST = 'EXPIRED', 1, 0) F_EXPIRED,
       IFF(PHYS_ST NOT IN ('OK'), 1, 0) F_PHYS_ISSUE, TL_BLANK F_TOOL_NOT_FILLED, IFF(G_STATUS IS NULL, 0, 1) F_GPS,
       T AS_OF_DATE, LOADED_AT MASTER_LOADED_AT,
       -- 23-Dec-2026 columns
       'VEHICLE' ROW_TYPE, APP_STATUS, NULL::VARCHAR PAPER, NULL::VARCHAR ALERT_STATUS, NULL::VARCHAR ALERT_BOX, NULL::VARCHAR DRIVER_NAME,
       NULL::VARCHAR DOC_NO, NULL::DATE EXPIRY_DATE, NULL::NUMBER DAYS_LEFT,
       0 A_ALL, 0 A_EXP, 0 A_URG, 0 A_WARN, 0 A_INS, 0 A_TAX, 0 A_FIT, 0 A_PUC, 0 A_DL, APP_LOADED_AT
FROM o
UNION ALL
SELECT NULL, x.VEHICLE_STATION, al.VEHICLE_NO, x.SIZE, NULL, NULL, NULL,
       NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
       NULL, NULL,
       NULL, NULL, NULL, NULL, NULL, NULL,
       NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
       NULL, NULL, NULL, NULL, NULL,
       NULL, NULL, NULL, NULL, NULL,
       NULL, NULL,
       NULL, NULL, NULL, NULL,
       0, 0, 0, 0, 0, 0, 0,
       al.T, NULL,
       'ALERT', IFF(al.PAPER = 'DRIVER LICENSE', 'ACTIVE DRIVER', 'ACTIVE'), al.PAPER, al.ALERT_STATUS, al.PAPER || ' - ' || al.ALERT_STATUS,
       al.DRIVER_NAME, al.DOC_NO, al.EXP_DATE, al.DAYS_LEFT,
       1, IFF(al.ALERT_STATUS = 'EXPIRED', 1, 0), IFF(al.ALERT_STATUS = 'URGENT 0-15 D', 1, 0), IFF(al.ALERT_STATUS = 'WARNING 16-29 D', 1, 0),
       IFF(al.PAPER = 'INSURANCE', 1, 0), IFF(al.PAPER = 'ROAD TAX', 1, 0), IFF(al.PAPER = 'FITNESS TEST', 1, 0),
       IFF(al.PAPER = 'POLLUTION CERT.', 1, 0), IFF(al.PAPER = 'DRIVER LICENSE', 1, 0), NULL
FROM al LEFT JOIN (SELECT VNO, ANY_VALUE(VEHICLE_STATION) VEHICLE_STATION, ANY_VALUE(SIZE) SIZE FROM b GROUP BY 1) x ON x.VNO = al.VNO;
