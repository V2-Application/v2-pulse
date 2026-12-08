-- CEO Cockpit (/ceo/cockpit, pulse/modules/ceo_cockpit.py): the fund outlook Finance enters for the month and for the
-- current week (surplus + / shortfall - in Rs crore). Not in any source system. Every entry is kept; the page shows the
-- latest one per period.
create table ops.ceo_fund_outlook (
  id            bigserial primary key,
  kind          text not null check (kind in ('month', 'week')),
  period_start  date not null,
  amount_cr     numeric(14, 2) not null,
  note          text not null default '',
  entered_by    text not null,          -- employee code
  entered_at    timestamptz not null default now()
);
create index ceo_fund_outlook_period on ops.ceo_fund_outlook (kind, period_start, entered_at desc);
grant select, insert on ops.ceo_fund_outlook to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
