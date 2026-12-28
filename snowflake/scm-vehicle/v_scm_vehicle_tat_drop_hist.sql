-- VEHICLE TAT date-wise: SILVER.V_SCM_VEHICLE_TAT_DROP (trip x drop: GPS departure, geofence / SAP arrival) unchanged, but on the gate exit HISTORY
-- (PULSE.SCM_VEHICLE_GATE_PASS_HIST) instead of GOLD.RDC_GATE_EXIT_DETAIL's last 30 days. Other reports keep reading the original view.
create or replace view V2RETAIL.PULSE.V_SCM_VEHICLE_TAT_DROP_HIST as
WITH gp AS (   -- one row per SAP gate pass
  SELECT UPPER(REPLACE(vehicle_no, ' ', ''))                                                 AS vehicle_no,
         rdc_code, gate_pass_no,
         MAX(gate_exit_no)                                                                   AS gate_exit_no,
         -- SAP DIRECT gate passes with no receiving site (vendor / job-work lorries) -> labelled, not blank
         COALESCE(NULLIF(TRIM(MAX(receiving_site)), ''), 'DIRECT-NO SITE')                    AS site,
         COALESCE(NULLIF(TRIM(MAX(receiving_site_name)), ''),
                  IFF(NULLIF(TRIM(MAX(receiving_site)), '') IS NULL, 'DIRECT - NO RECEIVING SITE IN SAP', NULL)) AS site_name,
         MAX(receiver_type)                                                                  AS receiver_type,
         MAX(transporter)                                                                    AS transporter,
         MIN(TRY_TO_TIMESTAMP(exit_date::STRING  || ' ' || exit_time,  'YYYY-MM-DD HH24:MI')) AS sap_exit_at,
         MIN(TRY_TO_TIMESTAMP(entry_date::STRING || ' ' || entry_time, 'YYYY-MM-DD HH24:MI')) AS sap_entry_at,
         MAX(gate_pass_packs)                                                                AS packets,
         SUM(sap_qty)                                                                        AS qty,
         SUM(gross_value)                                                                    AS gross_value
  FROM V2RETAIL.PULSE.SCM_VEHICLE_GATE_PASS_HIST
  WHERE exit_date >= '2026-10-01'
  GROUP BY 1, 2, 3
  HAVING MIN(TRY_TO_TIMESTAMP(exit_date::STRING || ' ' || exit_time, 'YYYY-MM-DD HH24:MI')) IS NOT NULL
),
fz AS (        -- fences with coordinates
  SELECT store_code, latitude, longitude FROM V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE
  WHERE latitude IS NOT NULL AND longitude IS NOT NULL
),
alias AS (     -- codes sharing one fence spot (DH24 = DH27, DW01 = DW02, DH25 = DH26 = DH30 ...): the GPS feed logs a visit
               -- under ONE of them only (DH27 has never had a visit), so a visit counts for every code at that spot
  SELECT a.store_code AS visit_code, b.store_code AS as_code
  FROM fz a JOIN fz b ON a.latitude = b.latitude AND a.longitude = b.longitude AND a.store_code <> b.store_code
),
geo0 AS (
  SELECT UPPER(REPLACE(vehicle_no, ' ', '')) AS vehicle_no, store_code AS loc,
         in_at::TIMESTAMP_NTZ AS in_at, out_at::TIMESTAMP_NTZ AS out_at, is_open
  FROM V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE_VISIT
  WHERE in_at >= '2026-09-20' AND NOT REGEXP_LIKE(vehicle_no, '^[0-9]{10,}$')
),
geo AS (       -- GPS 2 km geofence stays (DC / hub / store), IST, + shared-spot copies; NEXT_IN = next entry into the same fence
  SELECT g.*, LEAD(g.in_at) OVER (PARTITION BY g.vehicle_no, g.loc ORDER BY g.in_at) AS next_in
  FROM (SELECT * FROM geo0
        UNION      -- distinct: one visit logged under two codes of the same spot stays one visit
        SELECT v.vehicle_no, a.as_code, v.in_at, v.out_at, v.is_open FROM geo0 v JOIN alias a ON a.visit_code = v.loc) g
),
dep AS (       -- rule 1: real departures = left a DC fence and not back within 24 h
  SELECT vehicle_no, loc, out_at, next_in FROM geo
  WHERE loc IN ('DH24', 'DH25', 'DW01') AND NOT is_open AND (next_in IS NULL OR next_in > DATEADD(hour, 24, out_at))
),
at_dc AS (     -- DC fence(s) the truck is physically inside at the SAP exit time (pass may be coded DW01/DK04 while the truck loads at DH24)
  SELECT DISTINCT g.vehicle_no, g.rdc_code, g.gate_pass_no, v.loc
  FROM gp g
  JOIN geo v ON v.vehicle_no = g.vehicle_no AND v.loc IN ('DH24', 'DH25', 'DW01')
            AND v.in_at <= g.sap_exit_at AND COALESCE(v.out_at, '9999-12-31'::TIMESTAMP_NTZ) >= g.sap_exit_at
),
cand AS (      -- DCs a gate pass can leave from: its own ship point + the DC the truck is in at SAP exit
  SELECT vehicle_no, rdc_code, gate_pass_no, rdc_code AS loc FROM gp
  UNION
  SELECT vehicle_no, rdc_code, gate_pass_no, loc FROM at_dc
),
gpx AS (       -- each gate pass -> the truck's first real departure from those DCs from 6 h before the SAP exit
               -- (SAP posted a little late) up to 10 days after it (pass exited while the truck was still at / not yet back at the DC);
               -- never a departure after the pass's own SAP G.E (already delivered on an earlier trip)
  SELECT c.vehicle_no, c.rdc_code, c.gate_pass_no,
         MIN(d.out_at)          AS real_exit_at,
         MIN_BY(d.loc, d.out_at) AS dep_loc
  FROM cand c
  JOIN gp g  USING (vehicle_no, rdc_code, gate_pass_no)
  JOIN dep d ON d.vehicle_no = c.vehicle_no AND d.loc = c.loc
            AND d.out_at >= DATEADD(hour, -6, g.sap_exit_at) AND d.out_at < DATEADD(day, 10, g.sap_exit_at)
            AND (g.sap_entry_at IS NULL OR g.sap_entry_at > d.out_at)
  GROUP BY 1, 2, 3
),
gp2 AS (       -- trip key: real departure, else SAP ship point + exit date (old logic); RDC_CODE = DC the truck really left from
  SELECT g.* RENAME (rdc_code AS pass_rdc),
         COALESCE(x.dep_loc, g.rdc_code) AS rdc_code,
         x.real_exit_at,
         IFF(x.real_exit_at IS NOT NULL, 'G' || TO_CHAR(x.real_exit_at, 'YYYYMMDDHH24MI'), 'S' || g.rdc_code || TO_CHAR(g.sap_exit_at, 'YYYYMMDD')) AS trip_key
  FROM gp g
  LEFT JOIN gpx x ON x.vehicle_no = g.vehicle_no AND x.rdc_code = g.rdc_code AND x.gate_pass_no = g.gate_pass_no
),
trip0 AS (
  SELECT vehicle_no, rdc_code, trip_key,
         COALESCE(MIN(real_exit_at), MIN(sap_exit_at)) AS exit_at,
         MIN(real_exit_at)                             AS real_exit_at
  FROM gp2 GROUP BY 1, 2, 3
),
nre AS (       -- next REAL (GPS) departure of the truck: a SAP-only pass posted mid-trip does not end the GPS window
  SELECT t.vehicle_no, t.trip_key, MIN(t2.real_exit_at) AS next_real_exit_at
  FROM trip0 t
  LEFT JOIN trip0 t2 ON t2.vehicle_no = t.vehicle_no AND t2.real_exit_at > t.exit_at
  GROUP BY 1, 2
),
ret AS (       -- rule 3: first return to ANY DC fence (24 h after the real exit)
  SELECT t.vehicle_no, t.trip_key, MIN(v.in_at) AS dc_return_at
  FROM trip0 t
  JOIN geo v ON v.vehicle_no = t.vehicle_no AND v.loc IN ('DH24', 'DH25', 'DW01')
            AND v.in_at > DATEADD(hour, 24, t.real_exit_at)
  GROUP BY 1, 2
),
trip1 AS (     -- next trip start + rule 3 return
  SELECT t.*,
         LEAD(t.exit_at) OVER (PARTITION BY t.vehicle_no ORDER BY t.exit_at)                    AS next_exit_at,
         n.next_real_exit_at, r.dc_return_at
  FROM trip0 t
  JOIN nre n      ON n.vehicle_no = t.vehicle_no AND n.trip_key = t.trip_key
  LEFT JOIN ret r ON r.vehicle_no = t.vehicle_no AND r.trip_key = t.trip_key
),
site0 AS (
  SELECT g.vehicle_no, g.rdc_code, g.trip_key, g.site,
         MAX(g.site_name) AS site_name, MAX(g.receiver_type) AS receiver_type, MAX(g.transporter) AS transporter,
         MAX(g.gate_exit_no) AS gate_exit_no,
         MIN(g.sap_entry_at) AS sap_entry_at, COUNT_IF(g.sap_entry_at IS NULL) AS open_passes,
         SUM(g.packets) AS packets, SUM(g.qty) AS qty, SUM(g.gross_value) AS gross_value, COUNT(*) AS gate_passes,
         MAX(j.tat_days) AS rt_tat_days
  FROM gp2 g
  LEFT JOIN V2RETAIL.BRONZE.SCM_VEHICLE_JOURNEY_MASTER j
         ON j.rdc_cd = g.pass_rdc
        AND j.hub_code = CASE g.site WHEN 'DK05' THEN 'DK04' WHEN 'DW02' THEN 'DW01' ELSE g.site END
  GROUP BY 1, 2, 3, 4
),
site1 AS (     -- rule 2 GPS entry + rule 3 cap
  SELECT s.*, t.exit_at AS trip_exit_at, t.dc_return_at,
         (SELECT MIN(v.in_at) FROM geo v
           WHERE v.vehicle_no = s.vehicle_no AND v.loc = s.site AND v.in_at > t.exit_at
             AND v.in_at < LEAST(DATEADD(day, 10, t.exit_at),
                                 COALESCE(IFF(t.real_exit_at IS NULL, t.next_exit_at, t.next_real_exit_at), '9999-12-31'::TIMESTAMP_NTZ),
                                 COALESCE(t.dc_return_at, '9999-12-31'::TIMESTAMP_NTZ)))         AS geo_entry_at,
         IFF(t.dc_return_at IS NOT NULL AND s.sap_entry_at > t.dc_return_at, t.dc_return_at, s.sap_entry_at) AS sap_entry_eff
  FROM site0 s
  JOIN trip1 t ON t.vehicle_no = s.vehicle_no AND t.rdc_code = s.rdc_code AND t.trip_key = s.trip_key
),
site AS (
  SELECT s.*,
         (s.open_passes = 0 OR s.geo_entry_at IS NOT NULL)                                AS reached,
         CASE WHEN s.open_passes = 0 OR s.geo_entry_at IS NOT NULL
              THEN LEAST(COALESCE(s.geo_entry_at, s.sap_entry_eff), COALESCE(s.sap_entry_eff, s.geo_entry_at)) END AS entry_at
  FROM site1 s
),
trip AS (
  SELECT s.vehicle_no, s.rdc_code, s.trip_key,
         MIN(s.trip_exit_at)                                                               AS exit_at,
         MAX(s.transporter)                                                                AS transporter,
         MAX(s.gate_exit_no)                                                               AS gate_exit_no,
         LISTAGG(s.site_name, ' - ') WITHIN GROUP (ORDER BY s.entry_at NULLS LAST, s.rt_tat_days NULLS LAST, s.site) AS route,
         LISTAGG(s.site, ', ')       WITHIN GROUP (ORDER BY s.entry_at NULLS LAST, s.rt_tat_days NULLS LAST, s.site) AS dest_codes,
         COUNT(*)                                                                          AS drops,
         COUNT_IF(s.reached)                                                               AS drops_reached,
         COUNT_IF(s.receiver_type = 'HUB')                                                 AS hubs,
         COUNT_IF(s.receiver_type <> 'HUB')                                                AS stores,
         MIN(s.entry_at)                                                                   AS first_entry_at,
         IFF(COUNT_IF(NOT s.reached) = 0, MAX(s.entry_at), NULL)                           AS last_entry_at,
         MAX(s.rt_tat_days)                                                                AS rt_tat_days,
         SUM(s.packets) AS packets, SUM(s.qty) AS qty, SUM(s.gross_value) AS gross_value, SUM(s.gate_passes) AS gate_passes
  FROM site s
  GROUP BY 1, 2, 3
),
calc AS (
  SELECT t.*,
         t.exit_at::DATE                                                                   AS eff_exit_dt,
         FLOOR(t.rt_tat_days / 2)                                                           AS bgt_days,
         DATEADD(day, FLOOR(t.rt_tat_days / 2), t.exit_at::DATE)                            AS exp_del_dt,
         CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE                        AS today_ist,
         ROW_NUMBER() OVER (PARTITION BY t.vehicle_no ORDER BY t.exit_at DESC)              AS rn_latest,
         COALESCE(vm.vehicle_size, pm.size, hv.vehicle_type)                                AS lorry_size
  FROM trip t
  LEFT JOIN V2RETAIL.BRONZE.SCM_VEHICLE_MASTER vm ON UPPER(REPLACE(vm.vehicle_no, ' ', '')) = t.vehicle_no
  LEFT JOIN (SELECT UPPER(REPLACE(vehicle_no, ' ', '')) AS vehicle_no, MAX(size) AS size
             FROM V2RETAIL.BRONZE.SCM_VEHICLE_PAPER_MASTER GROUP BY 1) pm ON pm.vehicle_no = t.vehicle_no
  LEFT JOIN (SELECT gate_exit_no, MAX(vehicle_type) AS vehicle_type
             FROM V2RETAIL.BRONZE.SCM_HIRED_VEHICLE_MANUAL GROUP BY 1) hv ON hv.gate_exit_no = t.gate_exit_no
),
dsite AS (     -- per drop: same order as DEST_CODES; EXP DEL from the drop's own journey TAT (none -> trip TAT)
  SELECT s.vehicle_no, s.rdc_code, s.trip_key, s.site, s.site_name, s.receiver_type, s.reached, s.entry_at,
         s.packets, s.qty, s.gross_value, s.gate_passes,
         ROW_NUMBER() OVER (PARTITION BY s.vehicle_no, s.rdc_code, s.trip_key
                            ORDER BY s.entry_at NULLS LAST, s.rt_tat_days NULLS LAST, s.site)         AS drop_seq,
         COALESCE(s.rt_tat_days, c.rt_tat_days)                                                       AS d_rt_tat_days,
         FLOOR(COALESCE(s.rt_tat_days, c.rt_tat_days) / 2)                                            AS d_bgt_days,
         DATEADD(day, FLOOR(COALESCE(s.rt_tat_days, c.rt_tat_days) / 2), c.eff_exit_dt)               AS d_exp_del_dt
  FROM site s
  JOIN calc c ON c.vehicle_no = s.vehicle_no AND c.rdc_code = s.rdc_code AND c.trip_key = s.trip_key
)
SELECT c.rdc_code                                                       AS ship_point,
       c.eff_exit_dt                                                    AS exit_dt,
       c.exp_del_dt,
       IFF(c.exp_del_dt IS NULL, NULL,
           DATEDIFF(day, c.exp_del_dt, COALESCE(c.last_entry_at::DATE, c.today_ist)))  AS delay_days,
       CASE WHEN c.last_entry_at IS NOT NULL AND c.exp_del_dt IS NULL                  THEN 'U/L DN'
            WHEN c.last_entry_at IS NOT NULL AND c.last_entry_at::DATE <= c.exp_del_dt THEN 'U/L DN - ON TIME'
            WHEN c.last_entry_at IS NOT NULL                                           THEN 'U/L DN - LATE'
            WHEN c.exp_del_dt IS NULL                                                  THEN 'IN TRANSIT - NO TAT'
            WHEN c.today_ist > c.exp_del_dt                                            THEN 'IN TRANSIT - LATE'
            WHEN c.today_ist = c.exp_del_dt                                            THEN 'IN TRANSIT - DUE TODAY'
            ELSE 'IN TRANSIT - ON TIME' END                                           AS tat_status,
       TO_CHAR(c.first_entry_at, 'YYYY-MM-DD HH24:MI')                  AS first_arrival_at,
       TO_CHAR(c.last_entry_at,  'YYYY-MM-DD HH24:MI')                  AS last_arrival_at,
       c.vehicle_no,
       CASE WHEN UPPER(c.transporter) LIKE 'V2 RETAIL%' THEN 'V2R' ELSE c.transporter END AS tpt,
       c.lorry_size,
       c.route                                                          AS trip,
       c.dest_codes,
       IFF(c.rn_latest = 1, s.curr_loc, NULL)                           AS curr_location,
       IFF(c.rn_latest = 1, s.trip_status, NULL)                        AS gps_trip_status,
       IFF(c.rn_latest = 1, s.gps_at, NULL)                             AS gps_at,
       TO_CHAR(c.exit_at, 'HH24:MI')                                    AS exit_time,
       c.rt_tat_days                                                    AS round_trip_tat_days,
       c.bgt_days,
       DATEDIFF(day, c.eff_exit_dt, c.last_entry_at::DATE)              AS act_days,
       ROUND(DATEDIFF('minute', c.exit_at, c.last_entry_at) / 60, 1)    AS transit_hrs,
       c.drops, c.drops_reached, c.hubs, c.stores,
       c.packets, c.qty, ROUND(c.gross_value, 0) AS gross_value, c.gate_passes,
       IFF(UPPER(c.transporter) LIKE 'V2 RETAIL%', 'OWN', 'HIRED')      AS fleet,
       IFF(c.rn_latest = 1, 'YES', 'NO')                                AS latest_trip,
       DATE_TRUNC('month', c.eff_exit_dt)                               AS month_start,
       TO_CHAR(c.eff_exit_dt, 'MON-YY')                                 AS month_name,
       1                                                                AS trip_cnt,
       IFF(c.last_entry_at IS NOT NULL, 1, 0)                           AS delivered_cnt,
       IFF(c.last_entry_at IS NOT NULL AND c.last_entry_at::DATE <= c.exp_del_dt, 1, 0) AS on_time_cnt,
       IFF(c.last_entry_at IS NOT NULL AND c.exp_del_dt IS NOT NULL, 1, 0)              AS delivered_with_tat_cnt,
       IFF(c.last_entry_at IS NULL AND c.today_ist > c.exp_del_dt, 1, 0)                AS open_late_cnt,
       IFF(c.last_entry_at IS NULL, 1, 0)                                               AS open_cnt,
       TO_CHAR(CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP()), 'DD-Mon-YYYY HH24:MI') || ' IST' AS last_refreshed,
       -- ---- per drop
       d.drop_seq,
       d.site                                                           AS drop_cd,
       d.site_name                                                      AS drop_name,
       d.receiver_type                                                  AS drop_type,
       d.d_exp_del_dt                                                   AS drop_exp_del_dt,
       IFF(d.d_exp_del_dt IS NULL, NULL,
           DATEDIFF(day, d.d_exp_del_dt, COALESCE(IFF(d.reached, d.entry_at, NULL)::DATE, c.today_ist))) AS drop_delay_days,
       CASE WHEN d.reached AND d.d_exp_del_dt IS NULL                    THEN 'U/L DN'
            WHEN d.reached AND d.entry_at::DATE <= d.d_exp_del_dt        THEN 'U/L DN - ON TIME'
            WHEN d.reached                                               THEN 'U/L DN - LATE'
            WHEN d.d_exp_del_dt IS NULL                                  THEN 'IN TRANSIT - NO TAT'
            WHEN c.today_ist > d.d_exp_del_dt                            THEN 'IN TRANSIT - LATE'
            WHEN c.today_ist = d.d_exp_del_dt                            THEN 'IN TRANSIT - DUE TODAY'
            ELSE 'IN TRANSIT - ON TIME' END                             AS drop_tat_status,
       TO_CHAR(IFF(d.reached, d.entry_at, NULL), 'YYYY-MM-DD HH24:MI')  AS drop_arrival_at,
       d.d_rt_tat_days                                                  AS drop_rt_tat_days,
       d.d_bgt_days                                                     AS drop_bgt_days,
       DATEDIFF(day, c.eff_exit_dt, IFF(d.reached, d.entry_at, NULL)::DATE)               AS drop_act_days,
       ROUND(DATEDIFF('minute', c.exit_at, IFF(d.reached, d.entry_at, NULL)) / 60, 1)     AS drop_transit_hrs,
       d.packets AS drop_packets, d.qty AS drop_qty, ROUND(d.gross_value, 0) AS drop_gross_value, d.gate_passes AS drop_gate_passes,
       IFF(d.reached, 1, 0)                                                               AS drop_delivered_cnt,
       IFF(d.reached AND d.entry_at::DATE <= d.d_exp_del_dt, 1, 0)                        AS drop_on_time_cnt,
       IFF(d.reached AND d.d_exp_del_dt IS NOT NULL, 1, 0)                                AS drop_delivered_with_tat_cnt,
       IFF(NOT d.reached AND c.today_ist > d.d_exp_del_dt, 1, 0)                          AS drop_open_late_cnt,
       IFF(NOT d.reached, 1, 0)                                                           AS drop_open_cnt
FROM calc c
JOIN dsite d ON d.vehicle_no = c.vehicle_no AND d.rdc_code = c.rdc_code AND d.trip_key = c.trip_key
LEFT JOIN V2RETAIL.GOLD.SCM_VEHICLE_CURRENT_STATUS s ON s.veh_no = c.vehicle_no;
