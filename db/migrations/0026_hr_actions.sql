-- HR Head Cockpit (/hr/cockpit, pulse/modules/hr_cockpit.py): actions assigned on a KPI row (company, location type,
-- location, or an item such as an employee or a seat type) with an owner and a due date. The figures live in Snowflake
-- (V2RETAIL.PULSE.HR_CKPT_FACT); a row is identified by KPI + level + code + location (mj), so an action stays on its
-- row while the numbers change day to day. hr_action holds the current state, hr_action_log every change.
-- Same shape as ops.bm_action (0024).
create table ops.hr_action (
  id               bigserial primary key,
  kpi              text not null,
  lvl              text not null check (lvl in ('CO', 'DIV', 'MJ', 'ITEM')),
  code             text not null,
  name             text not null default '',
  div              text,
  mj               text,
  rag              text,
  val              numeric,
  as_of            date,
  owner_code       text not null,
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
create index hr_action_row on ops.hr_action (kpi, lvl, code) where status = 'open';
create index hr_action_owner on ops.hr_action (owner_code, status);
create index hr_action_status on ops.hr_action (status, due_date);

create table ops.hr_action_log (
  id         bigserial primary key,
  action_id  bigint not null references ops.hr_action(id),
  event      text not null,
  detail     jsonb not null default '{}',
  by_code    text not null,
  by_name    text not null default '',
  at         timestamptz not null default now()
);
create index hr_action_log_action on ops.hr_action_log (action_id, at desc);

grant select, insert, update on ops.hr_action to pulse_app;
grant select, insert on ops.hr_action_log to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
