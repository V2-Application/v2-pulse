-- 0023: V2Pulse health dashboard (pulse/modules/health_dashboard.py).
-- A 30-day summary of V2Pulse's own query log and Pulse Mart state, read by the dashboard engine straight from
-- Postgres (source_object PULSE_LOCAL.HEALTH.V_PULSE_USAGE, see bi.local_target): no Snowflake involved.
-- One row per IST day x hour x dataset x engine x who. It is a MATERIALIZED view, refreshed every 15 minutes by
-- the worker job health_refresh: computed on every click, a dashboard page took 6-27 s at 1.8M log rows and held
-- the dashboard connection pool that long. IST is computed from GMT because the embedded Postgres build has no
-- time zone database.

-- A dataset may now also read a relation in V2Pulse's own Postgres schema "health" (bi.LOCAL_SCHEMAS); every other
-- source must still be a V2RETAIL.PULSE view in Snowflake, as before.
alter table bi.dataset drop constraint if exists dataset_source_object_check;
alter table bi.dataset add constraint dataset_source_object_check
  check (source_object ~ '^V2RETAIL\.PULSE\.[A-Z0-9_]+$' or source_object ~ '^PULSE_LOCAL\.HEALTH\.[A-Z0-9_]+$');

create schema if not exists health;
grant usage on schema health to pulse_app;

-- The summary reads the last 30 days; without this each refresh scans the whole log (2M+ rows).
create index if not exists query_log_ts_idx on data.query_log (ts);

create materialized view health.v_pulse_usage as
select
  ((l.ts at time zone 'GMT') + interval '330 minutes')::date                                  as "D",
  to_char((l.ts at time zone 'GMT') + interval '330 minutes', 'HH24') || ':00'                 as "HOUR_IST",
  split_part(l.query_code, ':', 2)                                                             as "DATASET",
  coalesce(min(b.name), split_part(l.query_code, ':', 2))                                      as "DATASET_NAME",
  case split_part(l.query_code, ':', 1) when 'mart' then 'Postgres copy' else 'Snowflake' end  as "ENGINE",
  case when l.user_id is null then 'Background (pre-warm)' else 'People' end                   as "WHO",
  case when min(m.code) is null or min(m.mode) = 'pending' then 'No copy yet'
       when min(m.mode) = 'snowflake' then 'Kept on Snowflake'
       when min(m.mode) = 'error' then 'Copy failing'
       when bool_or(m.serve) then 'Copy serving'
       else 'Copy built, not serving yet' end                                                  as "COPY_STATUS",
  count(*)                                                                                     as "CLICKS",
  count(*) filter (where not l.cache_hit)                                                      as "RUNS",
  count(*) filter (where l.cache_hit)                                                          as "CACHE_HITS",
  coalesce(sum(l.ms) filter (where not l.cache_hit), 0) / 60000.0                              as "WAIT_MIN",
  count(*) filter (where not l.cache_hit and l.ms > 10000)                                     as "SLOW_10S",
  count(*) filter (where not l.cache_hit and l.ms > 30000)                                     as "SLOW_30S",
  count(*) filter (where l.error is not null)                                                  as "ERRORS",
  count(*) filter (where l.user_id is not null)                                                as "PEOPLE_CLICKS",
  count(*) filter (where l.user_id is not null and not l.cache_hit)                            as "PEOPLE_RUNS",
  coalesce(sum(l.ms) filter (where l.user_id is not null and not l.cache_hit), 0) / 1000.0     as "PEOPLE_WAIT_S",
  coalesce(sum(l.ms) filter (where l.user_id is not null and not l.cache_hit), 0) / 60000.0    as "PEOPLE_WAIT_MIN",
  count(*) filter (where l.user_id is not null and l.query_code like 'mart:%')                 as "PEOPLE_COPY_CLICKS",
  count(*) filter (where l.user_id is not null and not l.cache_hit and l.ms > 10000)           as "PEOPLE_SLOW_10S",
  count(*) filter (where l.user_id is null)                                                    as "BG_CLICKS",
  coalesce(sum(l.ms) filter (where l.user_id is null and not l.cache_hit), 0) / 60000.0        as "BG_WAIT_MIN",
  now()                                                                                        as "REFRESHED_AT"
from data.query_log l
left join bi.dataset b on b.code = split_part(l.query_code, ':', 2)
left join mart.dataset m on m.code = split_part(l.query_code, ':', 2)
where l.ts > now() - interval '30 days'
  and l.query_code ~ '^(bi|mart):'
  and split_part(l.query_code, ':', 2) <> 'pulse_health'     -- the dashboard's own queries
group by 1, 2, 3, 5, 6;

-- needed by REFRESH ... CONCURRENTLY, so the dashboard keeps reading the old rows while a refresh runs
create unique index v_pulse_usage_key on health.v_pulse_usage ("D", "HOUR_IST", "DATASET", "ENGINE", "WHO");
create index v_pulse_usage_d on health.v_pulse_usage ("D");
grant select on health.v_pulse_usage to pulse_app;

-- Only the owner may refresh a materialized view; the app role calls this instead.
create or replace function health.refresh_usage() returns void
  language sql security definer set search_path = pg_catalog, pg_temp
  as $$ refresh materialized view concurrently health.v_pulse_usage $$;
revoke all on function health.refresh_usage() from public;
grant execute on function health.refresh_usage() to pulse_app;
