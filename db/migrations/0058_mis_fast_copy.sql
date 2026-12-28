-- 26-Dec-2026 (Nikhil: "I need to control the DuckDB fast copy from the MIS workspace, not from .env"): the settings and the
-- state of the fast copies (pulse/modules/mis_fast_copy*.py), page /mis/fast-copy. Who changed what: audit.event, object_type
-- 'fast_copy'. The minutes between checks = ops.job.schedule of mis_fast_copy.
create table ops.fast_copy_setting (
  id            integer primary key default 1 check (id = 1),
  enabled       boolean not null default true,                                      -- the master switch
  memory_gb     integer not null default 3 check (memory_gb between 1 and 16),      -- per web process
  threads       integer not null default 4 check (threads between 1 and 16),        -- per web process
  env_imported  boolean not null default false,                                     -- PULSE_FAST_COPY was taken over
  worker_at     timestamptz,                                                        -- written by the worker job
  folder        text,
  free_gb       integer,
  updated_by    text,
  updated_at    timestamptz not null default now()
);
insert into ops.fast_copy_setting (id) values (1);

create table ops.fast_copy_table (
  name                  text primary key check (name ~ '^[A-Z0-9_$]+[.][A-Z0-9_$]+$'),   -- SCHEMA.NAME in V2RETAIL
  enabled               boolean not null default false,
  state                 text not null default 'new' check (state in ('new','copying','waiting','ready','failed')),
  note                  text,                 -- how far the copy is / what it waits for
  pct                   integer,
  state_at              timestamptz,
  error                 text,                 -- the last failure; null again after a good copy
  error_at              timestamptz,
  info                  jsonb,                -- the finished copy: rows, mb, build_id, made_at, seconds
  refresh_requested_at  timestamptz,
  delete_requested_at   timestamptz,
  updated_by            text,
  updated_at            timestamptz not null default now()
);
grant select, insert, update on ops.fast_copy_setting, ops.fast_copy_table to pulse_app;
