# Snowflake cost work and V2Pulse: summary (29 Oct – 2 Nov 2026)

**Goal:** cut Snowflake cost by 50% (from ~137 credits a day), and stop V2Pulse using credits on every click.

## 1. What is live

| Change | Result |
|---|---|
| **Pulse Mart:** 159 of 178 dashboard datasets are copied into V2Pulse's own Postgres. Live data refreshes every 15 min; history up to yesterday is kept and not re-read. | Dashboard queries on Snowflake fell from ~70,000 to ~7,000 a day. Pages answer in milliseconds to about a second. |
| Each dataset switched only after 10 checks against live Snowflake answers, with automatic fallback to Snowflake. | No wrong data served since the 29-Oct fix (section 2). |
| 06:00 IST full refresh, 4 datasets at a time. Nothing is refreshed 22:00–06:00 while schedulers run. | Done by ~06:07 daily (7–8.5 min). |
| Copies start only at :00/:15/:30/:45. | PULSE_WH wakes ~4 times an hour instead of ~12. |
| Pre-warm runs in the background and skips Postgres-served dashboards. | 9 min → 11 s; the Dump Scheduler is no longer held up. |
| The two MIS explorer jobs check "did anything change?" before waking AKS_WH_XS. | Confirmed: "no change" in under 2 s, without a warehouse. |

**No report or Dump Scheduler timing was changed at any point.**

**Bill so far:** ~150 → ~107 credits a day (a weekend figure). Part of this is NOT a saving: ARS replication stopped on 30 Oct (section 3), so V2_WH's drop returns when it restarts. PULSE_WH went from 11–13.6 to 7.6 credits a day, expected ~3 after the latest changes (to be confirmed).

## 2. Problems found and fixed

- **Design bug, 29 Oct:** the daytime check only looked at the last 7 days, so in-transit and HR copies kept stale rows on older dates. Fixed; every copy was fully re-checked, and the 7 affected datasets re-verified. 3 have switched; the 4 HR ones switch on their next check.
- **Pre-warm** had been blocking the worker for up to ~4 hours a day, since before Pulse Mart. Fixed.

## 3. Waiting on action

1. **Run two SQL scripts as ACCOUNTADMIN** (in Snowsight, or `!` from Claude Code). They are in this folder:
   - `01_cost_tables_task.sql`: cost tables, the `V_BI_COST` view, 95 days of history, and a new daily job at 07:20 IST.
   - `02_monitor_alerts.sql`: gives PULSE_WH's budget alert recipients (currently it notifies nobody).

   Until then, the "Snowflake cost" dashboard is empty and the worker log shows an hourly "`V_BI_COST` does not exist" error, which is harmless.
2. **ARS replication has been stopped since 30-Oct 17:06.** It is Akash's task `ars_intel_replicate_inc` on HOPC622. It needs restarting; the ARS_GOLD reports are stale. Ideally it should also copy only new rows, or ~13–15 credits a day come back.

## 4. Remaining savings (owner-side)

| Item | Est. credits/day | Owner |
|---|---|---|
| CRM ingest polling (39% idle) | ~15 | Dhyanu; needs the August "out of scope" decision reopened |
| SAP loader on WH_SAP_LOAD (42% idle) | ~6–8 | SAP loader owner |
| Nikhil Vig's MIS runs on AKS_WH_L (~10 credits/day; Snowflake user `NIKHIL`) | ~5–8 | Nikhil Vig |
| COMPUTE_WH pollers (47% idle) | ~4–5 | Amjad, Rajat |

These are estimates. With all four the bill should reach roughly 60–70 credits a day, the 50% target. Without the CRM item the floor is ~75–80.

## 5. Where things are

- **Pulse Mart design, switches and rollback:** `deploy\PULSE_MART.md`.
- **Status page** (signed in as a report designer): `http://192.168.151.27:8875/api/v1/admin/bi/mart`.
- **Kill switch** (everything back to Snowflake, no restart): `PUT /api/v1/admin/bi/mart/settings {"key":"serve","value":"off"}`, or SQL `update mart.setting set value='off' where key='serve'`.
- **New or changed code:**
  - `pulse\data\mart.py`, `pulse\data\wake_gate.py` and `pulse\modules\cost_dashboard.py` (new);
  - `pulse\modules\bi.py`, `pulse\data\gateway.py`, `pulse\worker.py`, `pulse\seed.py`, `pulse\modules\hero_catalog.py`, `pulse\modules\mis_var_explorer.py` and `pulse\modules\mis_stmj_explorer.py` (changed);
  - migrations `0016`, `0017` and `0019`.
- **Backups of the originals:**
  - `deploy\backup-mart-2026-10-29\`
  - `deploy\backup-prewarm-2026-11-02\`
  - `deploy\backup-explorer-gate-2026-11-02\`
  - `deploy\backup-cost-dashboard-2026-11-02\`
- **Any change goes live by running `deploy\update.bat` as Administrator** (about 1 min of downtime).
