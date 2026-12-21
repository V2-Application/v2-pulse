-- RDC GATE EXIT DETAILS Dashboard > DISPATCH PENDING / DISPATCH DONE pages (21-Dec-2026, V64150: "PENDING & DONE sheet format table
-- will be added to RDC GATE EXIT DETAILS Dashboard" - the Logistics Excel 01-DC DISPATCH IN TRANSIT DONE & PEND REPORT's two sheets,
-- with the dashboard's SAP data). V_WM_RDC_GATE_EXIT_DETAIL (rdc_gate_exit_pulse_views.sql, not changed) + the sheets' extra columns:
--   BGT_INT_DAYS       budgeted transit days RDC -> receiving site: BRONZE.SCM_RDC_HUB_TAT; 0 for the hub on the RDC's own campus
--                      (DH24 -> DH27 FRK-HUB, DW01 -> DW02 KOLKATA-HUB, DK04 -> DK05 BANGALORE-HUB); no TAT -> NULL ("NO BUDGET TAT")
--   BGT_DEL_DATE       gate exit date + BGT_INT_DAYS
--   OVER_AGING_DAYS    pending: today (IST) - BGT_DEL_DATE; done: gate entry date at the receiver - BGT_DEL_DATE (negative = early)
--   AGING_BUCKET       WITHIN BGT / 1-2 DAYS OVER / 3-5 DAYS OVER / 5+ DAYS OVER / NO BUDGET TAT;  OVERAGED_EXIT_NO the exit when over
--   SITE_STATUS        HUB / RDC / HO / STORE (the sheet's SITE-STATUS)
--   ST_KEY             the final store (hub invoices are split per store), else the receiving site: TTL NO OF ST counts it
--   VEH_SIZE           PULSE.SCM_VEHICLE_MASTER_RPT (the ALL VEHICLE MASTER REPORT), else BRONZE.SCM_VEHICLE_MASTER
--   DRIVER_MOBILE      BRONZE.SCM_DRIVER_MASTER by the driver's name, only where that name has one mobile
--   INV_GRC_NOS / INV_LAST_GRC_DATE   the hub's GRC number(s) ("first - last (n GRCs)") / last GRC date for the whole invoice (GOLD.RDC_INV_HUB_GRC_HU), so
--                      the sheet's one row per gate exit is not split per store as HUB_GRC_NOS would
-- The dashboard's dataset wm_rdc_gate_exit reads this view (pulse/modules/rdc_gate_exit_pend_done.py, at start-up). Run once:
--   Snowflake (mis profile): this file. Undo: point the dataset back to V_WM_RDC_GATE_EXIT_DETAIL, then DROP VIEW.
CREATE OR REPLACE VIEW V2RETAIL.PULSE.V_WM_RDC_GATE_EXIT_PEND_DONE COPY GRANTS
COMMENT = 'RDC GATE EXIT DETAILS (V2Pulse) + the DC DISPATCH IN TRANSIT DONE & PEND sheet columns: budget transit days / delivery date, over aging, site status, vehicle size, driver mobile.'
AS
WITH tat AS (SELECT RDC_CD, HUB_CODE, MAX(TAT_DAYS) AS TAT_DAYS FROM V2RETAIL.BRONZE.SCM_RDC_HUB_TAT GROUP BY 1, 2),
veh AS (SELECT VNO, SZ FROM (
          SELECT REPLACE(UPPER(VEHICLE_NO), ' ', '') AS VNO, NULLIF(TRIM(SIZE), '') AS SZ, 1 AS PR FROM V2RETAIL.PULSE.SCM_VEHICLE_MASTER_RPT
          UNION ALL
          SELECT REPLACE(UPPER(VEHICLE_NO), ' ', ''), NULLIF(TRIM(VEHICLE_SIZE), ''), 2 FROM V2RETAIL.BRONZE.SCM_VEHICLE_MASTER)
        WHERE VNO IS NOT NULL AND SZ IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (PARTITION BY VNO ORDER BY PR) = 1),
drv AS (SELECT UPPER(TRIM(EMP_NAME)) AS NM, MAX(MOBILE) AS MOB FROM V2RETAIL.BRONZE.SCM_DRIVER_MASTER
        WHERE NULLIF(TRIM(MOBILE), '') IS NOT NULL GROUP BY 1 HAVING COUNT(DISTINCT MOBILE) = 1),
grc AS (SELECT INVOICE_NO,   -- a hub invoice has a GRC per store / HU lot: the number, or "first - last (n GRCs)"
               IFF(COUNT(DISTINCT GRC_NO) = 1, MIN(GRC_NO),
                   MIN(GRC_NO) || ' - ' || MAX(GRC_NO) || ' (' || COUNT(DISTINCT GRC_NO) || ' GRCs)') AS INV_GRC_NOS,
               TO_VARCHAR(MAX(GRC_DATE), 'YYYY-MM-DD') AS INV_LAST_GRC_DATE
        FROM V2RETAIL.GOLD.RDC_INV_HUB_GRC_HU WHERE GRC_NO IS NOT NULL GROUP BY 1),
b AS (
  SELECT d.*, g.INV_GRC_NOS, g.INV_LAST_GRC_DATE,
         CASE WHEN (d.RDC_CODE, d.RECEIVING_SITE) IN (('DH24', 'DH27'), ('DW01', 'DW02'), ('DK04', 'DK05')) THEN 0
              ELSE t.TAT_DAYS END AS BGT_INT_DAYS,
         CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE AS TODAY_IST,
         v.SZ AS VEH_SIZE, m.MOB AS DRIVER_MOBILE
  FROM V2RETAIL.PULSE.V_WM_RDC_GATE_EXIT_DETAIL d
  LEFT JOIN tat t ON t.RDC_CD = d.RDC_CODE AND t.HUB_CODE = d.RECEIVING_SITE
  LEFT JOIN veh v ON v.VNO = REPLACE(UPPER(d.VEHICLE_NO), ' ', '')
  LEFT JOIN drv m ON m.NM = UPPER(TRIM(d.DRIVER_NAME))
  LEFT JOIN grc g ON g.INVOICE_NO = d.INVOICE_NO AND d.RECEIVER_TYPE = 'HUB'),
c AS (
  SELECT b.*, DATEADD(DAY, BGT_INT_DAYS, EXIT_DATE_D) AS BGT_DEL_D,
         IFF(ENTRY_STATUS = 'PENDING', DATEDIFF(DAY, DATEADD(DAY, BGT_INT_DAYS, EXIT_DATE_D), TODAY_IST),
             DATEDIFF(DAY, DATEADD(DAY, BGT_INT_DAYS, EXIT_DATE_D), TRY_TO_DATE(ENTRY_DATE))) AS OVER_AGING_DAYS
  FROM b)
SELECT c.* EXCLUDE (TODAY_IST, BGT_DEL_D),
       TO_VARCHAR(BGT_DEL_D, 'YYYY-MM-DD') AS BGT_DEL_DATE,
       CASE WHEN BGT_INT_DAYS IS NULL THEN 'NO BUDGET TAT' WHEN OVER_AGING_DAYS <= 0 THEN 'WITHIN BGT'
            WHEN OVER_AGING_DAYS <= 2 THEN '1-2 DAYS OVER' WHEN OVER_AGING_DAYS <= 5 THEN '3-5 DAYS OVER' ELSE '5+ DAYS OVER' END AS AGING_BUCKET,
       IFF(OVER_AGING_DAYS > 0, GATE_EXIT_NO, NULL) AS OVERAGED_EXIT_NO,
       CASE WHEN RECEIVING_SITE IN ('DH24', 'DW01', 'DK04', 'DH26', 'DH30') THEN 'RDC' WHEN RECEIVER_TYPE = 'HUB' THEN 'HUB'
            WHEN RECEIVING_SITE LIKE 'RH%' THEN 'HO' WHEN NULLIF(RECEIVING_SITE, '') IS NULL THEN 'OTHER' ELSE 'STORE' END AS SITE_STATUS,
       COALESCE(NULLIF(STORE, ''), NULLIF(RECEIVING_SITE, '')) AS ST_KEY
FROM c;
GRANT SELECT ON VIEW V2RETAIL.PULSE.V_WM_RDC_GATE_EXIT_PEND_DONE TO ROLE PULSE_SVC_ROLE
