# Report Builder (Dynamic reports > Report grid / Analysis grid) — 2026-10-30

Page `/report-builder` (`?grid=analysis` for the cross-tab). On Reports > Dynamic reports, two cards
("Report grid RAW", "Analysis grid RAW") above the report list open it. The cards appear only after
`update.bat`: overrides.js checks that `/report-builder/app.js` really serves JavaScript.

Flow: department -> data set -> time / product / plant / parameter hierarchy (row level + value filters,
period chips for TD/MTD/... KPIs, date range) -> report type (Report or Gap x One liner or Detailed)
-> KPI groups (Sales, Stock (inventory), Margin, Plan, Gap, Allocation, Counts, Other) and single
columns -> Run. Columns can be dragged or removed (x). Views save per user; report designers can share.
CSV download of the grid.

## Files
- `pulse/rbuilder/index.html`, `pulse/rbuilder/app.js`: the page (all classification is in app.js: DEPTS, CHAIN, GROUP_TOKENS)
- `pulse/modules/rbuilder.py`: saved views API `/api/v1/rbuilder/views` (GET/POST/PUT/DELETE), audited `rbuilder.view.*`
- `db/migrations/0018_rbuilder_view.sql`: table `ops.rbuilder_view`
- `pulse/app.py`: +router, +2 routes (before the catch-all)
- `pulse/modules/bi.py`: + optional `having` on /bi/query (measure conditions after grouping; blank = 0). Used for the gap
  rules, so Gap types return the gap rows of the whole data set, not of the top N. Default empty = no change for other callers.
- `pulse/theme/overrides.js`: `report-builder` in SERVER_PAGES; `builderEntry()` cards

Needs `deploy\update.bat` (runs migration 0018 and restarts).

## Rollback
Copy `deploy\backup-rbuilder-2026-10-30\{app.py, bi.py, overrides.js}` back over the live files, then update.bat.
The new files and table can stay (unused).
