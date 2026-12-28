# MIS fast copy: controlled from a page, not from env.bat

Date: 26-Dec-2026 · Page: `/mis/fast-copy` (MIS workspace > Operations) · Approved in chat 26-Dec-2026

## Intent
Nikhil must be able to choose which Snowflake tables have a DuckDB copy, and see how each copy is doing, inside the MIS
workspace. Until now each change was an edit of env.bat and a restart of the services.

## Decisions
- Only `mis.admin` (Portal Admin, Platform, Central MIS) sees and uses the page. Every change goes to the audit log.
- The list = the tables already added to the MIS workspace. Views are refused: their "last altered" time does not move with
  their data, so a copy could show old figures.
- ON / OFF per table + one master switch; works within seconds, no restart. OFF = Snowflake answers.
- Settings: memory and threads per web process, minutes between checks (= the schedule of job `mis_fast_copy`).
- Refresh now = download again. Delete copy only while the table is OFF.
- State in Postgres. Settings unreadable = the last known ones; never read = off (Snowflake answers).
- PULSE_FAST_COPY is imported once, then ignored. The folder stays a server setting, shown read only.
- Dev shares the live database but has no copies and no worker: what the page shows about a copy is written to the database
  by the worker; "reports read from" is what the server showing the page does itself.

## Approaches
1. Settings in Postgres + page (picked). 2. A page that edits env.bat: still a restart, and writes to a file with passwords.
3. Settings in Snowflake: depends on the system the copy is there to avoid waiting for.

## Not in this change
Automatic choice of tables, changing the folder from the page, copies on the dev server.
