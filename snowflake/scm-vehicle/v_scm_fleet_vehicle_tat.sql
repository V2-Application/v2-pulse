-- SCM > LOG-OPS > REPORTS > FLEET MANAGEMENT > VEHICLE TAT (master scm-vehicle-tat), 22-Dec-2026: the user's "TAT REPORT FORMAT.xlsx".
-- One row per VEHICLE: its latest trip (daily sheet, 22-Dec-2026), columns in the Excel's order, then the extra columns the page's KPI cards use
-- (TAT_STATUS, DELAY_DAYS, OPEN_CNT, ...: their names must stay). Built on SILVER.V_SCM_VEHICLE_TAT_DROP (trip / drop logic unchanged).
-- PULSE.V_SCM_VEHICLE_TAT (one row per drop) is left as it was: the bi.dataset scm_vehicle_tat behind the KPI cards reads it.
--
-- Excel column              <- source
-- UPDATION DATE             today (IST)
-- SHIP POINT / EXIT DT      SAP gate exit (YWM_GENR) / real GPS departure, as before
-- EXP DEL DT                exit + half the round-trip journey TAT (as before); route not in the journey master -> estimated at
--                           500 km/day (the Excel's "500"): straight-line DC-drop km x 1.25 / 500, rounded up (EXP_DEL_BASIS says which)
-- DELAY TRANSIT STATUS      TODAY - EXP DEL DT (days; minus = not due yet)
-- HUB&NEW STORE ARRIVAL     latest drop reached on the trip (GPS 2 km geofence entry / SAP G.E, earlier of the two)
-- DC LOADING ARRIVAL D / T  back at a DC fence (DH24/DH25/DW01) after the trip: first entry after the last reached drop
--                           (no drop reached: after exit + 24 h), before the vehicle's next trip
-- REVERSE PLAN, REMARKS     manual: blank
-- USE FOR                   DC nearest to the lorry's live GPS point (BRONZE.SCM_GPS_VEHICLE_STATUS), else its last geofence point
-- ZONE                      state of the trip's last geofence point outside the DCs; none -> state of the last drop
-- VEHICLE NO / TPT-NM       SAP
-- LORRY SIZE                vehicle online paper master, then vehicle master / hired manual
-- DRIVER NAME / MOB NO.     SAP gate exit driver (YWM_GENR) / SAP vehicle loading (GOLD.VEHICLE_LOADING_TRIP) mobile,
--                           else the driver master's mobile when the name matches one driver
-- TRIP                      trip route (drop names)
-- LOCATION                  live GPS place + time (BRONZE.SCM_GPS_VEHICLE_STATUS); else the trip's last geofence point
-- VEH STATUS                IN TRANSIT (drops not all unloaded) / REVERSE (all unloaded, returning) / BACK AT DC;
--                           TRIP CLOSED = all unloaded, no DC return seen (hired: no GPS) but the vehicle's next trip has started
-- TODAY / TOMORROW PLAN     ONE drop each (the 08-Dec-2026 rule, now with each drop's own EXP DEL): TODAY = next pending drop
--                           due today or late; TOMORROW = the pending drop after it, else the next pending drop due tomorrow
create or replace view V2RETAIL.PULSE.V_SCM_FLEET_VEHICLE_TAT(
	UPDATION_DATE, SHIP_POINT, EXIT_DT, EXP_DEL_DT, DELAY_TRANSIT_DAYS, HUB_STORE_ARRIVAL_AT,
	DC_LOADING_ARRIVAL_DATE, DC_LOADING_ARRIVAL_TIME, REVERSE_PLAN, USE_FOR, ZONE,
	VEHICLE_NO, TPT, LORRY_SIZE, DRIVER_NAME, MOB_NO, TRIP, CURR_LOCATION, VEH_STATUS,
	TODAY_UNLOADING_PLAN, TODAY_STR_HUB_CD, TOMORROW_UNLOADING_PLAN, TOMORROW_STR_HUB_CD, REMARKS,
	EXIT_TIME, TAT_STATUS, DELAY_DAYS, EXP_DEL_BASIS, DROPS, DROPS_REACHED, DEST_CODES, BACK_DC,
	FIRST_ARRIVAL_AT, LAST_ARRIVAL_AT, GPS_TRIP_STATUS, GPS_AT,
	ROUND_TRIP_TAT_DAYS, BGT_DAYS, ACT_DAYS, TRANSIT_HRS,
	PACKETS, QTY, GROSS_VALUE, GATE_PASSES, FLEET, LATEST_TRIP, MONTH_START, MONTH_NAME,
	TRIP_CNT, DELIVERED_CNT, ON_TIME_CNT, DELIVERED_WITH_TAT_CNT, OPEN_LATE_CNT, OPEN_CNT, LAST_REFRESHED
) COMMENT='V2Pulse FLEET VEHICLE TAT (user format TAT REPORT FORMAT.xlsx, 22-Dec-2026): one row per vehicle (latest trip) from SILVER.V_SCM_VEHICLE_TAT_DROP + GPS geofence visits (back at DC, last location -> zone / nearest DC) + SAP driver (GOLD.RDC_GATE_EXIT_DETAIL) / mobile (GOLD.VEHICLE_LOADING_TRIP, BRONZE.SCM_DRIVER_MASTER) + paper master lorry size. EXP DEL: journey master, else estimated at 500 km/day. Today / tomorrow unloading plan = one pending drop each by its own EXP DEL. Reverse plan / remarks are manual (blank). Source: snowflake/scm-vehicle/v_scm_fleet_vehicle_tat.sql'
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
  from V2RETAIL.SILVER.V_SCM_VEHICLE_TAT_DROP d
),
org as (       -- DK04 (BANGALORE-RDC) passes on HR lorries are loaded in the north / east, not Bangalore: origin = the DC
               -- (DH24 / DW01) nearest the trip's first drop
  select p.store_code, min_by(o.store_code, haversine(p.lat, p.lon, o.lat, o.lon)) as org_dc
  from pt p cross join (select store_code, lat, lon from pt where store_code in ('DH24', 'DW01')) o group by 1
),
dr as (        -- drops, with timestamps; EXP DEL: journey master, else estimated at 500 km/day (straight line x 1.25 road factor)
  select d.*,
         try_to_timestamp(d.exit_dt::varchar || ' ' || d.exit_time, 'YYYY-MM-DD HH24:MI') as exit_at,
         try_to_timestamp(d.drop_arrival_at, 'YYYY-MM-DD HH24:MI')                       as drop_arr_at,
         round(haversine(sp.lat, sp.lon, dp.lat, dp.lon) * 1.25)                         as drop_km,
         coalesce(d.drop_exp_del_dt,
                  dateadd(day, greatest(1, ceil(haversine(sp.lat, sp.lon, dp.lat, dp.lon) * 1.25 / 500)), d.exit_dt)) as drop_exp_eff
  from dr0 d
  left join org og on og.store_code = d.first_cd
  left join pt sp on sp.store_code = iff(d.ship_point = 'DK04' and d.vehicle_no like 'HR%', coalesce(og.org_dc, 'DH24'), d.ship_point)
  left join pt dp on dp.store_code = d.drop_cd
),
tp0 as (       -- one row per trip: trip-level fields from drop 1, + latest reached drop, + estimated trip EXP DEL (latest drop estimate)
  select t.*, r.last_reached_at, r.est_exp_del_dt
  from dr t
  join (select vehicle_no, ship_point, exit_at, max(drop_arr_at) as last_reached_at,
               iff(count(drop_exp_eff) = count(*), max(drop_exp_eff), null) as est_exp_del_dt   -- every drop needs a date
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
         coalesce(t.exp_del_dt, t.est_exp_del_dt)                                        as exp_eff,
         case when t.exp_del_dt is not null then 'JOURNEY MASTER'
              when t.est_exp_del_dt is not null then 'EST 500 KM/DAY' end               as exp_basis,
         try_to_timestamp(t.last_arrival_at, 'YYYY-MM-DD HH24:MI')                       as last_at
  from tp t
),
dc as (        -- the DCs a lorry loads at (DH27 = DH24 spot, DH26 / DH30 = DH25 spot, DW02 = DW01 spot)
  select store_code, store_name, lat, lon from fz where store_code in ('DH24', 'DH25', 'DW01')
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
nx as (        -- next pending drop and the one after it (drops in route order: pending nearest-first)
  select vehicle_no, ship_point, exit_at,
         min_by(drop_cd, drop_seq)                                        as n1_cd,
         min_by(drop_name, drop_seq)                                      as n1_nm,
         min_by(drop_exp_eff, drop_seq)                                   as n1_exp,
         get(array_agg(drop_cd)   within group (order by drop_seq), 1)::varchar   as n2_cd,
         get(array_agg(drop_name) within group (order by drop_seq), 1)::varchar   as n2_nm,
         get(array_agg(drop_exp_eff) within group (order by drop_seq), 1)::date as n2_exp
  from dr where drop_arrival_at is null
  group by 1, 2, 3
),
ge as (        -- SAP gate exit driver (YWM_GENR)
  select upper(replace(vehicle_no, ' ', '')) as vno,
         coalesce(nullif(trim(receiving_site), ''), 'DIRECT-NO SITE') as receiving_site,   -- as the drop view labels it
         exit_date,
         try_to_timestamp(exit_date::varchar || ' ' || exit_time, 'YYYY-MM-DD HH24:MI') as sap_exit_at,
         nullif(upper(trim(driver_name)), '') as driver_name
  from V2RETAIL.GOLD.RDC_GATE_EXIT_DETAIL
  where exit_date >= '2026-09-20' and nullif(trim(driver_name), '') is not null
),
drv as (
  select t.vehicle_no, t.ship_point, t.exit_at, max_by(g.driver_name, g.sap_exit_at) as driver_name
  from tp t
  join ge g on g.vno = t.vehicle_no and g.exit_date between dateadd(day, -10, t.exit_dt) and dateadd(day, 1, t.exit_dt)
           and array_contains(replace(g.receiving_site, ' ', '')::variant, split(replace(t.dest_codes, ' ', ''), ','))
  group by 1, 2, 3
),
lt as (        -- SAP vehicle loading: driver + mobile
  select upper(replace(vehicle_no, ' ', '')) as vno, load_date,
         max(nullif(upper(trim(driver)), '')) as driver, max(nullif(trim(mobile::varchar), '')) as mobile
  from V2RETAIL.GOLD.VEHICLE_LOADING_TRIP where load_date >= '2026-09-20' group by 1, 2
),
ltrip as (
  select t.vehicle_no, t.ship_point, t.exit_at,
         max_by(l.driver, l.load_date) as driver, max_by(l.mobile, l.load_date) as mobile
  from tp t
  join lt l on l.vno = t.vehicle_no and l.load_date between dateadd(day, -10, t.exit_dt) and t.exit_dt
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
gnear as (      -- DC nearest the live GPS point
  select g.vno, min_by(d.store_code || ' - ' || d.store_name, haversine(g.lat, g.lon, d.lat, d.lon)) as near_dc
  from gl g cross join dc d where g.lat is not null and g.lon is not null group by 1
)
select (select d from today)                                                    as updation_date,
       t.ship_point, t.exit_dt, e.exp_eff                                       as exp_del_dt,
       datediff(day, e.exp_eff, (select d from today))                          as delay_transit_days,
       to_char(t.last_reached_at, 'YYYY-MM-DD HH24:MI')                         as hub_store_arrival_at,
       b.back_at::date                                                          as dc_loading_arrival_date,
       to_char(b.back_at, 'HH24:MI')                                            as dc_loading_arrival_time,
       null::varchar                                                            as reverse_plan,
       coalesce(gn.near_dc, nr.near_dc)                                         as use_for,   -- live GPS, else the trip's last geofence point
       coalesce(fzs.state, sts.state, fzd.state, std.state)                     as zone,
       t.vehicle_no, t.tpt,
       coalesce(pm.size, t.lorry_size)                                          as lorry_size,
       coalesce(dv.driver_name, lr.driver)                                      as driver_name,
       coalesce(lr.mobile, dm.mobile)                                           as mob_no,
       t.trip,
       -- live GPS (place, time); else the trip's last geofence point (code - name, entry time)
       coalesce(gl.curr_loc || ' (' || to_char(gl.gps_at, 'DD-Mon HH24:MI') || ')',
                lp.loc || ' - ' || coalesce(fzl.store_name, '') || ' (' || to_char(lp.last_in, 'YYYY-MM-DD HH24:MI') || ')') as curr_location,
       case when b.back_at is not null           then 'BACK AT DC'
            when t.drops_reached >= t.drops and t.next_exit_at is not null then 'TRIP CLOSED'   -- no DC return seen (no GPS), next trip started
            when t.drops_reached >= t.drops      then 'REVERSE'
            else 'IN TRANSIT' end                                               as veh_status,
       -- plans only while the lorry is out (not back at a DC)
       iff(b.back_at is null and n.n1_exp <= (select d from today), n.n1_nm, null) as today_unloading_plan,
       iff(b.back_at is null and n.n1_exp <= (select d from today), n.n1_cd, null) as today_str_hub_cd,
       case when b.back_at is not null then null
            when n.n1_exp <= (select d from today) then n.n2_nm
            when n.n1_exp = dateadd(day, 1, (select d from today)) then n.n1_nm end as tomorrow_unloading_plan,
       case when b.back_at is not null then null
            when n.n1_exp <= (select d from today) then n.n2_cd
            when n.n1_exp = dateadd(day, 1, (select d from today)) then n.n1_cd end as tomorrow_str_hub_cd,
       null::varchar                                                            as remarks,
       t.exit_time,
       -- journey-master trips keep the silver status; estimated ones get the same rules on the estimate
       iff(t.exp_del_dt is not null or e.exp_eff is null, t.tat_status,
           case when e.last_at is not null and e.last_at::date <= e.exp_eff then 'U/L DN - ON TIME'
                when e.last_at is not null                                then 'U/L DN - LATE'
                when (select d from today) > e.exp_eff                    then 'IN TRANSIT - LATE'
                when (select d from today) = e.exp_eff                    then 'IN TRANSIT - DUE TODAY'
                else 'IN TRANSIT - ON TIME' end)                                as tat_status,
       iff(t.exp_del_dt is not null or e.exp_eff is null, t.delay_days,
           datediff(day, e.exp_eff, coalesce(e.last_at::date, (select d from today)))) as delay_days,
       e.exp_basis,
       t.drops, t.drops_reached, t.dest_codes, b.back_dc,
       t.first_arrival_at, t.last_arrival_at, gl.vehicle_status as gps_trip_status, to_char(gl.gps_at, 'YYYY-MM-DD HH24:MI') as gps_at,
       t.round_trip_tat_days, t.bgt_days, t.act_days, t.transit_hrs,
       t.packets, t.qty, t.gross_value, t.gate_passes, t.fleet, t.latest_trip, t.month_start, t.month_name,
       1 as trip_cnt, t.delivered_cnt, t.on_time_cnt, t.delivered_with_tat_cnt, t.open_late_cnt, t.open_cnt, t.last_refreshed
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
left join dm           on dm.nm = coalesce(dv.driver_name, lr.driver)
left join pm           on pm.vno = t.vehicle_no
left join gl           on gl.vno = t.vehicle_no
left join gnear    gn  on gn.vno = t.vehicle_no
where t.latest_trip = 'YES';   -- daily sheet: each vehicle's current / last trip (22-Dec-2026, user)
