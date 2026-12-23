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
- 22-Dec-2026: DC_MJ_GEN_CLR_TR (REPORTING.T_DC_MJ_GEN_CLR_TR, ids `K__DCGCTR__*`, badge `gc`): company figure per maj-cat x generic
  article x new colour, 40 columns, in every report with those three keys. Rows without a colour have no match (blank).
- 22-Dec-2026: VW_MIS_ST_MJ_GEN_CLR / VW_MIS_DC_MJ_GEN_CLR got TR_ / TS_ / TC_ columns = these same snapshots (TR_ = *_GEN_CLR_TR, TS_ =
  ST_MJ_TR, TC_ = DC_MJ_TR). New in V2Pulse: `PSF % of maj-cat` (RefTable.of / pct(), ids `..._PSF_PCT`) = 100 x PSF / the maj-cat's PSF;
  needs both tables. Blank where the row has no area (the view shows 0). DC Generic's key GEN_ART added to KEY_COLS.
  H/V: ST view E_NOW__ARTICLE_HV = ST-ARTICLE level ART_HV (ARTICLE H/V); DC view TR_NOW__HV_STATUS = DC Generic level HV_TR
  (TR-H/V-STATUS, mis_dc_rpt.hv_tr_sql, joined live, newest snapshot for every as-at day). Not DC Generic's own H-V-STATUS (vs division).
  ST view got TR_NOW__HV_STATUS too (22-Dec 12:56) = ST-ARTICLE level HV_TR, same rule (mis_ref_tables.hv_status). TRAP: the join costs
  seconds on 4 crore rows, so ST-ARTICLE's FROM carries the comment /*HV_TR*/ and _hv_tr puts the join in only when the SQL names
  HV_STATUS_TR (reads via _read_x, export via Explorer.fix_sql).
Related: [[v2pulse-stmj-explorer]] [[v2pulse-st-article-explorer]]
