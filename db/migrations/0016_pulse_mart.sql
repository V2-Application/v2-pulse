-- Pulse Mart: local Postgres copies of the BI datasets, so a click on a dashboard does not run on a
-- Snowflake warehouse. See pulse/data/mart.py for how the copies are kept current.
-- Serving starts per dataset only after its copy has matched live Snowflake answers (shadow checks),
-- so this migration on its own changes nothing users see.
create schema if not exists mart;

create table mart.setting (
  key         text primary key,
  value       text not null,
  updated_at  timestamptz not null default now()
);
insert into mart.setting (key, value) values
  ('sync', 'on'),                           -- off: mart_sync does nothing
  ('serve', 'on'),                          -- off: every query goes to Snowflake exactly as before (kill switch)
  ('auto_serve', 'on'),                     -- a dataset starts serving after shadow_min_checks matching answers
  ('shadow_min_checks', '10'),
  ('max_rows', '25000000'),                 -- a dataset bigger than this is not copied whole
  ('window_max_rows', '10000000'),          -- a big snapshot dataset keeps only its newest dates up to this
  ('restate_days', '7'),                    -- daytime checks look at the newest N days; older days are re-checked nightly
  ('live_min_minutes', '15'),               -- a changed dataset is reloaded at most this often 08:00-22:00 IST
  ('offhours_min_minutes', '60'),           -- and at most this often outside those hours
  ('daytime_usage_days', '1'),              -- daytime reloads only for datasets opened in the last N days
  ('stale_minutes', '45'),                  -- a copy further behind its source than this is not served
  ('first_load_daytime_max_rows', '2000000'), -- bigger first copies wait for 21:00-08:00 IST
  ('run_budget_minutes', '20');

create table mart.dataset (
  code             text primary key,            -- bi.dataset.code
  table_name       text,                        -- ds_<code> in schema mart, once loaded
  mode             text not null default 'pending' check (mode in ('pending','mart','snowflake','error')),
  serve            boolean not null default false,
  date_col         text,                        -- reconcile key; null = whole-table reload
  columns          jsonb,                       -- [{"name","pg_type"}] as loaded
  def_hash         text,                        -- dataset definition the copy was built for
  source_version   text,                        -- latest change token seen (SYSTEM$LAST_CHANGE_COMMIT_TIME)
  loaded_version   text,                        -- change token the copy was loaded at
  fingerprint      text,                        -- count + HASH_AGG of the whole view (no-date datasets)
  rows             bigint,
  window_from      text,                        -- oldest date kept, for a window copy
  full_check_at    timestamptz,                 -- last time every date was re-verified
  loaded_at        timestamptz,
  checked_at       timestamptz,
  last_attempt_at  timestamptz,
  last_error       text,
  note             text
);

create table mart.dataset_date (
  code        text not null references mart.dataset(code) on delete cascade,
  d           text not null,                   -- the date as YYYY-MM-DD; '' for null
  rows        bigint not null,
  hash        text not null,
  primary key (code, d)
);

create table mart.load_run (
  id          bigserial primary key,
  code        text not null,
  started_at  timestamptz not null default now(),
  finished_at timestamptz,
  kind        text,                            -- rebuild | dates | full | skip | query
  dates       integer,
  rows        bigint,
  status      text not null default 'running' check (status in ('running','ok','failed','skipped')),
  message     text
);
create index load_run_code on mart.load_run (code, started_at desc);

create table mart.shadow_check (
  id       bigserial primary key,
  code     text not null,
  ts       timestamptz not null default now(),
  verdict  text not null check (verdict in ('ok','mismatch','inconclusive','error')),
  pg_ms    integer,
  detail   text
);
create index shadow_check_code on mart.shadow_check (code, ts desc);

-- Change tokens of every Snowflake object V2Pulse reads (BI sources and objects named in other report
-- SQL). The gateway puts them in its cache key, so a cached answer lives until its data changes.
create table mart.source_object (
  name        text primary key,                -- V2RETAIL.SCHEMA.OBJECT, upper case
  version     text,
  volatile    text not null default '',        -- 'day' / 'hour': the SQL reads CURRENT_DATE / CURRENT_TIMESTAMP
  checked_at  timestamptz,
  ddl_checked date,
  changed_at  timestamptz,
  last_used   timestamptz not null default now(),
  error       text
);

grant usage on schema mart to pulse_app;
grant select, insert, update, delete on mart.setting, mart.dataset, mart.dataset_date, mart.load_run,
  mart.shadow_check, mart.source_object to pulse_app;
grant usage on all sequences in schema mart to pulse_app;
alter default privileges in schema mart grant select on tables to pulse_app;   -- the ds_* copies
