-- WEAVE WISE REPORT: approvals of the photos uploaded in Article Creation (public.weave_wise_image, keyed by its id), given on
-- the report (pulse/modules/weave_photo.py). 08-Dec-2026 piyush.
--   ops.weave_photo_approval     = the ticks now: one row per photo and level (L1 / L2 / FINAL / REJECT)
--   ops.weave_photo_approval_log = every tick and untick, with who and when
create table if not exists ops.weave_photo_approval (
  image_id         bigint not null,
  folder_name      text,
  level            text not null check (level in ('L1', 'L2', 'FINAL', 'REJECT')),
  checked_by       text,
  checked_by_name  text,
  checked_at       timestamptz not null default now(),
  remark           text,
  primary key (image_id, level)
);
create table if not exists ops.weave_photo_approval_log (
  id           bigserial primary key,
  image_id     bigint not null,
  folder_name  text,
  level        text not null,
  checked      boolean not null,
  by_emp       text,
  by_name      text,
  remark       text,
  at           timestamptz not null default now()
);
create index if not exists weave_photo_approval_log_image on ops.weave_photo_approval_log (image_id, at);
grant select, insert, update, delete on ops.weave_photo_approval to pulse_app;
grant select, insert on ops.weave_photo_approval_log to pulse_app;
grant usage on all sequences in schema ops to pulse_app;
