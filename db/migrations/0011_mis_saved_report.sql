-- MIS pages: named saved reports (a page's picks - group by, measures, filters, date rule ...) that can be shared,
-- listed in a gallery, opened at /mis/<page>/r/<slug> and scheduled as a dump. First user: the TNA Report page.
-- DFS has no saved TNA reports; this is V2Pulse's own table (MIS reports stay in Snowflake BRONZE.MIS_REPORT_DEF).
create table ops.mis_saved_report (
  id               bigserial primary key,
  page             text not null,
  slug             text not null,
  name             text not null,
  description      text not null default '',
  definition       jsonb not null default '{}',
  is_shared        boolean not null default false,
  show_in_sidebar  boolean not null default true,
  created_by       text not null,          -- employee code
  updated_by       text,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  is_deleted       boolean not null default false
);
create unique index mis_saved_report_page_slug on ops.mis_saved_report (page, slug) where not is_deleted;
grant select, insert, update, delete on ops.mis_saved_report to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
