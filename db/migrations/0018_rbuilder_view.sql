-- Report builder (/report-builder, pulse/modules/rbuilder.py): a user's custom grid saved under a name - department,
-- data set, hierarchy levels and filters, report type (Report / Gap x One liner / Detailed), KPI columns, pivot.
-- Own views only, unless shared (reports.design) - then everyone who may open the data set sees it.
create table ops.rbuilder_view (
  id          bigserial primary key,
  name        text not null,
  dept        text not null default '',
  dataset     text not null,
  grid        text not null default 'report' check (grid in ('report', 'analysis')),
  definition  jsonb not null default '{}',
  is_shared   boolean not null default false,
  created_by  text not null,          -- employee code
  updated_by  text,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  is_deleted  boolean not null default false
);
create index rbuilder_view_owner on ops.rbuilder_view (created_by) where not is_deleted;
grant select, insert, update, delete on ops.rbuilder_view to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
