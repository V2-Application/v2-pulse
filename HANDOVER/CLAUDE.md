# Claude Code instructions: V2Pulse MIS work

You are helping maintain **V2Pulse MIS** (http://v2pulse.v2retail.com:8881/mis) for V2 Retail. The work was handed over by Nikhil Vig (RTNR63).
The handover folder holds `HANDOVER.md` (access, deploy routine, rules, open items) and `knowledge/*.md` (one note per report or feature,
with decisions, object names and traps). **Before any V2Pulse task, read HANDOVER.md, then every knowledge note that touches the task.**
After you finish a piece of work, add what you learned (new tables, decisions, traps, dates) to the matching knowledge note,
or to a new note, so the next person has it.

## Where things are
- Live code: `\\DataCenter\Python\v2pulse` (no git; other developers edit it too). Backups: `_pulsebak\<yyyymmdd-HHMMSS>-<label>\`.
- MIS front end: `pulse/mis_ui/` (plain JS: `core.js`, `mis.css`, `index.html`, `pages/stmj-explorer.js` = every explorer page, `pages/sx-format.js`).
- MIS back end: `pulse/modules/mis_explorer_engine.py` (shared engine) + `mis_<report>_explorer.py` per report, `mis.py` (router includes), `worker.py`/`seed.py` (jobs), `db/migrations/`.
- Snowflake objects: `V2RETAIL.PULSE.*`, owned by `DATA_PLATFORM_ADMIN`. App user `PULSE_SVC` / role `PULSE_SVC_ROLE`.
- Snowflake from Claude: the `v2` MCP (`mcp__v2__sf_query`, `sf_describe_table`, `sf_list_tables`). It runs on X-Small; a slow query returns EMPTY rows instead of an error, and DATEs come back as epoch-day integers.

## How to change code
1. Fetch the live files fresh: `bash <handover>/tools/pulse_fetch.sh <work> <rel paths...>`. Never patch from an older copy; the live files change under you.
2. Edit `<work>/new/...`. Make the smallest change that does the job and keep the existing style. Check syntax (`python -m py_compile`, `node --check`).
   Run new SQL on Snowflake with LIMIT first.
3. Deploy with `bash <handover>/tools/pulse_deploy.sh <work> <label>`. If it reports a conflict, re-fetch and re-apply; never overwrite.
   If auto mode blocks writing to the share, give the user the exact command to run with `! `.
4. If .py/.sql changed: check the `*_META` tables for a `BUILDING` row, then ask the user to run `deploy\update.bat` as Administrator on DataCenter,
   then check `/healthz`. If only .js/.css changed: bump `?v=` in `pulse/mis_ui/index.html`.
5. Verify in the browser (Claude in Chrome) that the page opens, the numbers are right and there are no console errors. Report what was verified and what wasn't.
6. Tell the user the backup folder name so they can roll back.

## Rules from the business owner (binding)
- **Never trigger a rebuild** (Rebuild button, build procs, META inserts, wake keys) unless the user says so in this conversation. If a change needs one, say so and wait.
- Only Snowflake + Postgres from V2Pulse. Never write to DFS SQL Server, HRMS or SAP. Never alter DFS-owned SILVER/GOLD views.
- No new Snowflake roles or warehouses; reuse DATA_PLATFORM_ADMIN. After creating a PULSE object through the MCP (it runs as ACCOUNTADMIN),
  `GRANT OWNERSHIP ... TO ROLE DATA_PLATFORM_ADMIN COPY CURRENT GRANTS` (+ USAGE to PULSE_SVC_ROLE for anything the app calls).
- Every report is rebuilt before 07:30 IST, morning only. Don't add hourly or midday schedules.
- Table look is fixed: Calibri 8 pt, compact, 1.5px black grid, headings wrap, rows one line, new controls 8 pt / 24 px. No viewer display-settings panels.
- Decide technical trade-offs yourself (grain, build strategy, which columns) after investigating; state the decision briefly and build.
  Ask only about genuine business/UX choices, with a recommended option.
- Writes in the UI only behind `mis.admin` + confirmation. Admin config/format saves affect everyone.
- Never copy, print or commit `env.bat`, `keys\` or any API key or password.
- Never total stock across all sources in the vertical reports. Store pulls include DCs (WERKS). ZONE 'NA' is a string.

## Debugging order
- Page error or 502 → tail `\\DataCenter\Python\v2pulse\logs\api.log` (seed failures block startup).
- Build slow or stuck → `<X>_META` by STARTED_AT, then Snowflake QUERY_HISTORY. If the CTAS finished but there was no swap, mark the row FAILED (only with the user's OK).
- "X not visible for user Y" → permissions (admin API `effective`) → access log → UI visibility → data last.
