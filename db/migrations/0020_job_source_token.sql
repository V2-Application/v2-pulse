-- Change gate for scheduled Snowflake reads (first user: hr_sync).
-- hr_sync read its four PULSE views every hour, and each read woke PULSE_WH for a 60-second minimum
-- (24 wakes a day, 22 of them for unchanged data; HRMS loads ~06:00, the store hierarchy changes a few
-- times a day). The job now asks the free change tokens first (no warehouse) and reads only when one moved,
-- or when the last full read is older than its safety interval.
create table if not exists mart.job_token (
    job        text primary key,
    token      text,
    full_at    timestamptz,
    skipped_at timestamptz,
    skips      bigint not null default 0
);
grant select, insert, update, delete on mart.job_token to pulse_app;
