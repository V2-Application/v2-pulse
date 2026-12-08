# Pulse Mart: dashboards from Postgres, not Snowflake (staged 2026-10-29)

## What it does
A dashboard click on a copied dataset reads Postgres on .27, not a Snowflake warehouse.

- **Worker job `mart_sync`** runs every 5 min in a background thread. It never holds up the other jobs.
  - It checks every BI source for changes with `SYSTEM$LAST_CHANGE_COMMIT_TIME`.
  - The check runs in a session whose warehouse does not exist, so it costs no warehouse credits.
  - Snowflake query history showed 0 of its statements ran on a warehouse.
- **Reloads happen only for datasets whose source changed.** They run in fixed slots (:00, :15, :30 and :45 IST), all in one warehouse session.
  - **With a date column:** a per-date count and `HASH_AGG` is taken, and only the dates that differ are pulled. During the day only the newest 7 days are re-checked, so data up to yesterday stays saved and is not read again. Every date is re-verified at night, including a count of the rows the copy really holds.
  - **Without a date column:** the reload is a whole-view count and `HASH_AGG`, and the view is copied again only if those moved.
  - **Live sources** (WM, MIS cashier, PO pending, and so on) reload at most every 15 min, the same freshness as today's 15-min cache. Outside 08:00–22:00 IST, the limit is hourly.
  - **Datasets nobody opened in the last day** catch up at night.
- **Big datasets:**
  - A dataset over 25M rows that has a snapshot date keeps only its newest dates, up to 10M rows.
  - Any other dataset over 25M rows stays on Snowflake: inventory vertical, nav/variant, analytics, DFS, bill-wise and STO sale line.
  - These keep a cache that stays valid until their data changes.
  - A first copy over 2M rows waits for 21:00–08:00 IST.

## Daily timing (IST)
- **22:00–06:00, quiet hours:** schedulers and report builds are still writing, so copies are not refreshed. First copies of new or big datasets may run.
- **06:00, morning refresh:** every dataset is fully re-verified (all saved dates, plus a count of the rows actually held), and changed dates are pulled. This runs whether or not anyone uses the dataset. The last quiet-hours pass waits and starts it at 06:00 exactly. It copies 4 datasets at once (`morning_lanes`), busiest first; every other pass copies one at a time.
- **Daytime:** datasets someone opened in the last day reload when their source changes, at most every 15 min. Copies start only in the first 5-min pass of each :00/:15/:30/:45 slot, so PULSE_WH wakes about 4 times an hour; the passes in between run only the free change check.
- **During quiet hours, users can still open a dashboard.** A copy that has fallen more than 45 min behind its source is answered from Snowflake instead, so it is correct but costs credits.
- **To change the times:** set `morning_refresh_at` and `quiet_from` in `mart.setting` (for example `05:30`). These are Pulse Mart's own settings; no other scheduler or report timing is touched.

## Rollout is earned on live traffic
- A dataset does not serve from Postgres until its copy has matched 10 fresh Snowflake answers and none differed.
- The comparison runs in the background (`mart.shadow_check`), so users still get the Snowflake answer during this period.
- Any of these sends a dashboard back to Snowflake automatically:
  - its copy is more than 45 min behind its source;
  - the sync job has stopped for 30 min;
  - a query fails on the copy.
- Three failed queries in an hour turn serving off for that dataset.

## Other report SQL (masters, table reports)
These still run on Snowflake. Their cache key now includes the change tokens of the objects they read, so a cached answer lasts until the data changes, up to 12 h, instead of 10–60 min. Any of the following falls back to today's time-based cache:
- SQL with an object not fully named;
- SQL with a CTE;
- an untracked source.

## Verified before staging
Verified on a restore of the 29-Oct 02:00 backup against real Snowflake data:
- **Snowflake SQL unchanged:** identical to the live code for 19,997 logged queries across 161 datasets.
- **Replay:** 444 real user queries on 22 datasets gave 0 mismatches. The only differences were ties at a row limit.
- **Speed:** Postgres answered in 4–970 ms, against 200–1,200 ms for Snowflake.
- **Fallbacks tested:** sync stopped, copy broken, kill switch, and incremental repair.

## Switches (no restart needed; settings apply within 30 s)
- Everything back to Snowflake: `PUT /api/v1/admin/bi/mart/settings {"key":"serve","value":"off"}`.
  - Or in SQL: `update mart.setting set value='off' where key='serve'`.
- Stop copying: the same call with `"sync"`.
- One dataset: `PUT /api/v1/admin/bi/mart/datasets/<code> {"serve": false}`.
- Status, copies and shadow record: `GET /api/v1/admin/bi/mart`.
- All of these need the `reports.design` permission. Mutating calls need the `X-CSRF-Token` header.
- Other tunables live in `mart.setting`: `morning_refresh_at`, `quiet_from`, `replay`, `live_min_minutes`, `max_rows`, `window_max_rows`, `restate_days`, `shadow_min_checks`, `auto_serve`.

## Files
- New: `pulse/data/mart.py` and `db/migrations/0016_pulse_mart.sql` (schema `mart`, settings, state, copies `mart.ds_<code>`).
- Changed:
  - `pulse/modules/bi.py`: Postgres dialect, routing, shadow checks, admin API.
  - `pulse/data/gateway.py`: change-aware cache keys.
  - `pulse/worker.py` and `pulse/seed.py`: the `mart_sync` job.
- Originals are in `deploy/backup-mart-2026-10-29/`.

## Go live / roll back
- Go live: run `deploy\update.bat` as Administrator over RDP. It means about 1 min of downtime, so pick a quiet moment.
- Full rollback: copy the four originals back from the backup folder and run `update.bat`. Schema `mart` can stay; nothing else reads it.
