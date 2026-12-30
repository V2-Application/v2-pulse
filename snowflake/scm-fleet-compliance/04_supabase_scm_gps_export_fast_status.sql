-- 24-Dec-2026 piyush (approved): the 'status' set of public.scm_gps_export timed out (anon key = 3 s statement_timeout) and
-- failed the Snowflake pull on 23-Dec 12:00 and 24-Dec 02:30 IST. It sorted every GPS ping of the last 24 h (~300k rows, on disk)
-- to find each vehicle's latest one: 1.7 s on a quiet minute, over 3 s at busy times (~80k pings an hour come in).
-- Now: a skip scan over the vehicle numbers + the latest ping per vehicle from a new index -> ~0.24 s. Same rows (checked: 123
-- vehicles, same md5 of vehicle|recorded_at). Only the status query changes; run once.

-- 1. the index (built CONCURRENTLY: the GPS pollers keep writing)
create index concurrently if not exists idx_location_history_reg_recorded
  on evlog.vehicle_location_history (vehicle_registration, recorded_at desc);

-- 2. the status query, rebuilt from the live definition
do $mig$
declare
  d text;
  a int;
  b int;
  new_g text := $q$with recursive r as (
      select min(vehicle_registration) reg from evlog.vehicle_location_history where vehicle_registration is not null
      union all
      select (select min(h.vehicle_registration) from evlog.vehicle_location_history h where h.vehicle_registration > r.reg)
      from r where r.reg is not null
    ), g as (
      select x.* from r cross join lateral (
        select h.vehicle_registration, h.recorded_at, h.latitude, h.longitude, h.speed, h.ignition, h.vehicle_status,
               h.odometer, h.gps_provider
        from evlog.vehicle_location_history h
        where h.vehicle_registration = r.reg and h.recorded_at > v_since
        order by h.recorded_at desc limit 1) x
      where r.reg is not null
    $q$;
begin
  d := pg_get_functiondef('public.scm_gps_export(text,text,date,integer,integer)'::regprocedure);
  if position('with recursive r as (' in d) > 0 then
    raise exception 'status set already rewritten';
  end if;
  a := position('with g as (' in d);
  b := position('), d as (' in d);
  if a = 0 or b = 0 or b < a or position('with g as (' in substr(d, a + 1)) > 0 then
    raise exception 'status anchors not found exactly once';
  end if;
  execute left(d, a - 1) || new_g || substr(d, b);
end
$mig$;
