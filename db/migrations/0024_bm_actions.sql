-- B&M Head Cockpit (/bm/cockpit, pulse/modules/bm_cockpit.py): actions assigned on a KPI row (company, division, major
-- category, or an item such as a PO / vendor / article) with an owner and a due date. The figures live in Snowflake
-- (V2RETAIL.PULSE.BM_CKPT_FACT); a row is identified by KPI + level + code + major category, so an action stays on its
-- row while the numbers change day to day. bm_action holds the current state, bm_action_log every change.
create table ops.bm_action (
  id               bigserial primary key,
  kpi              text not null,
  lvl              text not null check (lvl in ('CO', 'DIV', 'MJ', 'ITEM')),
  code             text not null,
  name             text not null default '',
  div              text,
  mj               text,
  rag              text,                  -- RAG of the row when the action was raised
  val              numeric,               -- KPI value then
  as_of            date,                  -- cockpit day it was raised on
  owner_code       text not null,         -- employee code
  owner_name       text not null default '',
  due_date         date not null,
  note             text not null default '',
  status           text not null default 'open' check (status in ('open', 'done', 'dropped')),
  close_note       text not null default '',
  created_by       text not null,
  created_by_name  text not null default '',
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  closed_at        timestamptz
);
create index bm_action_row on ops.bm_action (kpi, lvl, code) where status = 'open';
create index bm_action_owner on ops.bm_action (owner_code, status);
create index bm_action_status on ops.bm_action (status, due_date);

create table ops.bm_action_log (
  id         bigserial primary key,
  action_id  bigint not null references ops.bm_action(id),
  event      text not null,               -- created / reassigned / due_changed / noted / done / dropped / reopened
  detail     jsonb not null default '{}',
  by_code    text not null,
  by_name    text not null default '',
  at         timestamptz not null default now()
);
create index bm_action_log_action on ops.bm_action_log (action_id, at desc);

grant select, insert, update on ops.bm_action to pulse_app;
grant select, insert on ops.bm_action_log to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
