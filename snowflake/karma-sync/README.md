# Karma → Snowflake sync (the feed behind V2Pulse's Karma reports)

V2Pulse does not read the Karma app directly. Every night the Karma app's own Supabase project copies its
report snapshots into Snowflake `V2RETAIL.KARMA.*`, and V2Pulse reads those:

| Karma (Supabase `TaskTrackerKarma`) | Snowflake | V2Pulse |
|---|---|---|
| `yes_no_export_snapshot` | `KARMA.YES_NO_REPORT` | Karma Detailed (`PULSE.KYND_*`), Karma Review Report, Retail Ops ZM / CM / Territory Yes/No, Karma HO productivity |
| `all_tasks_export_snapshot` | `KARMA.TASKS_REPORT` | Karma All Tasks, Karma HO productivity |
| `emp_report_snapshot` | `KARMA.EMP_REPORT` | Karma Emp Report |
| `helpdesk_issue_export_v` | `KARMA.ISSUE_REPORT` | Karma All Issues, issue trackers |

The copy is done by the Supabase edge function `snowflake-sync`, started by pg_cron jobs `snowflake-karma-*`
at 22:30 UTC (04:00 IST). The function and its SQL live in that Supabase project, **not** in this app; the
files here are the record of what is deployed there:

- `snowflake-sync/index.ts` — the edge function (version 21, 24-Dec-2026).
- `01_sync_hardening.sql` — the Postgres functions, columns and cron jobs added on 24-Dec-2026.

Nothing in this folder is run by V2Pulse or by its deploy.

## What went wrong on 21–24 Dec 2026

Karma Detailed showed about 10% of the Yes/No rows for every employee (140,000 of 1,344,596). Two faults in
the sync, both made worse by it emptying the Snowflake table before loading:

1. **Worker killed without a trace.** A Supabase edge worker gets about 2 seconds of CPU. The sync used that
   up after ~65,000 rows and the worker was shut down (`CPU Time exceeded` in the function log, HTTP 546
   `WORKER_RESOURCE_LIMIT`), leaving a log row stuck at `running`.
2. **Page read timeout.** Reads go through PostgREST with an 8-second limit. A 5,000-row page took 3.4 s
   on an idle database and timed out when the All Tasks sync ran next to it.

## How it works now

- A full load goes into `<target>__LOAD` and replaces the live table in one statement after the last page,
  so a failed run leaves yesterday's complete data in place.
- A failed page read is retried up to five times with a smaller page.
- Each worker stops after 32M characters of payload (about 35,000 Yes/No rows), saves its position in
  `snowflake_sync_logs.resume` with status `paused`, and retires itself.
- `snowflake_sync_watchdog()` runs every 20 seconds and re-posts paused runs, and runs whose worker has
  shown no result for 3 minutes.
- The Yes/No snapshot is built in `item_id` order, which makes the page reads sequential.

A full Yes/No load takes about 30 minutes.

## Checking it

In the Karma Supabase SQL editor:

```sql
select source_table, last_status, last_run_at at time zone 'Asia/Kolkata' from snowflake_sync_config where enabled;

select rows_read, started_at at time zone 'Asia/Kolkata', status, error_text
from snowflake_sync_logs where source_table = 'yes_no_export_snapshot' order by started_at desc limit 20;

select count(*) from yes_no_export_snapshot;   -- must equal the row count below
```

In Snowflake (PULSE_SVC_ROLE cannot read `KARMA`, but `KYND_DETAIL` carries the same rows):

```sql
select count(*), max(C001) from V2RETAIL.PULSE.KYND_DETAIL;
```

A healthy run is a series of `paused` rows 35,000 apart ending in one `success` row whose `rows_read` equals
the snapshot count. Rows marked `worker ended without a result; resumed by watchdog` mean a worker died and
the run carried on.

## Re-running a load by hand

```sql
select public.snowflake_sync_chain('{"tables":["yes_no_export_snapshot"]}'::jsonb);
```

This reloads from the snapshot taken at 04:00. To pick up entries made since then, run
`select public.refresh_yes_no_snapshot();` first; it locks the snapshot table for about two minutes.
