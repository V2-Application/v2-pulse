-- V2RETAIL.PULSE.V_SCM_LORRY_HALT_DAY: one row per lorry per day - where the lorry stood and for how long (IST).
-- 30-Dec-2026 (V64150: "add the halting hour, halting location column"). Read by V_SCM_LORRY_RUNNING_KM_DC_HUB / _HUB_STORE
-- (v_scm_lorry_running_km_tabs.sql) - run this file first.
--   Source: BRONZE.SCM_GPS_STORE_GEOFENCE_VISIT, GPS IN / OUT of the 2 km circle around our DCs, hubs and stores, from 9-Nov-2026.
--   * DH25 / DH26 / DH27 / DH30 are read as DH24 (one Farrukh Nagar DC), as in v_scm_vehicle_halt_in_out.sql
--   * pieces of one stay (same place, 15 min or less apart) are one halt; a stay over midnight is split per day
--   * less than 15 minutes in a circle is a drive-by, not a halt
--   PLACE_MIN = minutes at known places, overlapping circles counted once.
create or replace view V2RETAIL.PULSE.V_SCM_LORRY_HALT_DAY
comment = 'Lorry halts per day at our DCs / hubs / stores (2 km GPS circle, IST): VKEY, RUN_DATE, PLACE_MIN, PLACES. Used by V_SCM_LORRY_RUNNING_KM_DC_HUB / _HUB_STORE. Repo snowflake/scm-vehicle/v_scm_lorry_halt_day.sql.'
as
with v0 as (
    select regexp_replace(regexp_replace(upper(b.vehicle_no), '[^A-Z0-9]', ''), '^([A-Z]{2})([0-9])([A-Z])', '\\10\\2\\3') as vkey,
           iff(b.store_code in ('DH25', 'DH26', 'DH27', 'DH30'), 'DH24', b.store_code) as code,
           b.in_at::timestamp_ntz as in_at, b.out_at::timestamp_ntz as out_at
    from V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE_VISIT b
    where not regexp_like(b.vehicle_no, '^[0-9]{10,}$') and b.out_at > b.in_at
),
v1 as (
    select v0.*, iff(in_at <= dateadd(minute, 15, max(out_at) over (partition by vkey, code order by in_at, out_at
                                                                   rows between unbounded preceding and 1 preceding)), 0, 1) as is_new
    from v0
),
v2 as (select v1.*, sum(is_new) over (partition by vkey, code order by in_at, out_at rows unbounded preceding) as grp from v1),
stay as (
    select vkey, code, min(in_at) as in_at, max(out_at) as out_at
    from v2 group by vkey, code, grp
    having datediff(minute, min(in_at), max(out_at)) >= 15
),
d as (    -- one row per stay per day
    select s.vkey, s.code, dateadd(day, x.index, s.in_at::date) as run_date,
           greatest(s.in_at, dateadd(day, x.index, s.in_at::date)::timestamp_ntz) as t1,
           least(s.out_at, dateadd(day, x.index + 1, s.in_at::date)::timestamp_ntz) as t2
    from stay s, lateral flatten(array_generate_range(0, datediff(day, s.in_at, s.out_at) + 1)) x
    where dateadd(day, x.index, s.in_at::date)::timestamp_ntz < s.out_at
),
o as (    -- minutes of the day not already counted by an earlier (overlapping) stay
    select d.*, greatest(0, datediff(minute, greatest(t1, coalesce(max(t2) over (partition by vkey, run_date order by t1, t2, code
                                                      rows between unbounded preceding and 1 preceding), t1)), t2)) as new_min
    from d
)
select o.vkey, o.run_date, least(1440, sum(o.new_min)) as place_min,
       listagg(o.code || coalesce(' ' || trim(f.store_name), '') || ' ' || to_char(round(datediff(minute, o.t1, o.t2) / 60, 1), 'FM990.0') || ' h ('
               || to_char(o.t1, 'HH24:MI') || '-' || iff(o.t2 = dateadd(day, 1, o.run_date)::timestamp_ntz, '24:00', to_char(o.t2, 'HH24:MI')) || ')', ' | ')
           within group (order by o.t1, o.t2) as places
from o left join V2RETAIL.BRONZE.SCM_GPS_STORE_GEOFENCE f on f.store_code = o.code
group by 1, 2;
grant select on view V2RETAIL.PULSE.V_SCM_LORRY_HALT_DAY to role PULSE_SVC_ROLE;
