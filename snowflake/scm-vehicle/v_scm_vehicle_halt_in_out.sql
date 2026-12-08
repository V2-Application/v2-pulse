-- V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT: Stores - vehicle halts (VEHICLE HUB IN OUT layout, IST), V2Pulse SCM > FLEET MANAGEMENT.
-- 02-Dec-2026 piyush: Mohit's 28-Nov-2026 08:55 version (loading start / gate exit / loading time, query 01c8b46d-0002-60ed-000e-3b6e07d9c056)
-- re-merged with the SAP fallbacks his copy did not have (27-Nov query 01c8aec8-0002-60e7-000e-3b6e07c5efce):
--   * vehicle key = letters+digits with the RTO district zero-padded (GPS DL1LAR8251 = SAP DL01LAR8251) for the SAP matches
--   * prio 4.5 HUB DISPATCH FROM HERE, prio 5-7 SAP YWM_GENR gate exits (BRONZE.ZGEHD): TO HERE / FROM HERE / TRIP ON ROAD
--   * driver / mobile filled from the YWM_GENR exit of the matched trip when the match has none; DATE_OF_EXIT (last column)
-- Mohit's loading columns (lt2 / gx / ldt / ld) and SIZE keep his exact vehicle key (veh_raw), unchanged.
-- EDIT THIS FILE, not an old copy: a CREATE OR REPLACE from an older script drops these matches (happened 26-Nov and 28-Nov).
create or replace view V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT(
	SHIP_POINT, DESTINATION, HALTING_LOCATION, VEHICLE_NO, SIZE, DRIVER_NAME, DRIVER_NUMBER, ARRIVAL_IN_DATE, ARRIVAL_IN_TIME,
	DEPARTURE_OUT_DATE, DEPARTURE_OUT_TIME, WAIT_FOR_UNLOAD, UNLOADING, WAITING_FOR_PAPER, TOTAL_HALTING_TIME, LOADING_START,
	GATE_EXIT, LOADING_TIME, LOADING_MINUTES, LOCATION_TYPE, LOCATION_CODE, LOCATION_NAME, STATE, STATUS, MINUTES_INSIDE,
	SAP_MATCH, SAP_TRIP_TIME, IN_AT_IST, OUT_AT_IST, LOADED_AT, DATE_OF_EXIT
) copy grants
COMMENT='V2Pulse SCM > FLEET MANAGEMENT: vehicle halts at store / hub / DC 2 km geofences in the layout of VEHICLE HUB IN OUT NOV.xlsx. GPS IN/OUT from BRONZE.SCM_GPS_STORE_GEOFENCE_VISIT (IST). SAP ship point / destination / driver / mobile: hub dispatch to here, RDC gate exit, DC loading, loading trip, hub dispatch from here, then SAP YWM_GENR gate exits (BRONZE.ZGEHD) - see SAP_MATCH + SAP_TRIP_TIME; SAP vehicle numbers matched on letters+digits with the RTO district zero-padded. Loading start / gate exit / loading time from VEHICLE_LOADING_TRIP + RDC gate exit (DC halts). SIZE from GOLD.SCM_VEHICLE_PAPER_DAILY then BRONZE.SCM_VEHICLE_MASTER. Stays of 30+ minutes. Scripts store_geofence 13 + 14 (Mohit, 28-Nov) + SAP fallbacks (piyush 25/27-Nov), merged 02-Dec-2026: repo V2pulse snowflake/scm-vehicle/v_scm_vehicle_halt_in_out.sql - edit that file, not an old copy.'
 as select * from (
with v as (
    select b.id, b.vehicle_no, b.store_code, b.in_at::timestamp_ntz in_at, b.out_at::timestamp_ntz out_at, b.minutes_inside, b.is_open, b.pings, b.loaded_at,
           f.store_name, f.plant_type, f.state, upper(replace(b.vehicle_no, ' ', '')) veh_raw,
           regexp_replace(regexp_replace(upper(b.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') veh,
           max(b.out_at) over () newest_out
    from V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE_VISIT b
    left join V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE f on f.store_code = b.store_code
    where not regexp_like(b.vehicle_no, '^[0-9]{10,}$')
),
hd as (
    select regexp_replace(regexp_replace(upper(vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') veh, gate_exit_no, max(hub_code) ship_point,
           listagg(distinct store_code, ', ') within group (order by store_code) dests,
           ',' || listagg(distinct store_code, ',') || ',' places, max(driver) driver, max(journey_no) mob,
           max(coalesce(try_to_timestamp_ntz(to_char(gate_exit_date) || ' ' || left(gate_exit_time, 5), 'YYYY-MM-DD HH24:MI'), gate_exit_date::timestamp_ntz)) ts
    from V2RETAIL.GOLD.HUB_DISPATCH_HU
    where gate_exit_date >= dateadd(day, -90, current_date()) and vehicle_no is not null
    group by 1, 2
),
ge as (
    select regexp_replace(regexp_replace(upper(vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') veh, gate_exit_no, max(rdc_code) ship_point,
           listagg(distinct receiving_site, ', ') within group (order by receiving_site) dests,
           ',' || listagg(distinct receiving_site, ',') || ',' places, max(driver_name) driver, max(journey_no) mob,
           max(coalesce(try_to_timestamp_ntz(to_char(exit_date) || ' ' || left(exit_time, 5), 'YYYY-MM-DD HH24:MI'), exit_date::timestamp_ntz)) ts
    from V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL
    where exit_date >= dateadd(day, -90, current_date()) and vehicle_no is not null
    group by 1, 2
),
lt as (
    select regexp_replace(regexp_replace(upper(vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') veh, trip_id, source ship_point,
           trim(replace(coalesce(hubs, '') || iff(coalesce(hubs, '') <> '' and coalesce(direct_stores, '') <> '', ', ', '') || coalesce(direct_stores, ''), '  ', ' ')) dests,
           ',' || replace(coalesce(source, '') || ',' || coalesce(hubs, '') || ',' || coalesce(direct_stores, '') || ',' || coalesce(all_stores, ''), ' ', '') || ',' places,
           driver, mobile mob, coalesce(loading_start, first_pgi_date_time, load_date::timestamp_ntz) ts, load_date
    from V2RETAIL.GOLD.VEHICLE_LOADING_TRIP
    where vehicle_no is not null
),
z as (
    select regexp_replace(regexp_replace(upper(lrno), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') veh, pcode ship_point,
           coalesce(try_to_timestamp_ntz(exdate || lpad(extime, 6, '0'), 'YYYYMMDDHH24MISS'), try_to_date(exdate, 'YYYYMMDD')::timestamp_ntz) ts,
           listagg(distinct scode, ', ') within group (order by scode) dests,
           ',' || listagg(distinct scode, ',') || ',' places,
           max(nullif(trim(drnam), '')) driver,
           max(iff(regexp_like(regexp_replace(coalesce(zjour, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'), right(regexp_replace(zjour, '[^0-9]', ''), 10), null)) mob
    from V2RETAIL.BRONZE.ZGEHD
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
    select upper(replace(vehicle_no, ' ', '')) veh, source, loading_start,
           lead(loading_start) over (partition by upper(replace(vehicle_no, ' ', '')), source order by loading_start) next_start
    from V2RETAIL.GOLD.VEHICLE_LOADING_TRIP where loading_start is not null and vehicle_no is not null
),
gx as (
    select upper(replace(vehicle_no, ' ', '')) veh, rdc_code,
           try_to_timestamp_ntz(to_char(exit_date, 'YYYY-MM-DD') || ' ' || left(exit_time, 5), 'YYYY-MM-DD HH24:MI') exit_ts
    from V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL where exit_date >= dateadd(day, -90, current_date()) and vehicle_no is not null
),
ldt as (
    select v.id, lt2.loading_start, min(gx.exit_ts) exit_ts
    from v
    join lt2 on lt2.veh = v.veh_raw and lt2.source = v.store_code and lt2.loading_start between v.in_at and v.out_at
    left join gx on gx.veh = lt2.veh and gx.rdc_code = lt2.source and gx.exit_ts >= lt2.loading_start
         and gx.exit_ts <= dateadd(hour, 24, lt2.loading_start)
    group by v.id, lt2.loading_start
),
ld as (
    select id, min(loading_start) loading_start, exit_ts
    from ldt
    group by id, exit_ts
    qualify row_number() over (partition by id order by exit_ts desc nulls last, min(loading_start) desc) = 1
)
select
    b.ship_point                                                       as ship_point,
    b.dests                                                            as destination,
    v.store_code || ' - ' || coalesce(v.store_name, '')                as halting_location,
    v.vehicle_no                                                       as vehicle_no,
    coalesce(pm.paper_size, vm.vehicle_size)                           as size,
    coalesce(nullif(trim(b.driver), ''), bx.driver)                    as driver_name,
    coalesce(iff(regexp_like(regexp_replace(coalesce(b.mob, ''), '[^0-9]', ''), '^(91)?[6-9][0-9]{9}$'),
        right(regexp_replace(b.mob, '[^0-9]', ''), 10), null), bx.mob) as driver_number,
    v.in_at::date                                                      as arrival_in_date,
    to_char(v.in_at, 'HH24:MI')                                        as arrival_in_time,
    iff(v.is_open, null, v.out_at::date)                               as departure_out_date,
    iff(v.is_open, null, to_char(v.out_at, 'HH24:MI'))                 as departure_out_time,
    null::varchar                                                      as wait_for_unload,
    null::varchar                                                      as unloading,
    null::varchar                                                      as waiting_for_paper,
    iff(v.minutes_inside < 600, '0', '') || floor(v.minutes_inside / 60)::string || ':' || lpad(mod(v.minutes_inside, 60)::string, 2, '0') as total_halting_time,
    to_char(ld.loading_start, 'DD-Mon HH24:MI')                       as loading_start,
    to_char(ld.exit_ts, 'DD-Mon HH24:MI')                             as gate_exit,
    iff(ld.exit_ts is null, null, lpad(floor(datediff(minute, ld.loading_start, ld.exit_ts) / 60)::string, 2, '0') || ':'
        || lpad(mod(datediff(minute, ld.loading_start, ld.exit_ts), 60)::string, 2, '0')) as loading_time,
    datediff(minute, ld.loading_start, ld.exit_ts)                    as loading_minutes,
    v.plant_type                                                       as location_type,
    v.store_code                                                       as location_code,
    v.store_name                                                       as location_name,
    v.state                                                            as state,
    case when not v.is_open then 'LEFT'
         when v.out_at >= dateadd(hour, -2, v.newest_out) then 'NOT LEFT YET (data till ' || to_char(v.newest_out, 'DD-Mon HH24:MI') || ')'
         else 'GPS STOPPED INSIDE' end                                 as status,
    v.minutes_inside                                                   as minutes_inside,
    coalesce(b.src, 'NO SAP MATCH')                                    as sap_match,
    b.ts                                                               as sap_trip_time,
    v.in_at                                                            as in_at_ist,
    v.out_at                                                           as out_at_ist,
    v.loaded_at                                                        as loaded_at,
    coalesce(bx.exit_ts, iff(b.prio in (2, 4.5, 5, 6, 7), b.ts, null))::date as date_of_exit
from v
left join best b on b.id = v.id
left join bx on bx.id = v.id
left join vm on vm.veh = v.veh_raw
left join pm on pm.veh = v.veh_raw
left join ld on ld.id = v.id) where minutes_inside >= 30;
