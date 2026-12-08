# V2Pulse

V2 Retail's intranet portal and MIS: FastAPI (Python 3.11) + Postgres 16 + Snowflake (`V2RETAIL.PULSE`),
served from DataCenter (192.168.151.27, port 8881) as the Windows services `V2Pulse`, `V2PulseWorker` and `V2PulseDB`.

This repository is the **central copy of all V2Pulse code**. It holds the code deployed on the share, plus the build SQL, tests
and tools that until now lived only on individual laptops.

## Layout

| Path | What | Same as the share? |
|---|---|---|
| `pulse/` | The application: API, worker, modules, MIS engine/UI, server pages, built SPA (`pulse/static`) | yes, mirrors `\\DataCenter\Python\v2pulse\pulse` |
| `db/migrations/` | Postgres migrations, applied in order by `pulse/migrate.py` | yes |
| `deploy/` | Install/update scripts (`update.bat`, `setup.bat`, ...), Snowflake setup SQL, per-module deploy notes (`*.md`) | yes, without the `backup-*` folders |
| `HANDOVER/` | Handover guide, Claude Code instructions, `knowledge/*.md` notes per report, fetch/deploy tools | yes |
| `env.bat.example`, `requirements.txt` | Settings template and Python dependencies | yes |
| `snowflake/<module>/` | Build SQL for modules whose Snowflake objects are not in `deploy/` (CEO cockpit, ALC MR-ST, vendor gap/perf, T&A gap KPI, B&M dashboards) | repo only |
| `tests/` | Phase 0 pytest suite (`pytest tests`, needs a dev Postgres: `python tools/devdb.py`) | repo only |
| `tests/modules/<module>/` | Per-module checks; the `--live` ones query Snowflake through the local `snowflake-ops` helper | repo only |
| `tools/` | Dev Postgres (`devdb.py`), Pulse Mart regression harness | repo only |
| `web/` | React/Vite SPA source **from Phase 0 (Oct-2026)**. The live bundle in `pulse/static` was built from a later source that was lost, so do not rebuild from `web/` and overwrite `pulse/static`. UI changes since then are made in server pages and in `pulse/theme`. | repo only |
| `docs/` | API notes and per-module READMEs | repo only |

## Never commit

`env.bat`, `keys\`, `logs\`, `venv\`, `pgsql\`, `_pulsebak\`, `deploy\backup-*`, `*.bak*`. `.gitignore` covers these.
Settings and secrets live only in `env.bat` on the server.

## Working with the repo and the share

The share is what runs, and other developers still edit it directly. Until everyone works through git:

1. **Before a change:** pull, then compare with the share (`HANDOVER/tools/pulse_fetch.sh`). If the share has changed, commit that first as "sync from share".
2. Make the change on a branch, commit, then deploy with `HANDOVER/tools/pulse_deploy.sh`. It checks for conflicts and makes a backup.
3. If `.py`/`.sql` changed, run `deploy\update.bat` as Administrator on DataCenter, then check `/healthz`.
4. Push and merge to `main`, so `main` always equals what is deployed.

See `HANDOVER/HANDOVER.md` for access, the deploy routine and the business rules, and `HANDOVER/CLAUDE.md` for Claude Code.

## Branches

- `main`: the code deployed on DataCenter.
- `wip/assist-sql-mode`: an undeployed version of `pulse/modules/assist.py` (19-Oct-2026). It lets the "Ask me a question" panel run read-only Snowflake SQL, with a deny-list for HR/pay data. It has never been live.
