-- VEHICLE TAT date-wise: run once in Snowflake (Snowsight > SQL worksheet > paste all > Run All). Changes the LIVE table.
-- Undo: the previous view and task are in git, commit e05ef83^ (same folder).
use role DATA_PLATFORM_ADMIN;
use warehouse SHARED_XS_WH;
use schema V2RETAIL.PULSE;

-- 1. gate pass history
-- VEHICLE TAT date-wise (28-Dec-2026, user: "i need date wise vehicle tat, for now november and december"): SAP gate exits (YWM_GENR) kept as history.
-- GOLD.RDC_GATE_EXIT_DETAIL holds the last 30 days only, but re-read from SAP on every run, so a vehicle / driver corrected later is right there.
-- BRONZE.ZGEHD (gate exit) + ZGENHD (gate entry) hold every day, but as first posted (about 3% of passes were corrected afterwards).
-- So: days GOLD has = GOLD; older days = BRONZE once, at the first load. The task (scm_fleet_vehicle_tat_snap_task.sql) then replaces GOLD's days on
-- every run, so a day keeps its last GOLD version when it leaves the 30 days. One row per gate pass with an invoice, exits from 25-Oct-2026
-- (a few days before November: passes exited while the lorry was still at the DC belong to the next real departure).
-- VEHICLE_NO: numbers mistyped in SAP, checked against the GPS geofence visits of the real lorry on the same trip.
create or replace view V2RETAIL.PULSE.V_SCM_VEHICLE_GATE_PASS_SRC as
with fix as (
  select * from (values ('HR55BD6848', 'HR55BC6848'), ('HR55BD4489', 'HR55BC4489'), ('HR55BD8644', 'HR55BC8644'), ('HR55BD5593', 'HR55BC5593'),
                        ('HER55AZ7435', 'HR55AZ7435'), ('DL01LAR2340', 'DL1LAR2340'), ('DL01LAR2371', 'DL1LAR2371')) v(sap_no, real_no)
),
g as (      -- the days GOLD has
  select upper(replace(vehicle_no, ' ', '')) as vno, rdc_code, gate_pass_no, max(gate_exit_no) as gate_exit_no, max(receiving_site) as receiving_site,
         max(receiving_site_name) as receiving_site_name, max(receiver_type) as receiver_type, max(transporter) as transporter,
         min(exit_date) as exit_date, min(exit_time) as exit_time, max(entry_date) as entry_date, max(entry_time) as entry_time,
         max(gate_pass_packs) as gate_pass_packs, sum(sap_qty) as sap_qty, sum(gross_value) as gross_value,
         max(driver_name) as driver_name, max(journey_no) as journey_no
  from V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL where exit_date is not null group by 1, 2, 3
),
d0 as (select min(exit_date) as d from g),
hub as (select distinct trim(hub) as hub from V2RETAIL.BRONZE.ZWMHUB01 where hub like 'D%'),
nm as (select werks, max(name1) as name1 from V2RETAIL.BRONZE.T001W group by 1),
inv as (select vbeln, max(qty) as qty, max(net_value + tax_value) as val, max(hu_count) as hu from V2RETAIL.GOLD.RDC_GE_INV_STORE where store = '' group by 1),
z as (      -- older days
  select h.*, try_to_date(h.exdate::varchar, 'YYYYMMDD') as xd
  from V2RETAIL.BRONZE.ZGEHD h
  where h.pcode in ('DH24', 'DW01', 'DK04', 'DH25') and h.exdate::varchar between '20261025' and '20261231' and nullif(trim(h.chno), '') is not null
  qualify row_number() over (partition by h.docno1 order by h.extract_date desc) = 1
),
zi as (
  select docno1, sum(inv.qty) as qty, sum(inv.val) as val, sum(inv.hu) as hu
  from (select docno1, chno as i from z union select docno1, chno1 from z union select docno1, chno2 from z union select docno1, chno3 from z
        union select docno1, chno4 from z union select docno1, chno5 from z) x join inv on inv.vbeln = x.i group by 1
),
en as (
  select sdocno, eplant, ssite, edate::varchar as ed, lpad(etime::varchar, 6, '0') as et from V2RETAIL.BRONZE.ZGENHD where edate::varchar >= '20261025'
  qualify row_number() over (partition by sdocno, eplant, ssite order by edate desc, etime desc) = 1
),
u as (
  select * from g
  union all
  select upper(replace(z.lrno, ' ', '')), z.pcode, z.docno1, z.docno2, z.scode, nm.name1, iff(hub.hub is not null, 'HUB', 'DIRECT'),
         upper(trim(regexp_replace(z.tname, '[[:space:]]+', ' '))), z.xd, substr(lpad(z.extime::varchar, 6, '0'), 1, 2) || ':' || substr(lpad(z.extime::varchar, 6, '0'), 3, 2),
         try_to_date(en.ed, 'YYYYMMDD'), substr(en.et, 1, 2) || ':' || substr(en.et, 3, 2), zi.hu, zi.qty, zi.val, z.drnam, z.zjour
  from z join d0 on z.xd < d0.d
  left join hub on hub.hub = z.scode
  left join nm on nm.werks = z.scode
  left join en on en.sdocno = z.docno2 and en.eplant = z.scode and en.ssite = z.pcode
  left join zi on zi.docno1 = z.docno1
)
select coalesce(fix.real_no, u.vno) as vehicle_no, u.* exclude (vno), u.vno as sap_vehicle_no
from u left join fix on fix.sap_no = u.vno;

create table if not exists V2RETAIL.PULSE.SCM_VEHICLE_GATE_PASS_HIST as select * from V2RETAIL.PULSE.V_SCM_VEHICLE_GATE_PASS_SRC;

-- 2. trip x drop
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

create or replace table V2RETAIL.PULSE.SCM_VEHICLE_TAT_DROP_TMP as select * from V2RETAIL.PULSE.V_SCM_VEHICLE_TAT_DROP_HIST;

-- 3. report view
-- SCM > LOG-OPS > REPORTS > FLEET MANAGEMENT > VEHICLE TAT (master scm-vehicle-tat), 22-Dec-2026: the user's "TAT REPORT FORMAT.xlsx".
-- One row per VEHICLE: its latest trip (daily sheet, 22-Dec-2026), columns in the Excel's order, then the extra columns the KPI cards and their pop-ups use
-- (TAT_STATUS, DELAY_DAYS, OPEN_CNT, ...: their names must stay). Built on SILVER.V_SCM_VEHICLE_TAT_DROP (trip / drop logic unchanged).
-- PULSE.V_SCM_VEHICLE_TAT (one row per drop, old logic) is left as it was; nothing on this page reads it any more.
--
-- 28-Dec-2026 (user, "TAT REPORT FORMAT (1).xlsx" with SOURCE and LOGIC rows): only its columns show on the page, without the two TOMORROW columns (deploy/scm_vehicle_tat_format_v2.sql)
--   EXP DEL DT = exit + total distance / 500 km a day for EVERY route; USE FOR only after delivery; VEH STATUS is IN TRANSIT / REVERSE only;
--   TODAY / TOMORROW plan = where the lorry's live GPS position says it reaches that day.
--
-- Excel column              <- source
-- UPDATION DATE             today (IST)
-- SHIP POINT / EXIT DT      SAP gate exit (YWM_GENR); EXIT DT = the trip's last SAP gate exit, never the GPS departure (28-Dec-2026, user)
-- EXP DEL DT                exit + ceil(one-way km / 500), farthest drop of the trip. One-way km = BRONZE.SCM_TRANSIT_MASTER round trip / 2;
--                           route not there -> straight-line km x 1.25; no coordinates -> half the journey TAT (EXP_DEL_BASIS says which)
-- DELAY TRANSIT STATUS      TODAY - EXP DEL DT (days; minus = not due yet); unloaded trip: its last arrival - EXP DEL DT
-- HUB&NEW STORE ARRIVAL     latest drop reached on the trip (GPS 2 km geofence entry; no geofence record, or a drop at the loading DC's own spot -> SAP G.E)
-- DC LOADING ARRIVAL D / T  back at a DC fence (DH24/DH25/DW01) after the trip: first entry after the last reached drop
--                           (no drop reached: after exit + 24 h), before the vehicle's next trip
-- REVERSE PLAN, REMARKS     manual: blank
-- USE FOR                   after delivery only: DC nearest to the lorry's live GPS point (BRONZE.SCM_GPS_VEHICLE_STATUS), else its last geofence point
-- ZONE                      state of the trip's last geofence point outside the DCs; none -> state of the last drop
-- VEHICLE NO / TPT-NM       SAP
-- LORRY SIZE                vehicle online paper master, then vehicle master / hired manual
-- DRIVER NAME / MOB NO.     SAP gate exit driver (YWM_GENR) / SAP vehicle loading JOURNEY NO = the driver's mobile (YWM_GENR); not valid ->
--                           GOLD.VEHICLE_LOADING_TRIP when
--                           that entry names the same driver, else the driver master's when the name matches one driver, else blank
-- TRIP                      trip route (drop names)
-- LOCATION                  live GPS place + time (BRONZE.SCM_GPS_VEHICLE_STATUS); else the trip's last geofence point
-- VEH STATUS                IN TRANSIT (not all unloaded) / REVERSE (all unloaded, or already back at a DC)
-- TODAY / TOMORROW PLAN     next pending drops by ETA = GPS time + km from the live GPS point (x 1.25) / 500 km a day: reached today / tomorrow.
--                           No live GPS in the last 24 h (hired) or no coordinates -> the drop's EXP DEL (due today or late = today)
--
-- 28-Dec-2026 (user): DATE-WISE, one row per TRIP from 01-Nov-2026 (was: latest trip per vehicle; LATEST_TRIP = YES still marks those). The page's table,
-- its 4 KPI cards (bi.dataset scm_vehicle_tat) and the one-liner dashboard (/vehicle-tat-oneliner) all read the snapshot of this view.
-- LOCATION: a V2 lorry is never blank. Current trip = live GPS (place, else nearest store / hub / DC); finished trip = its last geofence point;
--   no GPS at all (wrong number in SAP) = the last SAP gate. LOC_BASIS says which. Hired lorries have no GPS: blank.
-- LOC_STATUS = where the trip stands: IN TRANSIT / AT HUB / STORE (all unloaded, not back) / AT DC (back, or the lorry already left on its next trip).
-- OPEN_CNT / OPEN_LATE_CNT = IN TRANSIT trips only.
create or replace view V2RETAIL.PULSE.V_SCM_FLEET_VEHICLE_TAT(
	UPDATION_DATE, SHIP_POINT, EXIT_DT, EXP_DEL_DT, DELAY_TRANSIT_DAYS, HUB_STORE_ARRIVAL_AT,
	DC_LOADING_ARRIVAL_DATE, DC_LOADING_ARRIVAL_TIME, REVERSE_PLAN, USE_FOR, ZONE,
	VEHICLE_NO, TPT, LORRY_SIZE, DRIVER_NAME, MOB_NO, TRIP, CURR_LOCATION, VEH_STATUS,
	TODAY_UNLOADING_PLAN, TODAY_STR_HUB_CD, TOMORROW_UNLOADING_PLAN, TOMORROW_STR_HUB_CD, REMARKS,
	EXIT_TIME, TAT_STATUS, DELAY_DAYS, EXP_DEL_BASIS, DROPS, DROPS_REACHED, DEST_CODES, BACK_DC,
	FIRST_ARRIVAL_AT, LAST_ARRIVAL_AT, GPS_TRIP_STATUS, GPS_AT,
	ROUND_TRIP_TAT_DAYS, BGT_DAYS, ACT_DAYS, TRANSIT_HRS,
	PACKETS, QTY, GROSS_VALUE, GATE_PASSES, FLEET, LATEST_TRIP, MONTH_START, MONTH_NAME,
	TRIP_CNT, DELIVERED_CNT, ON_TIME_CNT, DELIVERED_WITH_TAT_CNT, OPEN_LATE_CNT, OPEN_CNT, LAST_REFRESHED, LOC_STATUS, LOC_BASIS
) COMMENT='V2Pulse FLEET VEHICLE TAT (user format TAT REPORT FORMAT.xlsx, 22-Dec-2026): one row per TRIP (LATEST_TRIP = YES: the vehicle''s current / last one) from SILVER.V_SCM_VEHICLE_TAT_DROP + GPS geofence visits (back at DC, last location -> zone / nearest DC) + SAP driver (GOLD.RDC_GATE_EXIT_DETAIL) / mobile (GOLD.VEHICLE_LOADING_TRIP, BRONZE.SCM_DRIVER_MASTER) + paper master lorry size. 28-Dec-2026: EXP DEL = exit + one-way km / 500; USE FOR after delivery only; VEH STATUS IN TRANSIT / REVERSE; today / tomorrow plan by live GPS ETA. Reverse plan / remarks are blank and hidden. Source: snowflake/scm-vehicle/v_scm_fleet_vehicle_tat.sql'
as
with today as (select convert_timezone('Asia/Kolkata', current_timestamp())::date as d),
fz as (        -- fences with coordinates; state cleaned
  select store_code, store_name, latitude::float as lat, longitude::float as lon,
         nullif(nullif(upper(trim(state)), '0.00'), 'NONE') as state
  from V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE
  where latitude is not null and longitude is not null
),
ptfix as (     -- codes with no fence / coordinates anywhere: APPROXIMATE city-centre coordinates (city from SAP gate exit), for the
               -- 500 km/day EXP DEL estimate and the zone only. Replace when the code gets a geofence (the fence then wins).
  select * from (values
    ('DK04', 'BANGALORE-RDC (approx, Dobaspet)', 13.33, 77.25, 'KARNATAKA'),
    ('DK05', 'BANGALORE-HUB (approx, Dobaspet)', 13.33, 77.25, 'KARNATAKA'),
    ('DL01', 'AHMEDABAD (approx)',               23.02, 72.57, 'GUJARAT'),
    ('DM03', 'GWALIOR (approx)',                 26.22, 78.18, 'MADHYA PRADESH'),
    ('DU08', 'VARANASI (approx)',                25.32, 82.97, 'UTTAR PRADESH'),
    ('HF05', 'KOYILANDY (approx)',               11.44, 75.69, 'KERALA'),
    ('HK35', 'HOSPET (approx)',                  15.27, 76.39, 'KARNATAKA'),
    ('HN81', 'IMPHAL (approx)',                  24.76, 93.90, 'MANIPUR'),
    ('HN82', 'SENAPATI (approx)',                25.27, 94.02, 'MANIPUR'),
    ('HR32', 'KOTA (approx)',                    25.18, 75.83, 'RAJASTHAN'),
    ('HW38', 'BIRBHUM - SURI (approx)',          23.91, 87.53, 'WEST BENGAL')) v(store_code, store_name, lat, lon, state)
),
pt as (        -- coordinates + state per code: geofence first, else the approximate list
  select store_code, store_name, lat, lon, state from fz
  union all
  select p.* from ptfix p where not exists (select 1 from fz where fz.store_code = p.store_code)
),
dr0 as (       -- drops + the trip's first drop
  select d.*,
         first_value(d.drop_cd) over (partition by d.vehicle_no, d.ship_point, d.exit_dt, d.exit_time order by d.drop_seq) as first_cd
  from V2RETAIL.PULSE.SCM_VEHICLE_TAT_DROP_TMP d   -- = V_SCM_VEHICLE_TAT_DROP_HIST, stored by the task
),
geo0 as (
  select upper(replace(vehicle_no, ' ', '')) as vehicle_no, store_code as loc, in_at::timestamp_ntz as in_at
  from V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE_VISIT
  where in_at >= '2026-09-20' and not regexp_like(vehicle_no, '^[0-9]{10,}$')
),
geo as (       -- + shared-spot copies (a visit logged under one code counts for every code at that spot)
  select * from geo0
  union
  select v.vehicle_no, b.store_code, v.in_at
  from geo0 v join fz a on a.store_code = v.loc
              join fz b on b.lat = a.lat and b.lon = a.lon and b.store_code <> a.store_code
),
sx0 as (       -- SAP gate exits of each trip: passes to its destinations up to 6 h after the departure (posted a little late)
  select t.vehicle_no, t.ship_point, t.exit_dt, t.exit_time, t.dep_at,
         max(g.sap_at) as last_sap_at, max(iff(g.sap_at = t.dep_at, 1, 0)) as is_sap
  from (select distinct vehicle_no, ship_point, exit_dt, exit_time, dest_codes,
               try_to_timestamp(exit_dt::varchar || ' ' || exit_time, 'YYYY-MM-DD HH24:MI') as dep_at from dr0) t
  join (select distinct upper(replace(vehicle_no, ' ', '')) as vno, coalesce(nullif(trim(receiving_site), ''), 'DIRECT-NO SITE') as site,
               try_to_timestamp(exit_date::varchar || ' ' || exit_time, 'YYYY-MM-DD HH24:MI') as sap_at
        from V2RETAIL.PULSE.SCM_VEHICLE_GATE_PASS_HIST where exit_date is not null) g
    on g.vno = t.vehicle_no and g.sap_at between dateadd(day, -10, t.dep_at) and dateadd(hour, 6, t.dep_at)
   and array_contains(replace(g.site, ' ', '')::variant, split(replace(t.dest_codes, ' ', ''), ','))
  group by 1, 2, 3, 4, 5
),
sx as (        -- EXIT DT shown = the trip's last SAP gate exit (a trip without GPS already starts at its SAP exit)
  select s.*, iff(s.is_sap = 1, s.dep_at, s.last_sap_at) as sap_exit_at from sx0 s
),
nxt as (       -- end of a trip's geofence window: next trip; with GPS also the first DC return 24 h after the departure
  select s.vehicle_no, s.ship_point, s.dep_at, least(dateadd(day, 10, s.dep_at), coalesce(s.next_at, '9999-12-31'::timestamp_ntz),
               coalesce(min(v.in_at), '9999-12-31'::timestamp_ntz)) as end_at
  from (select sx.*, lead(dep_at) over (partition by vehicle_no order by dep_at) as next_at from sx) s
  left join geo v on s.is_sap = 0 and v.vehicle_no = s.vehicle_no and v.loc in ('DH24', 'DH25', 'DW01') and v.in_at > dateadd(hour, 24, s.dep_at)
  group by s.vehicle_no, s.ship_point, s.dep_at, s.next_at
),
ga as (        -- geofence entry at each drop
  select n.vehicle_no, n.ship_point, n.dep_at, v.loc, min(v.in_at) as geo_at
  from nxt n join geo v on v.vehicle_no = n.vehicle_no and v.in_at > n.dep_at and v.in_at < n.end_at group by 1, 2, 3, 4
),
tm as (        -- round-trip road km per DC -> hub / store
  select rdc_cd, hub_code, max(distance_km) as rt_km from V2RETAIL.BRONZE.SCM_TRANSIT_MASTER where distance_km > 0 group by 1, 2
),
org as (       -- DK04 (BANGALORE-RDC) passes on HR lorries are loaded in the north / east, not Bangalore: origin = the DC
               -- (DH24 / DW01) nearest the trip's first drop
  select p.store_code, min_by(o.store_code, haversine(p.lat, p.lon, o.lat, o.lon)) as org_dc
  from pt p cross join (select store_code, lat, lon from pt where store_code in ('DH24', 'DW01')) o group by 1
),
dr1 as (       -- drops, with timestamps and one-way km
  select d.*,
         try_to_timestamp(d.exit_dt::varchar || ' ' || d.exit_time, 'YYYY-MM-DD HH24:MI') as exit_at,
         coalesce(sx.sap_exit_at, sx.dep_at, try_to_timestamp(d.exit_dt::varchar || ' ' || d.exit_time, 'YYYY-MM-DD HH24:MI')) as sap_exit_at,
         -- reached drop: geofence entry; no geofence record -> SAP gate entry. A drop at the loading DC's own spot (DH24 -> DH27,
         -- DW01 -> DW02): its geofence entry can be the lorry coming back, so the drop view's time (SAP gate entry if earlier) stays
         iff(d.drop_arrival_at is null, null,
             coalesce(iff(fo.lat = fd.lat and fo.lon = fd.lon, null, ga.geo_at), try_to_timestamp(d.drop_arrival_at, 'YYYY-MM-DD HH24:MI'))) as drop_arr_at,
         dp.lat as drop_lat, dp.lon as drop_lon,
         tm.rt_km / 2                                                                    as tm_km,
         round(haversine(sp.lat, sp.lon, dp.lat, dp.lon) * 1.25)                         as sl_km
  from dr0 d
  left join sx on sx.vehicle_no = d.vehicle_no and sx.ship_point = d.ship_point and sx.exit_dt = d.exit_dt and sx.exit_time = d.exit_time
  left join ga on ga.vehicle_no = d.vehicle_no and ga.ship_point = d.ship_point and ga.dep_at = sx.dep_at and ga.loc = d.drop_cd
  left join fz fo on fo.store_code = d.ship_point
  left join fz fd on fd.store_code = d.drop_cd
  left join org og on og.store_code = d.first_cd
  left join pt sp on sp.store_code = iff(d.ship_point = 'DK04' and d.vehicle_no like 'HR%', coalesce(og.org_dc, 'DH24'), d.ship_point)
  left join pt dp on dp.store_code = d.drop_cd
  left join tm on tm.rdc_cd = iff(sp.store_code = 'DH25', 'DH24', sp.store_code)
              and tm.hub_code = case d.drop_cd when 'DK05' then 'DK04' when 'DW02' then 'DW01' else d.drop_cd end
),
dr as (        -- EXP DEL per drop = exit + ceil(km / 500), at least 1 day
  select d.*, coalesce(d.tm_km, d.sl_km) as drop_km,
         case when d.tm_km is not null then 'DISTANCE / 500' when d.sl_km is not null then 'DISTANCE / 500 (EST KM)'
              when d.drop_exp_del_dt is not null then 'JOURNEY TAT (NO KM)' end          as drop_basis,
         coalesce(dateadd(day, greatest(1, ceil(coalesce(d.tm_km, d.sl_km) / 500)), d.sap_exit_at::date),
                  dateadd(day, d.drop_bgt_days, d.sap_exit_at::date))                    as drop_exp_eff
  from dr1 d
),
tp0 as (       -- one row per trip: trip-level fields from drop 1, + latest reached drop, + estimated trip EXP DEL (latest drop estimate)
  select t.*, r.first_reached_at, r.last_reached_at, r.est_exp_del_dt, r.est_basis
  from dr t
  join (select vehicle_no, ship_point, exit_at, min(drop_arr_at) as first_reached_at, max(drop_arr_at) as last_reached_at,
               iff(count(drop_exp_eff) = count(*), max(drop_exp_eff), null) as est_exp_del_dt,  -- every drop needs a date
               max_by(drop_basis, drop_exp_eff) as est_basis
        from dr group by 1, 2, 3) r
    on r.vehicle_no = t.vehicle_no and r.ship_point = t.ship_point and r.exit_at = t.exit_at
  where t.drop_seq = 1
),
tp as (
  select t.*, lead(t.exit_at) over (partition by t.vehicle_no order by t.exit_at) as next_exit_at
  from tp0 t
),
te as (        -- effective trip EXP DEL (journey master, else the estimate) and status / delay on it
  select t.vehicle_no, t.ship_point, t.exit_at,
         coalesce(t.est_exp_del_dt, dateadd(day, t.bgt_days, t.sap_exit_at::date))                                     as exp_eff,
         case when t.est_exp_del_dt is not null then t.est_basis
              when t.exp_del_dt is not null then 'JOURNEY TAT (NO KM)' end              as exp_basis,
         iff(t.drops_reached >= t.drops, t.last_reached_at, null)                        as last_at
  from tp t
),
dc as (        -- the DCs a lorry loads at (DH27 = DH24 spot, DH26 / DH30 = DH25 spot, DW02 = DW01 spot)
  select store_code, store_name, lat, lon from fz where store_code in ('DH24', 'DH25', 'DW01')
),
pspot as (     -- fence codes at the spot of a drop not unloaded yet (KOLKATA-HUB DW02 = KOLKATA-DC DW01 spot): reaching it is not a DC return
  select distinct x.vehicle_no, x.ship_point, x.exit_at, b.store_code as loc
  from dr x join fz a on a.store_code = x.drop_cd join fz b on b.lat = a.lat and b.lon = a.lon
  where x.drop_arrival_at is null
),
back as (      -- back at a DC fence after the trip
  select t.vehicle_no, t.ship_point, t.exit_at,
         min(v.in_at)                  as back_at,
         min_by(v.loc, v.in_at)        as back_dc
  from tp t
  join geo v on v.vehicle_no = t.vehicle_no and v.loc in ('DH24', 'DH25', 'DW01')
            and v.in_at > greatest(dateadd(hour, 2, t.exit_at), coalesce(t.last_reached_at, dateadd(hour, 24, t.exit_at)))
            and v.in_at < coalesce(t.next_exit_at, '9999-12-31'::timestamp_ntz)
  left join pspot p on p.vehicle_no = t.vehicle_no and p.ship_point = t.ship_point and p.exit_at = t.exit_at and p.loc = v.loc
  where p.loc is null
  group by 1, 2, 3
),
lastpt as (    -- the trip's last geofence point (any fence, DCs included) -> nearest DC
  select t.vehicle_no, t.ship_point, t.exit_at, max_by(v.loc, v.in_at) as loc, max(v.in_at) as last_in
  from tp t
  join geo v on v.vehicle_no = t.vehicle_no and v.in_at > t.exit_at
            and v.in_at < coalesce(t.next_exit_at, '9999-12-31'::timestamp_ntz)
  group by 1, 2, 3
),
lastst as (    -- the trip's last geofence point outside the DCs -> zone (state)
  select t.vehicle_no, t.ship_point, t.exit_at, max_by(v.loc, v.in_at) as loc
  from tp t
  join geo v on v.vehicle_no = t.vehicle_no and v.in_at > t.exit_at
            and v.in_at < coalesce(t.next_exit_at, '9999-12-31'::timestamp_ntz)
            and v.loc not in ('DH21', 'DH24', 'DH25', 'DH26', 'DH27', 'DH30', 'DW01', 'DW02')
  group by 1, 2, 3
),
lastdrop as (  -- last drop of the route (zone fallback)
  select vehicle_no, ship_point, exit_at, max_by(drop_cd, drop_seq) as loc from dr group by 1, 2, 3
),
near as (      -- DC nearest to a fence
  select f.store_code, min_by(d.store_code || ' - ' || d.store_name, haversine(f.lat, f.lon, d.lat, d.lon)) as near_dc
  from fz f cross join dc d group by 1
),
st as (select store_code, max(nullif(upper(trim(state)), '')) as state from V2RETAIL.GOLD.DIM_STORE group by 1),
ge as (        -- SAP gate exit driver (YWM_GENR)
  select upper(replace(vehicle_no, ' ', '')) as vno,
         coalesce(nullif(trim(receiving_site), ''), 'DIRECT-NO SITE') as receiving_site,   -- as the drop view labels it
         exit_date,
         try_to_timestamp(exit_date::varchar || ' ' || exit_time, 'YYYY-MM-DD HH24:MI') as sap_exit_at,
         nullif(upper(trim(driver_name)), '') as driver_name,
         iff(regexp_like(trim(journey_no), '[6-9][0-9]{9}') and trim(journey_no) not in ('6666666666', '7777777777', '8888888888', '9999999999'), trim(journey_no), null) as mobile
  from V2RETAIL.PULSE.SCM_VEHICLE_GATE_PASS_HIST
  where nullif(trim(driver_name), '') is not null
),
drv as (
  select t.vehicle_no, t.ship_point, t.exit_at, max_by(g.driver_name, g.sap_exit_at || g.driver_name) as driver_name,
         max_by(g.mobile, g.sap_exit_at || g.driver_name) as mobile
  from tp t
  join ge g on g.vno = t.vehicle_no and g.exit_date between dateadd(day, -10, t.exit_dt) and dateadd(day, 1, t.exit_dt)
           and array_contains(replace(g.receiving_site, ' ', '')::variant, split(replace(t.dest_codes, ' ', ''), ','))
  group by 1, 2, 3
),
lt as (        -- SAP vehicle loading: driver + mobile of the same entry; nm = letters only
  select upper(replace(vehicle_no, ' ', '')) as vno, load_date, nullif(upper(trim(driver)), '') as driver,
         regexp_replace(upper(driver), '[^A-Z]', '') as nm, trim(mobile::varchar) as mobile
  from V2RETAIL.GOLD.VEHICLE_LOADING_TRIP where load_date >= '2026-09-20'
),
ltrip as (     -- mobile only from a loading entry of the SAME driver as the gate exit, and only a possible Indian mobile number
  select t.vehicle_no, t.ship_point, t.exit_at,
         max_by(l.driver, l.load_date) as loading_driver, max_by(l.mobile, l.load_date) as mobile
  from tp t
  join drv v on v.vehicle_no = t.vehicle_no and v.ship_point = t.ship_point and v.exit_at = t.exit_at
  join lt l on l.vno = t.vehicle_no and l.load_date between dateadd(day, -10, t.exit_dt) and t.exit_dt
  where regexp_like(l.mobile, '[6-9][0-9]{9}') and l.mobile not in ('6666666666', '7777777777', '8888888888', '9999999999')
    and length(l.nm) >= 4 and length(regexp_replace(v.driver_name, '[^A-Z]', '')) >= 4
    and (startswith(l.nm, regexp_replace(v.driver_name, '[^A-Z]', '')) or startswith(regexp_replace(v.driver_name, '[^A-Z]', ''), l.nm)
         or jarowinkler_similarity(l.nm, regexp_replace(v.driver_name, '[^A-Z]', '')) >= 94)
  group by 1, 2, 3
),
dm as (        -- driver master: mobile by name, only when the name is one driver
  select upper(trim(emp_name)) as nm, max(mobile::varchar) as mobile
  from V2RETAIL.BRONZE.SCM_DRIVER_MASTER group by 1 having count(*) = 1
),
pm as (select upper(replace(vehicle_no, ' ', '')) as vno, max(nullif(trim(size), '')) as size
       from V2RETAIL.BRONZE.SCM_VEHICLE_PAPER_MASTER group by 1),
gl as (         -- live GPS (track360, refreshed every few minutes). GOLD.SCM_VEHICLE_CURRENT_STATUS (the drop view's CURR_LOCATION) stopped on 17-Nov-2026
  select upper(replace(vehicle_no, ' ', '')) as vno, max(gps_at) as gps_at,
         max_by(curr_loc, gps_at) as curr_loc, max_by(latitude::float, gps_at) as lat, max_by(longitude::float, gps_at) as lon,
         max_by(upper(vehicle_status), gps_at) as vehicle_status
  from V2RETAIL.BRONZE.SCM_GPS_VEHICLE_STATUS group by 1
),
gst as (        -- store / hub / DC nearest the live GPS point
  select g.vno, min_by(f.store_code || ' - ' || f.store_name, haversine(g.lat, g.lon, f.lat, f.lon)) as pl, round(min(haversine(g.lat, g.lon, f.lat, f.lon))) as km
  from gl g cross join fz f where g.lat is not null and g.lon is not null group by 1
),
lastrd as (     -- last drop reached on the trip, for a V2 lorry without any GPS
  select vehicle_no, ship_point, exit_at, max_by(drop_cd || ' - ' || coalesce(drop_name, ''), drop_arr_at) as pl, max(drop_arr_at) as at
  from dr where drop_arr_at is not null group by 1, 2, 3
),
gnear as (      -- DC nearest the live GPS point
  select g.vno, min_by(d.store_code || ' - ' || d.store_name, haversine(g.lat, g.lon, d.lat, d.lon)) as near_dc
  from gl g cross join dc d where g.lat is not null and g.lon is not null group by 1
),
pend as (       -- pending drops in route order; leg km = from the live GPS point (first) / the previous pending drop
  select x.vehicle_no, x.ship_point, x.exit_at, x.drop_cd, x.drop_name, x.drop_exp_eff, g.gps_at::timestamp_ntz as gps_at,
         row_number() over (partition by x.vehicle_no, x.ship_point, x.exit_at order by x.drop_seq) as rn,
         haversine(coalesce(lag(x.drop_lat) over (partition by x.vehicle_no, x.ship_point, x.exit_at order by x.drop_seq), g.lat),
                   coalesce(lag(x.drop_lon) over (partition by x.vehicle_no, x.ship_point, x.exit_at order by x.drop_seq), g.lon),
                   x.drop_lat, x.drop_lon) * 1.25 as leg_km
  from dr x
  left join gl g on g.vno = x.vehicle_no
        and g.gps_at::timestamp_ntz >= dateadd(hour, -24, convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz)
  where x.drop_arrival_at is null
),
eta as (        -- day each pending drop is reached: GPS time + km so far / 500 a day, not before today; no position / coordinates -> its EXP DEL
  select p.*,
         iff(count(p.leg_km) over (partition by p.vehicle_no, p.ship_point, p.exit_at order by p.rn rows between unbounded preceding and current row) = p.rn,
             greatest(dateadd(minute, sum(p.leg_km) over (partition by p.vehicle_no, p.ship_point, p.exit_at order by p.rn rows between unbounded preceding and current row) / 500 * 1440, p.gps_at)::date, (select d from today)),
             greatest(drop_exp_eff, (select d from today))) as eta_dt
  from pend p
),
nx as (
  select vehicle_no, ship_point, exit_at,
         listagg(iff(eta_dt = (select d from today), drop_name, null), ', ') within group (order by rn)                   as td_nm,
         listagg(iff(eta_dt = (select d from today), drop_cd, null), ', ')   within group (order by rn)                   as td_cd,
         listagg(iff(eta_dt = dateadd(day, 1, (select d from today)), drop_name, null), ', ') within group (order by rn)  as tm_nm,
         listagg(iff(eta_dt = dateadd(day, 1, (select d from today)), drop_cd, null), ', ')   within group (order by rn)  as tm_cd
  from eta group by 1, 2, 3
)
select (select d from today)                                                    as updation_date,
       t.ship_point, t.sap_exit_at::date as exit_dt, e.exp_eff                                       as exp_del_dt,
       -- in transit: today - EXP DEL; unloaded: last arrival - EXP DEL (a finished trip stops counting); finished without an arrival: blank
       datediff(day, e.exp_eff, case when e.last_at is not null then e.last_at::date
                                     when b.back_at is null and t.latest_trip = 'YES' then (select d from today) end) as delay_transit_days,
       to_char(t.last_reached_at, 'YYYY-MM-DD HH24:MI')                         as hub_store_arrival_at,
       b.back_at::date                                                          as dc_loading_arrival_date,
       to_char(b.back_at, 'HH24:MI')                                            as dc_loading_arrival_time,
       null::varchar                                                            as reverse_plan,
       -- after delivery only: live GPS, else the trip's last geofence point
       iff(b.back_at is not null or t.drops_reached >= t.drops or t.latest_trip = 'NO', iff(t.latest_trip = 'YES', coalesce(gn.near_dc, nr.near_dc), nr.near_dc), null) as use_for,
       coalesce(fzs.state, sts.state, fzd.state, std.state)                     as zone,
       t.vehicle_no, t.tpt,
       coalesce(pm.size, t.lorry_size)                                          as lorry_size,
       dv.driver_name                                                           as driver_name,
       coalesce(dv.mobile, lr.mobile, dm.mobile)                                         as mob_no,
       t.trip,
       -- live GPS (place, time); else the trip's last geofence point (code - name, entry time)
       case when t.latest_trip = 'YES' and gl.curr_loc is not null then gl.curr_loc || ' (' || to_char(gl.gps_at, 'DD-Mon HH24:MI') || ')'
            when t.latest_trip = 'YES' and gs.pl is not null then iff(gs.km <= 2, 'At ', 'Near ') || gs.pl || iff(gs.km <= 2, '', ', ' || gs.km || ' km') || ' (' || to_char(gl.gps_at, 'DD-Mon HH24:MI') || ')'
            when lp.loc is not null then lp.loc || ' - ' || coalesce(fzl.store_name, '') || ' (' || to_char(lp.last_in, 'DD-Mon HH24:MI') || ')'
            when t.fleet = 'OWN' and rd.pl is not null then rd.pl || ' (SAP gate entry ' || to_char(rd.at, 'DD-Mon HH24:MI') || ')'
            when t.fleet = 'OWN' then 'Left ' || t.ship_point || ' (SAP gate exit ' || to_char(t.sap_exit_at, 'DD-Mon HH24:MI') || ')' end as curr_location,
       iff(b.back_at is not null or t.drops_reached >= t.drops or t.latest_trip = 'NO', 'REVERSE', 'IN TRANSIT') as veh_status,
       -- plans only while the lorry is out (not back at a DC)
       iff(b.back_at is null and t.latest_trip = 'YES', nullif(n.td_nm, ''), null)                        as today_unloading_plan,
       iff(b.back_at is null and t.latest_trip = 'YES', nullif(n.td_cd, ''), null)                        as today_str_hub_cd,
       iff(b.back_at is null and t.latest_trip = 'YES', nullif(n.tm_nm, ''), null)                        as tomorrow_unloading_plan,
       iff(b.back_at is null and t.latest_trip = 'YES', nullif(n.tm_cd, ''), null)                        as tomorrow_str_hub_cd,
       null::varchar                                                            as remarks,
       to_char(t.sap_exit_at, 'HH24:MI')                                        as exit_time,
       -- same rules as the silver status, on this report's EXP DEL
       iff(e.exp_eff is null, iff(e.last_at is null and (b.back_at is not null or t.latest_trip = 'NO'), 'BACK AT DC - NOT ALL UNLOADED', t.tat_status),
           case when e.last_at is null and (b.back_at is not null or t.latest_trip = 'NO')       then 'BACK AT DC - NOT ALL UNLOADED'
                when e.last_at is not null and e.last_at::date <= e.exp_eff then 'U/L DN - ON TIME'
                when e.last_at is not null                                then 'U/L DN - LATE'
                when (select d from today) > e.exp_eff                    then 'IN TRANSIT - LATE'
                when (select d from today) = e.exp_eff                    then 'IN TRANSIT - DUE TODAY'
                else 'IN TRANSIT - ON TIME' end)                                as tat_status,
       iff(e.exp_eff is null, t.delay_days,
           datediff(day, e.exp_eff, coalesce(e.last_at::date, (select d from today)))) as delay_days,
       e.exp_basis,
       t.drops, t.drops_reached, t.dest_codes, b.back_dc,
       to_char(t.first_reached_at, 'YYYY-MM-DD HH24:MI') as first_arrival_at, to_char(e.last_at, 'YYYY-MM-DD HH24:MI') as last_arrival_at, gl.vehicle_status as gps_trip_status, to_char(gl.gps_at, 'YYYY-MM-DD HH24:MI') as gps_at,
       t.round_trip_tat_days, t.bgt_days, datediff(day, t.sap_exit_at::date, e.last_at::date) as act_days,
       round(datediff('minute', t.sap_exit_at, e.last_at) / 60, 1) as transit_hrs,
       t.packets, t.qty, t.gross_value, t.gate_passes, t.fleet, t.latest_trip,
       date_trunc('month', t.sap_exit_at::date) as month_start, to_char(t.sap_exit_at::date, 'MON-YY') as month_name,
       1 as trip_cnt, t.delivered_cnt, iff(e.last_at::date <= e.exp_eff, 1, 0) as on_time_cnt,
       iff(e.last_at is not null and e.exp_eff is not null, 1, 0) as delivered_with_tat_cnt,
       iff(t.latest_trip = 'YES' and b.back_at is null and e.last_at is null and (select d from today) > e.exp_eff, 1, 0) as open_late_cnt,
       iff(t.latest_trip = 'YES' and b.back_at is null and e.last_at is null, 1, 0) as open_cnt, t.last_refreshed,
       case when b.back_at is not null or t.latest_trip = 'NO' then 'AT DC' when e.last_at is not null then 'AT HUB / STORE' else 'IN TRANSIT' end as loc_status,
       case when t.latest_trip = 'YES' and gl.curr_loc is not null then 'LIVE GPS'
            when t.latest_trip = 'YES' and gs.pl is not null then 'LIVE GPS (NEAREST)'
            when lp.loc is not null then 'GEOFENCE'
            when t.fleet = 'OWN' and rd.pl is not null then 'SAP GATE ENTRY'
            when t.fleet = 'OWN' then 'SAP GATE EXIT' end as loc_basis
from tp t
left join back     b   on b.vehicle_no = t.vehicle_no  and b.ship_point = t.ship_point  and b.exit_at = t.exit_at
left join lastpt   lp  on lp.vehicle_no = t.vehicle_no and lp.ship_point = t.ship_point and lp.exit_at = t.exit_at
left join near     nr  on nr.store_code = lp.loc
left join fz       fzl on fzl.store_code = lp.loc
left join lastst   ls  on ls.vehicle_no = t.vehicle_no and ls.ship_point = t.ship_point and ls.exit_at = t.exit_at
left join fz       fzs on fzs.store_code = ls.loc
left join st       sts on sts.store_code = ls.loc
left join lastdrop ld  on ld.vehicle_no = t.vehicle_no and ld.ship_point = t.ship_point and ld.exit_at = t.exit_at
left join pt       fzd on fzd.store_code = ld.loc
left join st       std on std.store_code = ld.loc
left join te       e   on e.vehicle_no = t.vehicle_no  and e.ship_point = t.ship_point  and e.exit_at = t.exit_at
left join nx       n   on n.vehicle_no = t.vehicle_no  and n.ship_point = t.ship_point  and n.exit_at = t.exit_at
left join drv      dv  on dv.vehicle_no = t.vehicle_no and dv.ship_point = t.ship_point and dv.exit_at = t.exit_at
left join ltrip    lr  on lr.vehicle_no = t.vehicle_no and lr.ship_point = t.ship_point and lr.exit_at = t.exit_at
left join dm           on dm.nm = dv.driver_name
left join pm           on pm.vno = t.vehicle_no
left join gl           on gl.vno = t.vehicle_no
left join gnear    gn  on gn.vno = t.vehicle_no
left join gst      gs  on gs.vno = t.vehicle_no
left join lastrd   rd  on rd.vehicle_no = t.vehicle_no and rd.ship_point = t.ship_point and rd.exit_at = t.exit_at
where t.dest_codes <> 'DIRECT-NO SITE' and t.sap_exit_at >= '2026-11-01';   -- DC dispatches to a store / hub only: no vendor / job-work lorries (28-Dec-2026, user)

-- SAFETY CHECK: stops here (live table not replaced) unless the new data is complete
execute immediate $$
declare
  n integer; mn date; mx date; bad exception (-20001, 'New VEHICLE TAT data failed the check - live table NOT replaced');
begin
  select count(*), min(EXIT_DT), max(EXIT_DT) into :n, :mn, :mx from V2RETAIL.PULSE.V_SCM_FLEET_VEHICLE_TAT where LOC_STATUS is not null or LOC_BASIS is null or LOC_BASIS is not null;
  if (n <= 196 or mn > '2026-11-05'::date or mx < '2026-12-27'::date) then raise bad; end if;
  return 'OK: ' || n || ' trips, ' || mn || ' to ' || mx;
end;
$$;

-- 4. live table, access, refresh task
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

-- 5. result
select count(*) trips, min(EXIT_DT) first_exit, max(EXIT_DT) last_exit, sum(OPEN_CNT) in_transit, sum(DELIVERED_CNT) delivered, max(LAST_REFRESHED) refreshed from V2RETAIL.PULSE.SCM_FLEET_VEHICLE_TAT_SNAP;
