-- Report remarks (pulse/modules/remarks.py + static/assets/pulse-remarks.js, 21-Dec-2026): every signed-in user can add a
-- remark on any report page; everyone who can open the page sees all its remarks with name and time, anyone can mark a remark
-- done or reopen it, and a remark can carry one attachment (file kept under settings().remark_dir). Pulse keeps the remarks
-- here; the worker job remarks_sync copies new and changed rows to Snowflake V2RETAIL.PULSE.REPORT_REMARKS every 5 minutes.
create table rpt.report_remark (
  id               uuid primary key default gen_random_uuid(),
  page_key         text not null,                 -- normalised page path, e.g. /reports/view/rxl-report
  page_title       text not null default '',
  report_code      text,                          -- code when the page is /reports/view/<code> or /masters/view/<code>
  body             text not null,
  emp_code         text not null,
  emp_name         text not null default '',
  created_at       timestamptz not null default now(),
  status           text not null default 'OPEN' check (status in ('OPEN', 'DONE')),
  marked_by        text,
  marked_by_name   text,
  marked_at        timestamptz,
  file_name        text,                          -- original name of the attachment
  file_path        text,                          -- stored file, relative to remark_dir
  file_size        int,
  file_type        text,
  deleted_at       timestamptz,
  deleted_by       text,
  changed_at       timestamptz not null default now(),
  synced_at        timestamptz                    -- last copy to Snowflake; null or older than changed_at = still to copy
);
create index report_remark_page on rpt.report_remark (page_key, created_at desc) where deleted_at is null;
create index report_remark_unsynced on rpt.report_remark (changed_at) where synced_at is null or synced_at < changed_at;
grant select, insert, update on rpt.report_remark to pulse_app;

insert into ops.job (code, name, schedule, next_run_at)
values ('remarks_sync', 'Report remarks: copy new and changed remarks to Snowflake PULSE.REPORT_REMARKS', 'every:5m', now())
on conflict (code) do nothing;
