# B&M Head Cockpit — deploy note (2026-11-23)

Page `/bm/cockpit`, linked from the B&M (SOURCING) Reports tree, folder **B&M Cockpit**.
One page, four blocks (Sale & margin, Inventory, Buying, Supply), 13 RAG KPIs.
Added later on 2026-11-23: Buying > **MSA + store stock vs PR** (STK_VS_PR): per category MSA stock (V02 at DH24 + DW01, latest
ARS session), store stock, this month's PR / received / to come, sale MTD qty + value, projected month sale, and cover with and
without the PR still to come (RAG on the latter, G 45-120 d). Needs FACT columns X4..X6 (added). A tile drills
company → division → major category → item (PO / vendor / article). Any row can get an action:
owner + due date + note, tracked open / done / dropped with a full log.

## Files
New:
- `pulse/modules/bm_cockpit.py` — API `/api/v1/bm/*` (cockpit, drill, owners, actions) + `seed()`
- `pulse/bm/cockpit.html`, `pulse/bm/cockpit.js` — the page
- `db/migrations/0024_bm_actions.sql` — `ops.bm_action`, `ops.bm_action_log`

Changed (backups in `deploy/backup-bm-cockpit-2026-11-23/`):
- `pulse/app.py` — router + `/bm/cockpit` and `/bm/cockpit.js` routes
- `pulse/iam/roles.py` — permissions `bm.cockpit.view` / `bm.cockpit.act`;
  view+act for EXEC, SOURCING, MERCH; view for MIS_CENTRAL
- `pulse/modules/hero_catalog.py` — calls `bm_cockpit.seed()` in its own savepoint

## Go live
Run `deploy\update.bat` as Administrator (it migrates 0024 and restarts the service).
Confirm the restart via the new rotated `logs\api-<ts>.log`.

## Access
- A **customised** system role keeps its permissions (the live EXEC role is customised), so
  EXEC holders may not get the new permissions automatically.
- `seed()` creates the grantable role **BM_COCKPIT** (view + act). Grant it in Admin → Users
  to the B&M head and to anyone else who needs it.

## Data
Snowflake `V2RETAIL.PULSE.BM_CKPT_FACT` / `_KPI` / `_RUN`, view `V_BM_CKPT_SCOPE`,
procedure `SP_BM_CKPT_BUILD()` (~50 s on V2_WH), task `TSK_BM_CKPT_DAILY` at 07:20 / 11:20 / 15:20 IST
(20 min after the CEO Cockpit task, which refreshes the category budget share this build reads).

RAG thresholds are rows of `PULSE.BM_CKPT_KPI` (G_LO/G_HI/A_LO/A_HI, RULE_TEXT): update a row and the
next build recolours. Source SQL: `Projects\bm-cockpit\snowflake\` on the builder's laptop.

## 14-Dec-2026: folder removed from the B&M tree
The user asked to remove the **B&M Cockpit** folder so that the B&M (SOURCING) Reports tree shows only the B&M folders.
`bm_cockpit.seed()` now deletes the cockpit link from that folder and archives the folder (only if it is then empty) at
startup, and no longer re-creates either. The page `/bm/cockpit`, its API, the role BM_COCKPIT and the Snowflake task are
unchanged. Roll back by reverting the PR: the old seed re-creates the folder and the link at the next start.
Same day: the folder was renamed **B&M** on the live site, B&M DASHBOARD (`/reports/dynamic/6297b3ba-…`) was added to it
(One liner: the library puts every DASHBOARD there) and removed from SALES (library edits, not code). The seed therefore
removes the cockpit link from any folder of the SOURCING tree, and archives only an empty folder still named 'B&M Cockpit'.
