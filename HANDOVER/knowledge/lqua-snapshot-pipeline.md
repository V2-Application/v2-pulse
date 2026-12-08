---
name: lqua-snapshot-pipeline
description: BRONZE.LQUA nightly full reload + LQUA_SNAPSHOT (keeps 3 runs) + frozen ARCHIVE + V_LQUA_SNAPSHOT_ALL union; SYNC_LOG times are UTC so SNAP_DATE = prior IST day
metadata:
  type: project
  modified: 2026-09-25T06:14:07.626Z
---

- BRONZE.LQUA (28 cols): full TRUNCATE+INSERT from LQUA_INCR_STG by SAP_SYNC_SVC, run_id `dot24-YYYYMMDDHHMM-LQUA`, cron 18:35 UTC (00:05 IST), lands ~00:45 IST (~40 min). Logged in BRONZE.SYNC_LOG (TABLE_NAME='LQUA').
- BRONZE.LQUA_SNAPSHOT (LQUA + SNAP_DATE, SNAP_TS, SRC_RUN_ID, SRC_ROW_COUNT): task TSK_LQUA_SNAPSHOT (hourly, IST) calls SP_LQUA_SNAPSHOT → captures once per successful SYNC_LOG run if live count = TARGET_COUNT, then keeps only the 3 most recent SRC_RUN_IDs.
- SYNC_LOG timestamps are actually UTC (proc comment wrongly says IST), so SNAP_DATE = UTC date of load end = previous IST day; a late-morning IST rerun shares a SNAP_DATE with that night's run.
- BRONZE.LQUA_SNAPSHOT_ARCHIVE: one-off manual copy created 2026-09-09 with only 03/04/05/09 Sep; nothing feeds it, so history between gets lost.
- SILVER.V_LQUA_SNAPSHOT_ALL = ARCHIVE UNION ALL SNAPSHOT (dates not already in archive).
- Observed 2026-09-22 18:35 UTC run missing entirely; recovered by 07:10 UTC rerun on 09-23.

**Why:** users ask for LQUA load timing/trends; snapshot tables look like history but only hold ~3 days.
**How to apply:** for a trend going back further than 3 runs, use SYNC_LOG (row counts per run), not the snapshot tables.
