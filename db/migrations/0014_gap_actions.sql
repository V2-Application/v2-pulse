-- Gap Reports: an action status on each gap row (Open / To be reviewed / In progress / Resolved / Ignore) with a remark.
-- The rows live in Snowflake (V2RETAIL.PULSE views); a row is identified by row_key = md5 of its hierarchy and identity
-- columns, computed in Snowflake by pulse.modules.gap (_rk), so a status stays on the row while its figures change.
-- gap_action holds the current status per row; gap_action_log every change (append-only for the app).
create table ops.gap_action (
  tab              text not null,          -- gap.TABS key, e.g. 'ars'
  row_key          text not null,          -- md5 hex of the row's identity (32 chars)
  status           text not null check (status in ('open', 'review', 'progress', 'resolved', 'ignored')),
  remark           text not null default '',
  reopened         boolean not null default false,   -- Resolved, but still a gap REOPEN_DAYS later: back to Open
  div              text,                   -- hierarchy of the row when it was marked (runs are always one division)
  sub              text,
  mc               text,
  ident            jsonb not null default '{}',      -- the identity column values, for people reading the log
  updated_by       text not null,          -- employee code ('system' for an automatic reopen)
  updated_by_name  text not null default '',
  updated_at       timestamptz not null default now(),
  primary key (tab, row_key)
);
create index gap_action_tab_div on ops.gap_action (tab, div);

create table ops.gap_action_log (
  id               bigserial primary key,
  tab              text not null,
  row_key          text not null,
  status           text not null,
  prev_status      text,
  remark           text not null default '',
  by_code          text not null,
  by_name          text not null default '',
  at               timestamptz not null default now()
);
create index gap_action_log_row on ops.gap_action_log (tab, row_key, at desc);

grant select, insert, update on ops.gap_action to pulse_app;
grant select, insert on ops.gap_action_log to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
