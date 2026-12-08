# CEO Cockpit — CEO Office department (staged 2026-11-05)

The CEO's exception deck from `Desktop\Ceo dash board.xlsx`, as its own department **CEO Office** (Reports tree
`dept:CEO_OFFICE`, folder "CEO Cockpit") with a page at `/ceo/cockpit`.

## Files
| File | Change |
|---|---|
| `pulse/modules/ceo_cockpit.py` | NEW — API `/api/v1/ceo/cockpit`, `/cockpit/drill`, `PUT /funds`; `seed()` creates the CEO Office dept node, folder and link |
| `pulse/ceo/cockpit.html`, `cockpit.js` | NEW — the page |
| `db/migrations/0021_ceo_fund_outlook.sql` | NEW — `ops.ceo_fund_outlook` (fund outlook entered by Finance) |
| `pulse/app.py` | +router, +`/ceo/cockpit` and `/ceo/cockpit.js` routes |
| `pulse/iam/roles.py` | +`ceo.cockpit.view`, `ceo.funds.edit` (EXEC and FINANCE), module "CEO Office" |
| `pulse/modules/hero_catalog.py` | `seed()` calls `ceo_cockpit.seed` in its own savepoint |

Originals: `deploy\backup-ceo-cockpit-2026-11-05\`. Activate with `deploy\update.bat` (migration 0021 runs, seed creates the dept).

## Snowflake (live)
- `V2RETAIL.PULSE.CEO_CKPT_CELL` / `_DRILL` / `_RUN` / `_MC_SHARE`, procedure `PULSE.SP_CEO_CKPT_BUILD(asof)`; SELECT granted to PULSE_SVC_ROLE.
- Task `PULSE.TSK_CEO_CKPT_DAILY` (09:45 and 14:00 IST, V2_WH) — script `03_task.sql`, **to be run by an admin**.
- Sources and every rule are in the procedure comments and on the page under "How each figure is worked out".

## Who sees it
- The page needs `ceo.cockpit.view` (EXEC, FINANCE, PORTAL_ADMIN). The CEO Office tree is visible to anyone with
  `ct.view_all` / `reports.tree.all` (EXEC, MIS_CENTRAL, PLATFORM) and to users with a scope grant on the CEO_OFFICE dept node.
- Fund outlook entry: `ceo.funds.edit` (EXEC, FINANCE). Every entry is kept and audit-logged (`ceo.funds.set`).

## Rollback
Copy the three originals back from the backup folder, delete `pulse/ceo/` and `pulse/modules/ceo_cockpit.py`, run update.bat.
The dept node / folder / link rows and `ops.ceo_fund_outlook` are harmless if left.
