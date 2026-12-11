# STORE PRD-0005 - HU x Article: SLOC 0005 opening / 0005<->0018 / closing (TD, MTD)

V2Pulse master `wm-store-prd-0005-hu-art` (11-Dec-2026). Base data = Anupam's `PULSE.V_WM_STORE_PRD_0005_HU_ART`
(`GOLD.STORE_PRD_0005_HU_ART`, built ~07:00, latest closing date only) - not changed.

| File | What |
|---|---|
| `2026-12-11_0005_0018_moves_view.sql` | `PULSE.V_WM_STORE_PRD_0005_HU_ART_MV` = base + 8 columns |
| `2026-12-11_table_and_daily_task.sql` | table `PULSE.WM_STORE_PRD_0005_HU_ART_MV` (the view is ~30 s per page) + task `TASK_REFRESH_STORE_PRD_0005_MV` 07:40 / 10:40 IST |
| `v2pulse_master_update.js` | the V2Pulse admin-API change: master source -> the table, 8 columns after VALUE (`restore` puts the old master back) |
| `2026-12-11_ROLLBACK.sql` | drops task, table, view (after the master restore) |

Rules (D = closing date):
- 0005 OPENING TD = SILVER.FACT_STOCK SLOC 0005 at D-1; MTD = at the last day of the previous month.
- SCANNED 0001 TO 0018 / 0018 TO 0005 (0001 -> 0018 replaced 0005 -> 0018 on 11-Dec, user) = BRONZE.MATDOC mvt 311/312, issuing line (SHKZG H, LGORT = from, UMLGO = to); TD = BUDAT D, MTD = 1st of month..D.
- 0005 CLOSING TD / MTD = SLOC 0005 stock at D.
- Figures on the first HU line of each store x article (others 0) so totals add up; STOCK_TYPE `NO CLOSING STOCK` = opening or move but no 0005 stock at D.
- SLOC 0005 = Grt Stock, 0018 = ST-GRT-PRCESSING (barely used on 11-Dec: only 0018 -> 0005, 223 qty in Dec).
