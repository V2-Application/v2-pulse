---
name: v2pulse-dc-mj-tr-family
description: 16-Dec-2026 DC_MJ_TR column family (REPORTING.T_DC_MJ_TR) offered in Add columns of every MIS explorer with a maj-cat column
metadata:
  type: project
---

User: "under MIS workspace in Add columns add one column family DC_MJ_TR, source REPORTING.T_DC_MJ_TR, so presets can use it in any report".
Code: `pulse/modules/mis_ref_dc_mj_tr.py` (catalogue 486 cols, snapshot state, join) + engine hooks `_meta_ref` / `src_for` / `one_key`
in `mis_explorer_engine.py`; badge "maj-cat figure" (level `mj`) in pages/stmj-explorer.js. Ids `K__DCMJTR__<column>`. Tests: tests/modules/ref-dc-mj-tr.

- No XLINK build: the newest snapshot (~1,530 rows) is LEFT JOINed live, only when a query shows one of its columns.
- Company figure per maj-cat, repeated on each row; groups count each maj-cat once (SUM DISTINCT k*10^15 + x). Rows / group-bys that hold
  one maj-cat use MAX instead (`one_key`) - without it the crore-row planning reports went from ~12 s to ~110 s.
- PSF = area-weighted, STR = 0001 stock / cost of sale per day; fixture / density blank above one value.
- Maj-cat column: MAJ_CAT, MAJCAT, MJ, MAJOR_CATEGORY, else the level labelled MAJ-CAT / MJ (allocation sheets C04, C07...).
- D0 = SNAPSHOT_DATE - 1 (checked 16-Dec). Newest snapshot only: older days of Display / Sales Gap show the same figure.
- Grants to DATA_PLATFORM_ADMIN: USAGE on schema REPORTING + SELECT on the table. A CREATE OR REPLACE without COPY GRANTS drops them -> the
  family disappears from the picker (log line "DC_MJ_TR columns not read"), reports keep working. Needs an app restart (new .py).
Related: [[v2pulse-stmj-explorer]] [[v2pulse-st-article-explorer]]
