-- 31-Dec-2026 (Snowflake cost: 40,000 INFORMATION_SCHEMA queries a day with about 165 different texts): what Snowflake says about
-- the added tables, read once for all server processes (pulse/modules/mis_sf_meta.py). Only a cache: rows may be deleted at any time.
create table if not exists ops.sf_meta (
  name        text primary key,                       -- SCHEMA.NAME in V2RETAIL
  changed     jsonb,                                  -- [last change, type, minutes since]; null = Snowflake does not have it
  read_at     timestamptz not null,                   -- before the query began: `changed` is at least this new
  asked_at    timestamptz not null default now(),     -- a table nobody asked for in a day is no longer read with the others
  columns     jsonb,                                  -- [[column, type, scale], ...]
  columns_of  text                                    -- the last change they were read for: another one = read them again
);
create table if not exists ops.sf_meta_lease (        -- the one process that is asking Snowflake now
  what        text primary key,
  until       timestamptz not null
);
grant select, insert, update, delete on ops.sf_meta, ops.sf_meta_lease to pulse_app;
