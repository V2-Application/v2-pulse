-- V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT: Stores / Hubs / DCs - vehicle halts (VEHICLE HUB IN OUT layout, IST), V2Pulse SCM > FLEET MANAGEMENT,
-- report "VEHICLE IN OUT - STORE / HUB / DC (2 KM GEOFENCE)" (bi.dataset scm_store_geofence_in_out).
-- 15-Dec-2026 soumya: taken from the LIVE view (07-Dec leg logic + TRIP_SOURCE_SAP were not in this file), plus:
--   * only two DCs, DH24 + DW01: geofences DH25 / DH26 / DH30 (FARRUKH NAGAR) and DH27 (DH24's coordinates) are read as DH24
--   * a DC stay cut into pieces by GPS (DH24 -> DH25 -> DH24, or OUT and IN again within 15 min) is one halt:
--     ARRIVAL = first IN, DEPARTURE = last OUT, TOTAL HALTING TIME = the whole stay
-- 15-Dec-2026 (2): DC halts - DESTINATION = the points the truck was loaded for (SAP gate exits, else the loading trip's hubs /
--     stores) and SHIP POINT = the DC; LOADING START / LOADING END (new column) / LOADING TIME one value per loading trip;
--     GATE EXIT = every point's exit ("DM01 15-Dec 02:26 | DM03 15-Dec 03:13"); loading times of 100+ hours no longer cut to 2 digits
-- 15-Dec-2026 (3): DC halts ONE ROW PER DESTINATION (no lists in a cell): each point its own row with its own gate exit
--     and its trip's loading start / end. HALT_ID / POINT_NO / HALT_MINUTES: count visits on HALT_ID, minutes on HALT_MINUTES
-- 15-Dec-2026: SAP vehicle-number typos mapped through V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX (scm_vehicle_no_fix.sql - run it first);
--   the loading columns (lt2 / gx) now use the same zero-padded key as the rest; blank driver name / number filled from the
--   vehicle's nearest SAP trip within 3 days; AJMER-HUB (DR01) state = RAJASTHAN.
-- 15-Dec-2026 (piyush, user: "data present in SAP is missing"): SAP gate exits that no GPS halt shows are added as their own
--   rows (SAP_MATCH 'SAP ONLY - NO GPS' / 'SAP ONLY - GPS NO HALT'), arrival from SAP gate entry (BRONZE.ZGENHD), receiver
--   name from T001W; SAP gate entry is also a driver name / number fallback for GPS rows. 1-13 Dec: 4,229 of 5,556 SAP exits
--   were in no GPS halt (4,101 trucks without GPS, mostly QS SUPPLY CHAIN hub <-> store; hubs DU08 / DK05 / DL01 / DM03 /
--   DK04 and ~30 new stores have no geofence). The GPS rows above are unchanged.
-- EDIT THIS FILE, not an old copy: a CREATE OR REPLACE from an older script drops these fixes.
create or replace view V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT(
	SHIP_POINT,
	DESTINATION,
	HALTING_LOCATION,
	VEHICLE_NO,
	SIZE,
	DRIVER_NAME,
	DRIVER_NUMBER,
	ARRIVAL_IN_DATE,
	ARRIVAL_IN_TIME,
	DEPARTURE_OUT_DATE,
	DEPARTURE_OUT_TIME,
	WAIT_FOR_UNLOAD,
	UNLOADING,
	WAITING_FOR_PAPER,
	TOTAL_HALTING_TIME,
	LOADING_START,
	GATE_EXIT,
	LOADING_TIME,
	LOADING_MINUTES,
	LOCATION_TYPE,
	LOCATION_CODE,
	LOCATION_NAME,
	STATE,
	STATUS,
	MINUTES_INSIDE,
	SAP_MATCH,
	SAP_TRIP_TIME,
	IN_AT_IST,
	OUT_AT_IST,
	LOADED_AT,
	DATE_OF_EXIT,
	TRIP_SOURCE_SAP,
	LOADING_END,
	HALT_ID,
	POINT_NO,
	HALT_MINUTES
) copy grants
COMMENT='V2Pulse SCM > FLEET MANAGEMENT: vehicle halts at store / hub / DC 2 km geofences in the layout of VEHICLE HUB IN OUT NOV.xlsx. GPS IN/OUT from BRONZE.SCM_GPS_STORE_GEOFENCE_VISIT (IST). SAP ship point / destination / driver / mobile: hub dispatch to here, RDC gate exit, DC loading, loading trip, hub dispatch from here, then SAP YWM_GENR gate exits (BRONZE.ZGEHD) - see SAP_MATCH + SAP_TRIP_TIME; SAP vehicle numbers matched on letters+digits with the RTO district zero-padded. Loading start / gate exit / loading time from VEHICLE_LOADING_TRIP + RDC gate exit (DC halts). SIZE from GOLD.SCM_VEHICLE_PAPER_DAILY then BRONZE.SCM_VEHICLE_MASTER. Stays of 30+ minutes. 07-Dec-2026 leg logic: on HUB / STORE / DC halts DESTINATION = the halting location and SHIP_POINT = the previous stop of the same SAP trip (GPS), else the SAP loading point; TRIP_SOURCE_SAP = the SAP loading point. 15-Dec-2026: DH25 / DH26 / DH27 / DH30 counted as DH24 (only DCs: DH24, DW01); a DC stay split by GPS (gap 15 min or less) is one halt. Scripts store_geofence 13 + 14 (Mohit, 28-Nov) + SAP fallbacks (piyush 25/27-Nov), merged 02-Dec-2026: repo V2pulse snowflake/scm-vehicle/v_scm_vehicle_halt_in_out.sql - edit that file, not an old copy.'
 as select * from (
with v0 as (   -- 15-Dec-2026: one Farrukh Nagar DC. DH25 / DH26 / DH30 (same site) and DH27 (DH24's own coordinates) count as DH24
    select b.id, b.vehicle_no, iff(b.store_code in ('DH25', 'DH26', 'DH27', 'DH30'), 'DH24', b.store_code) store_code,
           b.in_at::timestamp_ntz in_at, b.out_at::timestamp_ntz out_at, b.minutes_inside, b.is_open, b.pings, b.loaded_at
    from V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE_VISIT b
    where not regexp_like(b.vehicle_no, '^[0-9]{10,}$')
),
v1 as (   -- 15-Dec-2026: a DC stay split by GPS (DH24 -> DH25 -> DH24, or out/in again within 15 min) is one halt
    select v0.*, iff(f.plant_type = 'DC'
               and lag(v0.store_code) over (partition by v0.vehicle_no order by v0.in_at, v0.id) = v0.store_code
               and datediff(minute, lag(v0.out_at) over (partition by v0.vehicle_no order by v0.in_at, v0.id), v0.in_at) <= 15, 0, 1) is_new
    from v0 left join V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE f on f.store_code = v0.store_code
),
v2 as (
    select v1.*, sum(is_new) over (partition by vehicle_no order by in_at, id rows unbounded preceding) grp from v1
),
vg as (   -- ARRIVAL = first IN, DEPARTURE = last OUT, halting time = the whole stay
    select min_by(id, in_at) id, vehicle_no, store_code, min(in_at) in_at, max(out_at) out_at,
           iff(count(*) = 1, max(minutes_inside), datediff(minute, min(in_at), max(out_at))) minutes_inside,
           max_by(is_open, out_at) is_open, sum(pings) pings, max(loaded_at) loaded_at
    from v2 group by vehicle_no, store_code, grp
),
v as (
    select b.id, b.vehicle_no, b.store_code, b.in_at, b.out_at, b.minutes_inside, b.is_open, b.pings, b.loaded_at,
           f.store_name, f.plant_type, f.state, upper(replace(b.vehicle_no, ' ', '')) veh_raw,
           regexp_replace(regexp_replace(upper(b.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') veh,
           max(b.out_at) over () newest_out
    from vg b
    left join V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE f on f.store_code = b.store_code
),
-- 15-Dec-2026: SAP vehicle-number typos (HR55BD4489 for HR55BC4489, HR55AV483, HE55.., RH55..) mapped to the GPS vehicle.
-- The list is V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX (snowflake/scm-vehicle/scm_vehicle_no_fix.sql), each pair checked against GPS
-- (the GPS vehicle was at that DC / hub within 6 h of the SAP trip). Every SAP source below reads its vehicle key as VKEY.
fx as (
    select sap_key, max(gps_key) gps_key from V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX group by sap_key
),
hdv as (
    select h.*, coalesce(fx.gps_key, regexp_replace(regexp_replace(upper(h.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')) vkey
    from V2RETAIL.GOLD.HUB_DISPATCH_HU h
    left join fx on fx.sap_key = regexp_replace(regexp_replace(upper(h.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')
),
gev as (
    select g.*, coalesce(fx.gps_key, regexp_replace(regexp_replace(upper(g.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')) vkey
    from V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL g
    left join fx on fx.sap_key = regexp_replace(regexp_replace(upper(g.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')
),
ltv as (
    select t.*, coalesce(fx.gps_key, regexp_replace(regexp_replace(upper(t.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')) vkey
    from V2RETAIL.GOLD.VEHICLE_LOADING_TRIP t
    left join fx on fx.sap_key = regexp_replace(regexp_replace(upper(t.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')
),
zv as (
    select z0.*, coalesce(fx.gps_key, regexp_replace(regexp_replace(upper(z0.lrno), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')) vkey
    from V2RETAIL.BRONZE.ZGEHD z0
    left join fx on fx.sap_key = regexp_replace(regexp_replace(upper(z0.lrno), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')
),
hd as (
    select vkey veh, gate_exit_no, max(hub_code) ship_point,
           listagg(distinct store_code, ', ') within group (order by store_code) dests,
           ',' || listagg(distinct store_code, ',') || ',' places, max(driver) driver, max(journey_no) mob,
           max(coalesce(try_to_timestamp_ntz(to_char(gate_exit_date) || ' ' || left(gate_exit_time, 5), 'YYYY-MM-DD HH24:MI'), gate_exit_date::timestamp_ntz)) ts
    from hdv
    where gate_exit_date >= dateadd(day, -90, current_date()) and vehicle_no is not null
    group by 1, 2
),
ge as (
    select vkey veh, gate_exit_no, max(rdc_code) ship_point,
           listagg(distinct receiving_site, ', ') within group (order by receiving_site) dests,
           ',' || listagg(distinct receiving_site, ',') || ',' places, max(driver_name) driver, max(journey_no) mob,
           max(coalesce(try_to_timestamp_ntz(to_char(exit_date) || ' ' || left(exit_time, 5), 'YYYY-MM-DD HH24:MI'), exit_date::timestamp_ntz)) ts
    from gev
    where exit_date >= dateadd(day, -90, current_date()) and vehicle_no is not null
    group by 1, 2
),
lt as (
    select vkey veh, trip_id, source ship_point,
           trim(replace(coalesce(hubs, '') || iff(coalesce(hubs, '') <> '' and coalesce(direct_stores, '') <> '', ', ', '') || coalesce(direct_stores, ''), '  ', ' ')) dests,
           ',' || replace(coalesce(source, '') || ',' || coalesce(hubs, '') || ',' || coalesce(direct_stores, '') || ',' || coalesce(all_stores, ''), ' ', '') || ',' places,
           driver, mobile mob, coalesce(loading_start, first_pgi_date_time, load_date::timestamp_ntz) ts, load_date
    from ltv
    where vehicle_no is not null
),
z as (
    select vkey veh, pcode ship_point,
           coalesce(try_to_timestamp_ntz(exdate || lpad(extime, 6, '0'), 'YYYYMMDDHH24MISS'), try_to_date(exdate, 'YYYYMMDD')::timestamp_ntz) ts,
           listagg(distinct scode, ', ') within group (order by scode) dests,
           ',' || listagg(distinct scode, ',') || ',' places,
           max(nullif(trim(drnam), '')) driver,
           max(iff(regexp_like(regexp_replace(coalesce(zjour, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'), right(regexp_replace(zjour, '[^0-9]', ''), 10), null)) mob
    from zv
    where exdate >= to_char(dateadd(day, -100, current_date()), 'YYYYMMDD')
      and nullif(trim(lrno), '') is not null and nullif(trim(pcode), '') is not null
    group by 1, 2, 3
),
c as (
    select v.id, 1 prio, 'HUB DISPATCH' src, hd.ship_point, hd.dests, hd.driver, hd.mob, hd.ts from v join hd on hd.veh = v.veh
      and hd.ts <= v.in_at and hd.ts > dateadd(day, -2, v.in_at) and contains(hd.places, ',' || v.store_code || ',')
    union all
    select v.id, 2, 'RDC GATE EXIT', ge.ship_point, ge.dests, ge.driver, ge.mob, ge.ts from v join ge on ge.veh = v.veh
      and ge.ts <= v.in_at and ge.ts > dateadd(day, -7, v.in_at) and contains(ge.places, ',' || v.store_code || ',')
    union all
    select v.id, 3, 'DC LOADING', lt.ship_point, lt.dests, lt.driver, lt.mob, lt.ts from v join lt on lt.veh = v.veh
      and v.plant_type = 'DC' and lt.ship_point = v.store_code
      and lt.ts between dateadd(hour, -6, v.in_at) and dateadd(hour, 6, v.out_at)
    union all
    select v.id, 4, 'LOADING TRIP', lt.ship_point, lt.dests, lt.driver, lt.mob, lt.ts from v join lt on lt.veh = v.veh
      and lt.ts <= dateadd(hour, 6, v.in_at) and lt.load_date >= dateadd(day, -5, v.in_at::date) and contains(lt.places, ',' || v.store_code || ',')
    union all
    select v.id, 4.5, 'HUB DISPATCH FROM HERE', hd.ship_point, hd.dests, hd.driver, hd.mob, hd.ts from v join hd on hd.veh = v.veh
      and hd.ship_point = v.store_code and hd.ts between dateadd(hour, -1, v.in_at) and dateadd(hour, 12, v.out_at)
    union all
    select v.id, 5, 'YWM_GENR TO HERE', z.ship_point, z.dests, z.driver, z.mob, z.ts from v join z on z.veh = v.veh
      and z.ts <= v.in_at and z.ts > dateadd(day, -7, v.in_at) and contains(z.places, ',' || v.store_code || ',')
    union all
    select v.id, 6, 'YWM_GENR FROM HERE', z.ship_point, z.dests, z.driver, z.mob, z.ts from v join z on z.veh = v.veh
      and z.ship_point = v.store_code and z.ts between dateadd(hour, -1, v.in_at) and dateadd(hour, 12, v.out_at)
    union all
    select v.id, 7, 'YWM_GENR TRIP ON ROAD', z.ship_point, z.dests, z.driver, z.mob, z.ts from v join z on z.veh = v.veh
      and z.ts <= v.in_at and z.ts > dateadd(day, -3, v.in_at)
),
best as (
    select * from c qualify row_number() over (partition by id order by prio, iff(prio in (4.5, 6), -date_part(epoch_second, ts), date_part(epoch_second, ts)) desc) = 1
),
bx as (
    select b.id, z.ts exit_ts, z.driver, z.mob
    from best b join v on v.id = b.id
    join z on z.veh = v.veh and z.ship_point = b.ship_point and z.ts between dateadd(hour, -1, b.ts) and dateadd(hour, 72, b.ts)
    qualify row_number() over (partition by b.id order by z.ts) = 1
),
vm as (
    select upper(replace(vehicle_no, ' ', '')) veh, max(vehicle_size) vehicle_size from V2RETAIL.BRONZE.SCM_VEHICLE_MASTER group by 1
),
pm as (
    select upper(replace("VEHICLE_NO", ' ', '')) veh, "SIZE"::varchar paper_size
    from V2RETAIL.GOLD.SCM_VEHICLE_PAPER_DAILY
    where "VEHICLE_NO" is not null and nullif(trim("SIZE"::varchar), '') is not null
    qualify row_number() over (partition by upper(replace("VEHICLE_NO", ' ', '')) order by "AS_OF_DATE" desc nulls last) = 1
),
lt2 as (
    select vkey veh, source, loading_start,
           lead(loading_start) over (partition by vkey, source order by loading_start) next_start
    from ltv where loading_start is not null and vehicle_no is not null
),
gx as (
    select vkey veh, rdc_code,
           try_to_timestamp_ntz(to_char(exit_date, 'YYYY-MM-DD') || ' ' || left(exit_time, 5), 'YYYY-MM-DD HH24:MI') exit_ts
    from gev where exit_date >= dateadd(day, -90, current_date()) and vehicle_no is not null
),
ldt as (
    select v.id, lt2.loading_start, min(gx.exit_ts) exit_ts
    from v
    join lt2 on lt2.veh = v.veh and lt2.source = v.store_code and lt2.loading_start between v.in_at and v.out_at
    left join gx on gx.veh = lt2.veh and gx.rdc_code = lt2.source and gx.exit_ts >= lt2.loading_start
         and gx.exit_ts <= dateadd(hour, 24, lt2.loading_start)
    group by v.id, lt2.loading_start
),
ld as (
    select id, min(loading_start) loading_start, exit_ts
    from ldt
    group by id, exit_ts
    qualify row_number() over (partition by id order by exit_ts desc nulls last, min(loading_start) desc) = 1
),
-- 15-Dec-2026: DC halts - ONE ROW PER DESTINATION: every point the truck was loaded for gets its own row with its own
-- gate exit, the loading start / end of its trip and loading time = trip loading start to that point's gate exit
gxe as (   -- one row per SAP gate exit (a receiving hub / store) from a DC
    select vkey veh, rdc_code, gate_exit_no,
           max(receiving_site) site,
           min(try_to_timestamp_ntz(to_char(exit_date, 'YYYY-MM-DD') || ' ' || left(exit_time, 5), 'YYYY-MM-DD HH24:MI')) ts
    from gev
    where exit_date >= dateadd(day, -90, current_date()) and vehicle_no is not null and nullif(trim(receiving_site), '') is not null
    group by 1, 2, 3
),
ltt as (   -- loading trips started at this DC during the halt (vehicle key with the RTO district zero-padded)
    select v.id, t.trip_id, t.loading_start, t.loading_end,
           coalesce(t.hubs, '') || ',' || coalesce(t.direct_stores, '') dest
    from v
    join ltv t
      on t.vkey = v.veh
     and t.source = v.store_code and t.loading_start >= dateadd(hour, -1, v.in_at)
     -- still inside (GPS data ends before the loading): any loading in the next 24 h belongs to this halt
     and t.loading_start <= dateadd(hour, iff(v.is_open, 24, 1), v.out_at)
    where v.plant_type = 'DC'
),
gxa as (   -- gate exits inside the halt (still inside: any later exit; left: up to 2 h after GPS OUT), each with the trip it belongs to
    select v.id, g.site, g.ts, l.trip_id, l.loading_start, l.loading_end
    from v
    join gxe g on g.veh = v.veh and g.rdc_code = v.store_code and g.ts >= v.in_at and (v.is_open or g.ts <= dateadd(hour, 2, v.out_at))
    left join ltt l on l.id = v.id and l.loading_start <= g.ts and g.ts <= dateadd(hour, 24, coalesce(l.loading_end, l.loading_start))
    where v.plant_type = 'DC'
    qualify row_number() over (partition by v.id, g.gate_exit_no order by l.loading_start desc nulls last) = 1
),
gxp as (   -- one per destination (a point exited twice keeps its last exit)
    select id, site, max(ts) ts, max_by(trip_id, ts) trip_id, max_by(loading_start, ts) loading_start, max_by(loading_end, ts) loading_end
    from gxa group by id, site
),
ltp as (   -- points of a loading trip that have no gate exit yet (trip hubs / direct stores)
    select l.id, trim(s.value)::varchar site, null::timestamp_ntz ts, l.trip_id, l.loading_start, l.loading_end
    from ltt l, lateral split_to_table(l.dest, ',') s
    where trim(s.value) <> ''
      and not exists (select 1 from gxp x where x.id = l.id and x.site = trim(s.value))
),
nsc as (   -- a loading trip at this DC in the stay that SAP has no scan times for (loading start / end empty in the source)
    select distinct v.id
    from v
    join ltv t
      on t.vkey = v.veh
     and t.source = v.store_code and t.loading_start is null
     and coalesce(t.first_pgi_date_time, t.load_date::timestamp_ntz) between dateadd(hour, -1, v.in_at) and dateadd(hour, iff(v.is_open, 24, 1), v.out_at)
    where v.plant_type = 'DC'
),
pts as (
    select u.*, row_number() over (partition by id order by coalesce(ts, loading_end, loading_start), site) point_no
    from (select id, site, ts, trip_id, loading_start, loading_end from gxp
          union
          select id, site, ts, trip_id, loading_start, loading_end from ltp) u
),
-- 07-Dec-2026 leg logic: earlier halts (30+ min) of the same vehicle at another location within 3 days
prevs as (
    select h.id, p.store_code, p.in_at,
           iff(b.id is not null and b.prio not in (3, 4.5, 6) and b.ship_point <> h.store_code
               and (p.store_code = b.ship_point or contains(',' || replace(coalesce(b.dests, ''), ' ', '') || ',', ',' || p.store_code || ',')), 1, 0) planned
    from v h
    join v p on p.veh = h.veh and p.minutes_inside >= 30 and p.store_code <> h.store_code
         and p.in_at < h.in_at and p.in_at >= dateadd(day, iff(h.plant_type = 'DC', -7, -3), h.in_at)
    left join best b on b.id = h.id
    where h.plant_type in ('HUB', 'STORE', 'DC') and h.minutes_inside >= 30
),
src_planned as (select id, store_code from prevs where planned = 1 qualify row_number() over (partition by id order by in_at desc) = 1),
src_any as (select id, store_code from prevs qualify row_number() over (partition by id order by in_at desc) = 1),
-- 15-Dec-2026: driver name / number still blank -> the same vehicle's nearest SAP trip (any source) within 3 days of the arrival;
-- the number prefers a trip with the same driver name
-- 15-Dec-2026 (piyush): SAP gate ENTRY at the receiver (BRONZE.ZGENHD, YWM_GENR's entry side) - one row per entry document
gen as (
    select e.edocno, e.sdocno, upper(trim(e.eplant)) eplant, upper(trim(e.ssite)) ssite,
           try_to_timestamp_ntz(e.edate || lpad(e.etime, 6, '0'), 'YYYYMMDDHH24MISS') ts,
           nullif(trim(e.drnam), '') driver, e.zjour mob,
           coalesce(fx.gps_key, regexp_replace(regexp_replace(upper(e.vehno), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')) vkey
    from V2RETAIL.BRONZE.ZGENHD e
    left join fx on fx.sap_key = regexp_replace(regexp_replace(upper(e.vehno), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3')
    where e.edate >= to_char(dateadd(day, -100, current_date()), 'YYYYMMDD') and nullif(trim(e.vehno), '') is not null
      and coalesce(trim(e.delet), '') = ''
),
dsv as (
    select veh, ts, nullif(trim(driver), '') driver,
           iff(regexp_like(regexp_replace(coalesce(mob, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'), right(regexp_replace(mob, '[^0-9]', ''), 10), null) mob
    from (select veh, ts, driver, mob from lt union all select veh, ts, driver, mob from z
          union all select veh, ts, driver, mob from ge union all select veh, ts, driver, mob from hd)
    where ts is not null
),
-- 15-Dec-2026 (piyush): still blank after that -> the vehicle's nearest SAP gate ENTRY within 3 days (fills blanks only)
den as (
    select v.id, g.driver,
           iff(regexp_like(regexp_replace(coalesce(g.mob, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'), right(regexp_replace(g.mob, '[^0-9]', ''), 10), null) mob
    from v join gen g on g.vkey = v.veh and (g.driver is not null or regexp_like(regexp_replace(coalesce(g.mob, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'))
     and g.ts between dateadd(day, -3, v.in_at) and dateadd(day, 3, v.in_at)
    qualify row_number() over (partition by v.id order by abs(datediff(minute, g.ts, v.in_at))) = 1
),
dn as (
    select v.id, d.driver
    from v join dsv d on d.veh = v.veh and d.driver is not null and upper(d.driver) <> upper(v.vehicle_no)
     and d.ts between dateadd(day, -3, v.in_at) and dateadd(day, 3, v.in_at)
    qualify row_number() over (partition by v.id order by abs(datediff(minute, d.ts, v.in_at))) = 1
),
dm as (
    select v.id, d.mob
    from v join dsv d on d.veh = v.veh and d.mob is not null
     and d.ts between dateadd(day, -3, v.in_at) and dateadd(day, 3, v.in_at)
    left join best b on b.id = v.id
    left join bx on bx.id = v.id
    left join dn on dn.id = v.id
    qualify row_number() over (partition by v.id order by
        iff(upper(d.driver) = upper(coalesce(nullif(trim(b.driver), ''), bx.driver, dn.driver)), 0, 1), abs(datediff(minute, d.ts, v.in_at))) = 1
),
gout as (   -- the GPS halts (one row per halt / DC destination) - unchanged; SAP-only trips are added below
select
    -- 07-Dec-2026 leg logic (HUB / STORE / DC halts): source = previous stop of this trip, destination = this halt
    -- 15-Dec-2026: a DC halt where the truck was loaded / gate-exited ships FROM the DC
    case when v.plant_type = 'DC' and pts.id is not null then v.store_code
         when v.plant_type in ('HUB', 'STORE', 'DC') then
             iff(b.id is null or b.prio in (3, 4.5, 6) or b.ship_point = v.store_code,
                 coalesce(sa.store_code, nullif(b.ship_point, v.store_code)),
                 coalesce(sp.store_code, nullif(b.ship_point, v.store_code)))
         else b.ship_point end                                         as ship_point,
    -- 15-Dec-2026: loaded at a DC = ONE point per row (SAP gate exit, else the loading trip's hub / store)
    case when v.plant_type = 'DC' then coalesce(pts.site, v.store_code)
         when v.plant_type in ('HUB', 'STORE') then v.store_code
         else b.dests end                                              as destination,
    v.store_code || ' - ' || coalesce(v.store_name, '')                as halting_location,
    v.vehicle_no                                                       as vehicle_no,
    coalesce(pm.paper_size, vm.vehicle_size)                           as size,
    coalesce(nullif(trim(b.driver), ''), bx.driver, dn.driver, den.driver) as driver_name,
    coalesce(iff(regexp_like(regexp_replace(coalesce(b.mob, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'),
        right(regexp_replace(b.mob, '[^0-9]', ''), 10), null), bx.mob, dm.mob, den.mob) as driver_number,
    v.in_at::date                                                      as arrival_in_date,
    to_char(v.in_at, 'HH24:MI')                                        as arrival_in_time,
    iff(v.is_open, null, v.out_at::date)                               as departure_out_date,
    iff(v.is_open, null, to_char(v.out_at, 'HH24:MI'))                 as departure_out_time,
    null::varchar                                                      as wait_for_unload,
    null::varchar                                                      as unloading,
    null::varchar                                                      as waiting_for_paper,
    iff(v.minutes_inside < 600, '0', '') || floor(v.minutes_inside / 60)::string || ':' || lpad(mod(v.minutes_inside, 60)::string, 2, '0') as total_halting_time,
    -- 15-Dec-2026: this row's point - its trip's loading start / end, its own gate exit, loading time = trip start to its gate exit
    -- 15-Dec-2026: a DC row loaded / gate-exited in SAP but without scan times says NO SCAN IN SAP; not loaded in the stay = blank
    coalesce(iff(pts.id is not null, to_char(pts.loading_start, 'DD-Mon HH24:MI'), to_char(ld.loading_start, 'DD-Mon HH24:MI')),
             iff(v.plant_type = 'DC' and (pts.id is not null or nsc.id is not null), 'NO SCAN IN SAP', null)) as loading_start,
    iff(pts.id is not null, to_char(pts.ts, 'DD-Mon HH24:MI'), to_char(ld.exit_ts, 'DD-Mon HH24:MI')) as gate_exit,
    iff(pts.id is not null, iff(pts.ts >= pts.loading_start, iff(datediff(minute, pts.loading_start, pts.ts) < 600, '0', '') || floor(datediff(minute, pts.loading_start, pts.ts) / 60)::string || ':' || lpad(mod(datediff(minute, pts.loading_start, pts.ts), 60)::string, 2, '0'), null),
        iff(ld.exit_ts >= ld.loading_start, iff(datediff(minute, ld.loading_start, ld.exit_ts) < 600, '0', '') || floor(datediff(minute, ld.loading_start, ld.exit_ts) / 60)::string || ':' || lpad(mod(datediff(minute, ld.loading_start, ld.exit_ts), 60)::string, 2, '0'), null))             as loading_time,
    iff(pts.id is not null, iff(pts.ts >= pts.loading_start, datediff(minute, pts.loading_start, pts.ts), null),
        iff(ld.exit_ts >= ld.loading_start, datediff(minute, ld.loading_start, ld.exit_ts), null))              as loading_minutes,
    v.plant_type                                                       as location_type,
    v.store_code                                                       as location_code,
    v.store_name                                                       as location_name,
    coalesce(v.state, iff(v.store_code = 'DR01', 'RAJASTHAN', null))   as state,          -- 15-Dec-2026: AJMER-HUB has no state in the geofence list
    case when not v.is_open then 'LEFT'
         when v.out_at >= dateadd(hour, -2, v.newest_out) then 'NOT LEFT YET (data till ' || to_char(v.newest_out, 'DD-Mon HH24:MI') || ')'
         else 'GPS STOPPED INSIDE' end                                 as status,
    v.minutes_inside                                                   as minutes_inside,
    coalesce(b.src, 'NO SAP MATCH')                                    as sap_match,
    b.ts                                                               as sap_trip_time,
    v.in_at                                                            as in_at_ist,
    v.out_at                                                           as out_at_ist,
    v.loaded_at                                                        as loaded_at,
    coalesce(bx.exit_ts, iff(b.prio in (2, 4.5, 5, 6, 7), b.ts, null))::date as date_of_exit,
    b.ship_point                                                       as trip_source_sap,
    coalesce(to_char(pts.loading_end, 'DD-Mon HH24:MI'),
             iff(v.plant_type = 'DC' and (pts.id is not null or nsc.id is not null), 'NO SCAN IN SAP', null)) as loading_end,
    v.id                                                               as halt_id,        -- one per halt: count visits on this
    coalesce(pts.point_no, 1)                                          as point_no,       -- 1, 2, 3 .. destinations of one halt
    iff(coalesce(pts.point_no, 1) = 1, v.minutes_inside, null)         as halt_minutes    -- minutes once per halt: sum / avg on this
from v
left join best b on b.id = v.id
left join bx on bx.id = v.id
left join vm on vm.veh = v.veh_raw
left join pm on pm.veh = v.veh_raw
left join ld on ld.id = v.id
left join pts on pts.id = v.id
left join nsc on nsc.id = v.id
left join src_planned sp on sp.id = v.id
left join src_any sa on sa.id = v.id
left join dn on dn.id = v.id
left join dm on dm.id = v.id
left join den on den.id = v.id
),
-- ============================================================================================================================
-- 15-Dec-2026 (piyush): SAP trips the GPS halts do not show. Every SAP gate exit (YWM_GENR, BRONZE.ZGEHD) since the first GPS
-- day that has no GPS halt of the same vehicle at the sender (around the exit) or at the receiver (within 7 days after) becomes
-- ONE row at the RECEIVER: SHIP POINT = sender (PCODE), DESTINATION / HALTING LOCATION = receiver (SCODE, name from T001W when
-- it has no geofence), ARRIVAL = SAP gate entry at the receiver (BRONZE.ZGENHD, SDOCNO = exit DOCNO2), DEPARTURE = the
-- vehicle's next SAP gate exit from the receiver (3 days), GATE EXIT = the exit from the sender, LOADING START / END / TIME =
-- the SAP loading trip at a DC sender. SAP_MATCH 'SAP ONLY - NO GPS' (vehicle has no GPS feed: mostly QS SUPPLY CHAIN hub
-- <-> store trucks) or 'SAP ONLY - GPS NO HALT' (GPS vehicle, but no halt: GPS silent / location without geofence such as
-- DU08, DK05, DL01, DM03, DK04 and new stores). HALT_ID = 10^12 + hash of the exit document (never a GPS id).
-- ============================================================================================================================
gk as (   -- GPS halts in the output, vehicle key for the coverage check
    select regexp_replace(regexp_replace(upper(vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') vkey,
           location_code, in_at_ist, coalesce(out_at_ist, '2099-01-01'::timestamp_ntz) out_at
    from gout where minutes_inside >= 30
    group by 1, 2, 3, 4
),
gpsv as (select distinct veh from v),
sx as (   -- one row per SAP gate exit document and receiver
    select z0.docno2, upper(trim(z0.pcode)) pcode, upper(trim(z0.scode)) scode, max(z0.lrno) lrno, max(z0.vkey) vkey,
           max(nullif(trim(z0.drnam), '')) driver, max(z0.zjour) mob, max(z0.extract_date) extract_date,
           min(coalesce(try_to_timestamp_ntz(z0.exdate || lpad(z0.extime, 6, '0'), 'YYYYMMDDHH24MISS'), try_to_date(z0.exdate, 'YYYYMMDD')::timestamp_ntz)) ts
    from zv z0
    where z0.exdate >= to_char((select min(in_at) from v)::date, 'YYYYMMDD')
      and nullif(trim(z0.lrno), '') is not null and nullif(trim(z0.pcode), '') is not null and nullif(trim(z0.scode), '') is not null
      and upper(trim(z0.pcode)) <> upper(trim(z0.scode))
    group by 1, 2, 3
),
sx1 as (select sx.*, iff(sx.pcode in ('DH25', 'DH26', 'DH27', 'DH30'), 'DH24', sx.pcode) pc, iff(sx.scode in ('DH25', 'DH26', 'DH27', 'DH30'), 'DH24', sx.scode) sc from sx),
cov as (   -- exits the GPS halts already show (same test as the 15-Dec comparison)
    select sx1.docno2, sx1.scode from sx1 join gk on gk.vkey = sx1.vkey and gk.location_code = sx1.pc
       and gk.in_at_ist <= dateadd(hour, 2, sx1.ts) and gk.out_at >= dateadd(hour, -6, sx1.ts)
    union
    select sx1.docno2, sx1.scode from sx1 join gk on gk.vkey = sx1.vkey and gk.location_code = sx1.sc
       and gk.in_at_ist between sx1.ts and dateadd(day, 7, sx1.ts)
),
sm as (select sx1.* from sx1 where not exists (select 1 from cov where cov.docno2 = sx1.docno2 and cov.scode = sx1.scode)),
sen as (   -- SAP gate entry at the receiver for this exit
    select sm.docno2, sm.scode, min(g.ts) entry_ts, max(g.driver) driver, max(g.mob) mob
    from sm join gen g on g.sdocno = sm.docno2 and g.eplant = sm.scode
    group by 1, 2
),
sdep as (   -- the vehicle's next SAP gate exit from the receiver
    select sm.docno2, sm.scode, min(z.ts) dep_ts
    from sm left join sen on sen.docno2 = sm.docno2 and sen.scode = sm.scode
    join z on z.veh = sm.vkey and z.ship_point = sm.scode
     and z.ts > coalesce(sen.entry_ts, sm.ts) and z.ts <= dateadd(day, 3, coalesce(sen.entry_ts, sm.ts))
    group by 1, 2
),
sld as (   -- SAP loading trip at a DC sender, started within 24 h before the exit
    select sm.docno2, sm.scode, max(t.loading_start) loading_start, max_by(t.loading_end, t.loading_start) loading_end
    from sm join ltv t on t.vkey = sm.vkey and t.source = sm.pc and t.loading_start between dateadd(hour, -24, sm.ts) and sm.ts
    group by 1, 2
),
geo as (select store_code, max(store_name) store_name, max(plant_type) plant_type, max(state) state from V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE group by 1),
w1 as (select upper(trim(werks)) werks, max(name1) name1, max(regio) regio from V2RETAIL.BRONZE.T001W group by 1),
rst as (   -- SAP region -> state name, from the geofenced plants of that region
    select w1.regio, mode(geo.state) state from w1 join geo on geo.store_code = w1.werks where geo.state is not null group by 1
),
sr as (
    select sm.*, sen.entry_ts, sdep.dep_ts, sld.loading_start, sld.loading_end,
           coalesce(sm.driver, sen.driver) drv,
           coalesce(iff(regexp_like(regexp_replace(coalesce(sm.mob, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'), right(regexp_replace(sm.mob, '[^0-9]', ''), 10), null),
                    iff(regexp_like(regexp_replace(coalesce(sen.mob, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'), right(regexp_replace(sen.mob, '[^0-9]', ''), 10), null)) mobn,
           coalesce(geo.store_name, w1.name1) rname,
           case when sm.sc in ('DH24', 'DW01') then 'DC' when geo.plant_type is not null then geo.plant_type
                when w1.name1 ilike '%HUB%' or w1.name1 ilike '%RDC%' then 'HUB' else 'STORE' end rtype,
           coalesce(geo.state, rst.state, iff(sm.sc = 'DR01', 'RAJASTHAN', null)) rstate,
           iff(sen.entry_ts is not null and sdep.dep_ts is not null, datediff(minute, sen.entry_ts, sdep.dep_ts), null) mins,
           iff(gpsv.veh is null, 'SAP ONLY - NO GPS', 'SAP ONLY - GPS NO HALT') smatch
    from sm
    left join sen on sen.docno2 = sm.docno2 and sen.scode = sm.scode
    left join sdep on sdep.docno2 = sm.docno2 and sdep.scode = sm.scode
    left join sld on sld.docno2 = sm.docno2 and sld.scode = sm.scode
    left join geo on geo.store_code = sm.sc
    left join w1 on w1.werks = sm.scode
    left join rst on rst.regio = w1.regio
    left join gpsv on gpsv.veh = sm.vkey
),
sout as (
select
    sr.pcode                                                          as ship_point,
    sr.scode                                                          as destination,
    sr.scode || ' - ' || coalesce(sr.rname, '')                       as halting_location,
    sr.lrno                                                           as vehicle_no,
    coalesce(pm.paper_size, vm.vehicle_size)                          as size,
    sr.drv                                                            as driver_name,
    sr.mobn                                                           as driver_number,
    sr.entry_ts::date                                                 as arrival_in_date,
    to_char(sr.entry_ts, 'HH24:MI')                                   as arrival_in_time,
    sr.dep_ts::date                                                   as departure_out_date,
    to_char(sr.dep_ts, 'HH24:MI')                                     as departure_out_time,
    null::varchar                                                     as wait_for_unload,
    null::varchar                                                     as unloading,
    null::varchar                                                     as waiting_for_paper,
    iff(sr.mins is null, null, iff(sr.mins < 600, '0', '') || floor(sr.mins / 60)::string || ':' || lpad(mod(sr.mins, 60)::string, 2, '0')) as total_halting_time,
    to_char(sr.loading_start, 'DD-Mon HH24:MI')                       as loading_start,
    to_char(sr.ts, 'DD-Mon HH24:MI')                                  as gate_exit,
    iff(sr.ts >= sr.loading_start, iff(datediff(minute, sr.loading_start, sr.ts) < 600, '0', '') || floor(datediff(minute, sr.loading_start, sr.ts) / 60)::string || ':' || lpad(mod(datediff(minute, sr.loading_start, sr.ts), 60)::string, 2, '0'), null) as loading_time,
    iff(sr.ts >= sr.loading_start, datediff(minute, sr.loading_start, sr.ts), null) as loading_minutes,
    sr.rtype                                                          as location_type,
    sr.scode                                                          as location_code,
    sr.rname                                                          as location_name,
    sr.rstate                                                         as state,
    case when sr.dep_ts is not null then 'LEFT (SAP GATE EXIT)'
         when sr.entry_ts is not null then 'ARRIVED (SAP GATE ENTRY)'
         else 'NO SAP GATE ENTRY YET' end                             as status,
    sr.mins                                                           as minutes_inside,
    sr.smatch                                                         as sap_match,
    sr.ts                                                             as sap_trip_time,
    sr.entry_ts                                                       as in_at_ist,
    sr.dep_ts                                                         as out_at_ist,
    try_to_timestamp_ntz(sr.extract_date::varchar)                    as loaded_at,
    sr.ts::date                                                       as date_of_exit,
    sr.pcode                                                          as trip_source_sap,
    to_char(sr.loading_end, 'DD-Mon HH24:MI')                         as loading_end,
    1000000000000 + mod(abs(hash(sr.docno2, sr.scode)), 1000000000000) as halt_id,
    1                                                                 as point_no,
    sr.mins                                                           as halt_minutes
from sr
left join vm on vm.veh = upper(replace(sr.lrno, ' ', ''))
left join pm on pm.veh = upper(replace(sr.lrno, ' ', ''))
)
select * from gout where minutes_inside >= 30
union all
select * from sout);
