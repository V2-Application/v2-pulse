# Snowflake platform: cost and speed controls (Nov 2026)

Scripts that changed the Snowflake account itself (not V2Pulse code). They run from a Windows PC with
`snowflake-ops\sfconn.py` (key-pair connection helper, kept out of git: it points at the private key).

| Folder | What it does | Live objects |
| --- | --- | --- |
| `runaway-guard/` | 5-minute watchdog that cancels a person's ad-hoc query running > 30 min while others queue; statement time limits on every warehouse | `V2RETAIL.WH_GUARD.TSK_CANCEL_RUNAWAY`, `WH_GUARD.CANCEL_LOG`, `WH_GUARD.CONFIG` |
| `dashboard-snapshots/` | Heavy Pulse dashboard views served from 30-minute transient snapshot tables (PRD, hub in-transit, GRT put-away, CO C-article, RXL daily, vendor GRT, GRC vs put-away) | `PULSE.SNAP_CONFIG`, `PULSE.SP_SNAP_REFRESH_ALL()`, task `PULSE.TSK_PRD_SNAP_REFRESH`, `PULSE.SNAP_LOG`; original logic in `PULSE.<view>_LIVE` |
| `dashboard-snapshots/view-backups/` | The view definitions before the switch (undo) | |
| `serverless-tasks/` | Analysis of which scheduled tasks wake warehouses, and the move of 153 short tasks to serverless | `undo_*.json` = original warehouse per task |
| `cost-budget/` | Daily cost tables, budget alerts ($300/day target), same-day pace alerts at 14:00 / 18:00 IST | `PULSE.COST_BUDGET`, `PULSE.SP_COST_BUDGET_ALERT`, `PULSE.SP_COST_PACE_ALERT` |

`tools/patch_explorer_guard.py` added the explorer rebuild guard (`rebuild_guard`) now in `pulse/modules/mis_var_explorer.py`.
