# MIS Fast Copy page Implementation Plan

**Goal:** an admin page that controls the DuckDB fast copies. **Spec:** ../specs/2026-12-26-mis-fast-copy-page-design.md
**Architecture:** `mis_fast_copy_store.py` owns the state in Postgres (cached 5 s); `mis_fast_copy.py` reads, builds and reports
through it; `mis_fast_copy_admin.py` is the API; `pages/fast-copy.js` is the page.

- [x] 1 Store: migration 0058, `config()`, `mark()`, `take_request()`, `import_env()`; tests: last known kept, import once
- [x] 2 Engine: names / limits from the store, views refused, stop when switched off, delete files, progress, requests during a run
- [x] 3 API: GET, PUT table, POST refresh / delete-copy, PUT settings; `mis.admin` only, audited; tests incl. 403 / view / limits
- [x] 4 Page, menu entry (admins), script versions
- [x] 5 Check on a throwaway Postgres and in a browser

## Review Focus
- OFF while its copy is being made: the copy stops and is not used
- Delete while web processes have the file open (Windows lock): retried, never an error on a report
- Worker not running: the page says so instead of "Copying" for ever
- Postgres not reachable: reports keep working with the last known settings
- Dev starts first with an empty PULSE_FAST_COPY: it must not use up the one-time import
