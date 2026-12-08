-- B&M > PPT TO PO > PPT TO PO REPORT, tab DETAILS (07-Dec-2026 piyush): one shared, user-edited sheet in the format of
-- Desktop\PRESENTATION  CMP COST FORMAT.xlsx ("VENDOR PPT TO PRESENTATION": REC DT .. REMARKS). API: pulse/modules/ppt_cost.py.
-- One row per sheet row; the cells are in data (field -> text). sort_key orders the rows (drag to move = new sort_key).
-- Delete is soft (deleted_at), so a wrong delete can be undone by hand.
create table if not exists ops.ppt_cost_row (
  id               bigserial primary key,
  sort_key         double precision not null,
  data             jsonb not null default '{}',
  created_by       text,
  created_by_name  text,
  updated_by       text,
  updated_by_name  text,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  deleted_at       timestamptz
);
create index if not exists ppt_cost_row_live on ops.ppt_cost_row (sort_key) where deleted_at is null;
grant select, insert, update on ops.ppt_cost_row to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
