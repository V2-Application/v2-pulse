---
name: v2pulse-ref-table-families
description: 16-Dec-2026 DC_MJ_TR and ST_MJ_TR column families (REPORTING.T_DC_MJ_TR / T_ST_MJ_TR) in Add columns of every MIS explorer with their key columns
metadata:
  type: project
---

User: "in Add columns add one column family DC_MJ_TR (REPORTING.T_DC_MJ_TR), so presets can use it in any report", then T_ST_MJ_TR also.
Code: `pulse/modules/mis_ref_tables.py` (RefTable per table, list TABLES) + engine hooks `_meta_ref` / `src_for` / `one_key` in
`mis_explorer_engine.py`; badges `mj` / `stmj` in pages/stmj-explorer.js. Ids `K__DCMJTR__*` (486), `K__STMJTR__*` (417).
Tests: tests/modules/mis-ref-tables. Another table = one more RefTable in TABLES (+ a badge for a new kind of key).

- DC_MJ_TR: company figure per maj-cat, in every report with a maj-cat. ST_MJ_TR: one row per store x maj-cat (246,527), in every report
  with both a store and a maj-cat.
- No XLINK build: the newest snapshot is LEFT JOINed live, only when a query shows one of the columns.
- Groups count each key once (SUM DISTINCT k*10^15 + x). Rows that hold one key use MAX (`one_key`) - without it the crore-row
  planning reports went from ~12 s to ~110 s.
- PSF = area-weighted. STR: 0 without stock, blank without sale (the views write 'K'). TRAP: day-wise D<n> STR_K uses TOTAL stock, the
  window STR uses 0001-AVG-STK-V (the first DC_MJ_TR commit 9b5c28a had D<n> STR_K on 0001 stock - wrong, fixed the same day).
- Checked 16-Dec: all 903 columns equal the tables on every key. Check every column, not a sample, when adding a table.
- Key columns: MAJ_CAT / MAJCAT / MJ / MAJOR_CATEGORY, ST_CD / STORE_CODE / STORE, else the level labelled MAJ-CAT / ST-CD (allocation sheets).
- D0 = SNAPSHOT_DATE - 1. Newest snapshot only: older days of Display / Sales Gap show the same figure.
- Grants to DATA_PLATFORM_ADMIN on schema REPORTING. Without SELECT a family disappears from the picker (log "... columns not read"),
  reports keep working. Needs an app restart (new .py).
- Seen while testing: the planning article reports (plnx-pln-art-*) give a slightly different set of store x maj-cat rows on every read,
  with or without these columns (their own source is not deterministic).
Related: [[v2pulse-stmj-explorer]] [[v2pulse-st-article-explorer]]
