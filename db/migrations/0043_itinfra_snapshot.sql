-- IT > HO IT INFRA REPORT (pulse/modules/itinfra.py, 18-Dec-2026): head-office IT assets pulled once a day from the IT Asset
-- Management portal (v2itasset.v2retail.com) by the worker job itinfra_pull. One row per pull (all assets as JSON), the newest 30
-- kept; a failed pull is a row with error set (the report keeps showing the last good one).
create table ops.itinfra_snapshot (
  id         bigserial primary key,
  pulled_at  timestamptz not null default now(),
  locations  text not null default '',      -- head-office location codes pulled, e.g. RH01
  total      int not null default 0,
  rows       jsonb not null default '[]'::jsonb,
  error      text
);
grant select, insert, delete on ops.itinfra_snapshot to pulse_app;
grant usage on all sequences in schema ops to pulse_app;

insert into ops.job (code, name, schedule, next_run_at)
values ('itinfra_pull', 'HO IT INFRA REPORT: pull head-office IT assets from the IT Asset Management portal (07:00 IST)', 'daily:07:00', now())
on conflict (code) do nothing;
