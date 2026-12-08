-- Snowflake cost summary for V2Pulse (prepared 2026-11-02). Run once as ACCOUNTADMIN in Snowsight.
-- Copies daily credits per warehouse and per user from SNOWFLAKE.ACCOUNT_USAGE (which PULSE_SVC cannot read)
-- into V2RETAIL.PULSE, for the V2Pulse "Snowflake cost" dashboard. A NEW daily task (07:20 IST) re-states the
-- last 4 days, because ACCOUNT_USAGE lags up to ~3 hours. No existing task or schedule is changed.
-- Dates are IST. IDLE = billed compute not attributed to any query (60-second resume minimums, auto-suspend tails).
use role ACCOUNTADMIN;

create table if not exists V2RETAIL.PULSE.COST_DAILY_WH (
  D date, WAREHOUSE varchar, CREDITS number(12,3), ATTRIBUTED number(12,3), IDLE number(12,3),
  QUERIES number, RESUMES number, REFRESHED_AT timestamp_ntz)
  comment = 'V2Pulse cost dashboard: daily credits per warehouse (IST). Built by PULSE.SP_COST_DAILY.';
create table if not exists V2RETAIL.PULSE.COST_DAILY_USER (
  D date, USER_NAME varchar, WAREHOUSE varchar, ATTRIBUTED number(12,3), QUERIES number, REFRESHED_AT timestamp_ntz)
  comment = 'V2Pulse cost dashboard: daily attributed credits per user and warehouse (IST). Built by PULSE.SP_COST_DAILY.';

create or replace procedure V2RETAIL.PULSE.SP_COST_DAILY(DAYS number)
returns varchar language sql execute as owner as
$$
declare
  d0 date default dateadd(day, -1 * :DAYS, convert_timezone('Asia/Kolkata', current_timestamp())::date);
begin
  begin transaction;
  delete from V2RETAIL.PULSE.COST_DAILY_WH where D >= :d0;
  insert into V2RETAIL.PULSE.COST_DAILY_WH
  with m as (select convert_timezone('Asia/Kolkata', start_time)::date d, warehouse_name w, sum(credits_used_compute) cr
               from snowflake.account_usage.warehouse_metering_history
              where start_time >= dateadd(day, -1, :d0::timestamp_ltz) group by 1, 2),
       a as (select convert_timezone('Asia/Kolkata', start_time)::date d, warehouse_name w,
                    sum(credits_attributed_compute) att, count(*) q
               from snowflake.account_usage.query_attribution_history
              where start_time >= dateadd(day, -1, :d0::timestamp_ltz) group by 1, 2),
       r as (select convert_timezone('Asia/Kolkata', timestamp)::date d, warehouse_name w, count(*) n
               from snowflake.account_usage.warehouse_events_history
              where timestamp >= dateadd(day, -1, :d0::timestamp_ltz) and event_name = 'RESUME_WAREHOUSE' group by 1, 2)
  select m.d, m.w, round(m.cr, 3), round(coalesce(a.att, 0), 3), round(greatest(m.cr - coalesce(a.att, 0), 0), 3),
         coalesce(a.q, 0), coalesce(r.n, 0), current_timestamp()::timestamp_ntz
    from m left join a on a.d = m.d and a.w = m.w left join r on r.d = m.d and r.w = m.w
   where m.d >= :d0 and m.w <> 'CLOUD_SERVICES_ONLY';
  delete from V2RETAIL.PULSE.COST_DAILY_USER where D >= :d0;
  insert into V2RETAIL.PULSE.COST_DAILY_USER
  select convert_timezone('Asia/Kolkata', start_time)::date, user_name, warehouse_name,
         round(sum(credits_attributed_compute), 3), count(*), current_timestamp()::timestamp_ntz
    from snowflake.account_usage.query_attribution_history
   where start_time >= dateadd(day, -1, :d0::timestamp_ltz) and convert_timezone('Asia/Kolkata', start_time)::date >= :d0
   group by 1, 2, 3;
  commit;
  return 'cost tables refreshed from ' || :d0;
end;
$$;

create or replace view V2RETAIL.PULSE.V_BI_COST
  comment = 'V2Pulse dataset snowflake_cost: daily credits per warehouse and user, idle as its own row'
as select u.D, u.WAREHOUSE, u.USER_NAME, 'Query work' KIND, u.ATTRIBUTED CREDITS, u.ATTRIBUTED WORK_CREDITS,
       0 IDLE_CREDITS, u.QUERIES, 0 RESUMES
  from V2RETAIL.PULSE.COST_DAILY_USER u where u.D >= dateadd(day, -120, current_date())
union all
select w.D, w.WAREHOUSE, '(idle: awake, no query)', 'Idle', w.IDLE, 0, w.IDLE, 0, w.RESUMES
  from V2RETAIL.PULSE.COST_DAILY_WH w where w.D >= dateadd(day, -120, current_date());
grant select on view V2RETAIL.PULSE.V_BI_COST to role PULSE_SVC_ROLE;

-- first fill: the last 95 days (a few seconds on COMPUTE_WH)
call V2RETAIL.PULSE.SP_COST_DAILY(95);

create or replace task V2RETAIL.PULSE.TASK_COST_DAILY
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 20 7 * * * Asia/Kolkata'
  comment = 'V2Pulse cost dashboard: re-state the last 4 days of PULSE.COST_DAILY_* (new task, 2026-11-02)'
  as call V2RETAIL.PULSE.SP_COST_DAILY(4);
alter task V2RETAIL.PULSE.TASK_COST_DAILY resume;

-- check
select D, round(sum(CREDITS), 1) credits, round(sum(IDLE), 1) idle from V2RETAIL.PULSE.COST_DAILY_WH
 where D >= dateadd(day, -14, current_date()) group by 1 order by 1;
