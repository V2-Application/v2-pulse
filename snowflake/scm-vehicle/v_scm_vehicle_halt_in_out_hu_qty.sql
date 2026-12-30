-- VEHICLE IN OUT - STORE / HUB / DC (2 KM GEOFENCE), HUB tab: HU QTY (30-Dec-2026, V64150: "add the hu qty column"). NOT RUN YET.
-- V_SCM_VEHICLE_HALT_IN_OUT_OWNER_LIVE as it was live on 30-Dec-2026 plus one column at the end:
--   HU_QTY  HUs the truck brought to that hub = packages (LIKP.ANZPK) of the deliveries billed on its SAP gate exits (ZGEHD CHNO .. CHNO5 ->
--           VBRP.VGBEL -> LIKP) to the hub, from DCs, other hubs and stores (returns). Hub rows only.
--           SAP ONLY row = its own gate exit. GPS halt = the gate exits to this hub in the 7 days before the arrival, each counted once, at
--           the truck's first halt there after it (a later halt of the same trip is blank). Blank also when SAP has no package count.
-- Checked 30-Dec-2026, gate exits from 09-Nov: same as the HU count of SCM_VEHICLE_GATE_PASS_HIST on 1,764 of 1,765 DC exits and of
-- GOLD.HUB_DISPATCH_HU on 527 of 533 hub exits. VEKP is not used: it holds only part of the store-return HUs.
-- V_SCM_VEHICLE_HALT_IN_OUT_OWNER (what the dataset reads) is the pre-built copy of this view. ORDER: check the live DDL is still the one
-- below -> run this -> CALL the refresh -> check that V_SCM_VEHICLE_HALT_IN_OUT_OWNER has HU_QTY -> deploy (scm_geofence_hu_qty.py adds the
-- column to the report, and only once HU_QTY is there). Undo: the same view without HU_QTY.
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT_OWNER_LIVE COPY GRANTS
COMMENT = 'LIVE logic of dataset scm_store_geofence_in_out (VEHICLE IN OUT 2 KM GEOFENCE) (was V_SCM_VEHICLE_HALT_IN_OUT_OWNER until 21-12-2026). V_SCM_VEHICLE_HALT_IN_OUT_OWNER reads the pre-built copy SCM_VEHICLE_HALT_IN_OUT_OWNER_MAT, rebuilt from this view by task T_PULSE_MAT_REFRESH (every 15 min) when a source changes. Change the logic HERE; to see it at once: CALL V2RETAIL.PULSE.SP_PULSE_MAT_REFRESH(''V_SCM_VEHICLE_HALT_IN_OUT_OWNER'', true). Earlier notes: VEHICLE IN OUT (2 KM GEOFENCE) source: V_SCM_VEHICLE_HALT_IN_OUT_FILLED + VEHICLE_OF (V2 / transporter name / TRANSPORT) and TRANSPORTER. 30-12-2026: + HU_QTY (hub rows).'
AS
WITH live0 AS (   -- the view as it was on 30-Dec-2026, unchanged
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
LEFT JOIN tr ON tr.VN = UPPER(REGEXP_REPLACE(h.VEHICLE_NO, '[^A-Za-z0-9]', ''))
),
fx AS (   -- SAP vehicle-number typos -> the GPS vehicle (same list as V_SCM_VEHICLE_HALT_IN_OUT)
  SELECT SAP_KEY, MAX(GPS_KEY) AS GPS_KEY FROM V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX GROUP BY 1),
z AS (         -- SAP gate exits (YWM_GENR) to a hub / DC, latest version of each document
  SELECT DOCNO2, UPPER(TRIM(SCODE)) AS SCODE, LRNO,
         COALESCE(TRY_TO_TIMESTAMP_NTZ(EXDATE || LPAD(EXTIME, 6, '0'), 'YYYYMMDDHH24MISS'), TRY_TO_DATE(EXDATE, 'YYYYMMDD')::TIMESTAMP_NTZ) AS TS,
         ARRAY_CONSTRUCT_COMPACT(NULLIF(TRIM(CHNO), ''), NULLIF(TRIM(CHNO1), ''), NULLIF(TRIM(CHNO2), ''), NULLIF(TRIM(CHNO3), ''),
                                 NULLIF(TRIM(CHNO4), ''), NULLIF(TRIM(CHNO5), '')) AS BILLS
  FROM V2RETAIL.BRONZE.ZGEHD
  WHERE EXDATE >= '20261101' AND UPPER(TRIM(SCODE)) LIKE 'D%' AND UPPER(TRIM(PCODE)) <> UPPER(TRIM(SCODE)) AND NULLIF(TRIM(LRNO), '') IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY DOCNO2, UPPER(TRIM(SCODE)) ORDER BY EXTRACT_DATE DESC) = 1),
zb AS (SELECT DISTINCT z.DOCNO2, z.SCODE, LTRIM(f.VALUE::VARCHAR, '0') AS BILL FROM z, LATERAL FLATTEN(z.BILLS) f),
dl AS (        -- invoice -> its deliveries
  SELECT DISTINCT zb.DOCNO2, zb.SCODE, LTRIM(b.VGBEL, '0') AS DLV
  FROM zb JOIN V2RETAIL.BRONZE.VBRP b ON b.VBELN = zb.BILL WHERE b.ERDAT::VARCHAR >= '2026'),
lk AS (        -- delivery -> HUs (packages)
  SELECT LTRIM(VBELN, '0') AS DLV, MAX(TRY_TO_NUMBER(TRIM(ANZPK))) AS HU FROM V2RETAIL.BRONZE.LIKP WHERE ERDAT::VARCHAR >= '20260901' GROUP BY 1),
p AS (         -- HUs of each gate exit
  SELECT z.DOCNO2, z.SCODE, MAX(z.TS) AS TS, NULLIF(SUM(lk.HU), 0) AS HU,
         MAX(COALESCE(fx.GPS_KEY, REGEXP_REPLACE(REGEXP_REPLACE(UPPER(z.LRNO), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3'))) AS VKEY
  FROM z JOIN dl ON dl.DOCNO2 = z.DOCNO2 AND dl.SCODE = z.SCODE JOIN lk ON lk.DLV = dl.DLV
  LEFT JOIN fx ON fx.SAP_KEY = REGEXP_REPLACE(REGEXP_REPLACE(UPPER(z.LRNO), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')
  GROUP BY 1, 2),
h AS (SELECT o.*, REGEXP_REPLACE(REGEXP_REPLACE(UPPER(o.VEHICLE_NO), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') AS VKEY_
      FROM live0 o),
sap AS (       -- a row that IS a SAP gate exit: its own document
  SELECT 1000000000000 + MOD(ABS(HASH(DOCNO2, SCODE)), 1000000000000) AS HALT_ID, SUM(HU) AS HU FROM p GROUP BY 1),
gps AS (       -- a GPS halt: every gate exit to this hub since the truck was last here (7 days at most), each counted at its first halt only
  SELECT HALT_ID, SUM(HU) AS HU FROM (
    SELECT h.HALT_ID, p.HU FROM p JOIN h ON h.VKEY_ = p.VKEY AND h.LOCATION_CODE = p.SCODE AND h.SAP_MATCH NOT LIKE 'SAP ONLY%'
       AND h.LOCATION_TYPE = 'HUB' AND h.IN_AT_IST >= p.TS AND h.IN_AT_IST <= DATEADD(DAY, 7, p.TS)
    QUALIFY ROW_NUMBER() OVER (PARTITION BY p.DOCNO2, p.SCODE ORDER BY h.IN_AT_IST, h.HALT_ID, h.POINT_NO) = 1) GROUP BY 1)
SELECT h.* EXCLUDE (VKEY_), IFF(h.LOCATION_TYPE = 'HUB' AND COALESCE(h.POINT_NO, 1) = 1, COALESCE(sap.HU, gps.HU), NULL) AS HU_QTY
FROM h LEFT JOIN sap ON sap.HALT_ID = h.HALT_ID LEFT JOIN gps ON gps.HALT_ID = h.HALT_ID;
CALL V2RETAIL.PULSE.SP_PULSE_MAT_REFRESH('V_SCM_VEHICLE_HALT_IN_OUT_OWNER', true);
