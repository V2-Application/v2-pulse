-- CEO Cockpit (/ceo/cockpit, pulse/modules/ceo_cockpit.py), Phase 3 of the CMD change report (2026-12-07): actions and
-- acknowledgements logged against a line of the page, so the CMD sees the latest note without opening the record.
-- A line is identified by scope + code and stays the same while the numbers change day to day:
--   STORE  / store code        (any store line, in any detail window or on the store page)
--   DIV    / division code     (division / category lines)
--   RULE   / attention rule    (a needs-attention item, e.g. HUB_GT15; kind 'ack' = acknowledged, it stays listed until it recovers)
--   ENT    / '<ENT>:<code>'    (any other drill line: an RDC, hub, gate entry, PO ...)
-- Every entry is kept (append-only); the page shows the latest per line and the history on demand.
create table ops.ceo_note (
  id            bigserial primary key,
  scope         text not null check (scope in ('STORE', 'DIV', 'RULE', 'ENT')),
  code          text not null,
  kind          text not null check (kind in ('ack', 'action', 'note', 'resolved')),
  note          text not null default '',
  action_date   date,                   -- date of the action / target date, as the owner enters it
  as_of         date,                   -- cockpit day the note was logged on
  entered_by    text not null,          -- employee code
  entered_name  text not null default '',
  entered_at    timestamptz not null default now()
);
create index ceo_note_line on ops.ceo_note (scope, code, entered_at desc);
grant select, insert on ops.ceo_note to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
