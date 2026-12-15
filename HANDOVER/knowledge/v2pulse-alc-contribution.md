---
name: v2pulse-alc-contribution
description: Reports > Allocation > ALLOCATION > CONTRIBUTION % (15-Dec-2026) - 8 contribution-% explorers over AKS_SILVER SLV_MTF_*CONT_* views, current month only, self-updating; sources, decisions, traps
metadata:
  type: reference
  modified: 2026-12-15
---

What: user made a folder "CONTRIBUTION %" ("around 8 reports"), then pasted the DFS guide "Contribution % data: how to retrieve
it from Snowflake" (source: DFS portal Transfer In Plan (Monthly) > Bulk Upload > Contribution %), then: "create 8 specific views
for this and show that data there... make it automatic it updates itself". Folder: Allocation > ALLOCATION > CONTRIBUTION %
(after MASTER; see [[v2pulse-alc-store-master]]).

## Source (AKS_SILVER, read only; never AKS_BRONZE - it keeps old / failed loads)
Per level: long view SLV_MTF_ST_CONT_<L> (store x MAJ_CAT x SUB_VALUE x MONTH), wide _W, combined VW_MTF_CONT_<L>; RDC long view
SLV_MTF_CONT_<L> (RDC_CD only 'CO', + SSN, RDC_NM, SEG, DIV, SUB_DIV; VND also VENDOR_NM). CONT_PCT is a FRACTION; per store x
MAJ_CAT x month the values add to 1. Updated on every portal upload (no schedule). Months loaded 15-Dec: DEC-2026..NOV-2027.
Levels: SEG, MVGR (=FAB_MAIN_MVGR_1), SZ, VND (VENDOR_CD), YRN (=FAB_MAIN_MVGR_2), FIT, WV1 (WEAVE_1), CLR.
**Trap:** store VND and CLR views are EMPTY (store data frozen before 10-Nov-2026) -> those two reports read the RDC views.

## Objects
- 8 views `V2RETAIL.PULSE.V_RPT_ALC_CONT_<L>` (deploy\37_alc_contribution_views.sql, owner DPA, SELECT to PULSE_SVC_ROLE).
  **Current month only**: `WHERE MONTH_DATE = DATE_TRUNC('MONTH', CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE)` -
  live over the source and rolls to the next month on the 1st by itself; no copy, task or rebuild. CONT_PCT x 100.
  Store views add ST_NM (SLV_DIM_STORE), ZONE / REG (MIS store master), SEG / DIV / SUB_DIV (DIM_PRODUCT_V2 by MAJ_CAT; in the
  SEG report the hierarchy segment is MJ_SEG because SEG is the value column). Checked DEC-2026 rows and SUM(CONT_PCT) = source
  for all 8 (SEG 1,455,072 / MVGR 682,986 / SZ 1,964,444 / VND 3,910 / YRN 3,100,595 / FIT 1,304,820 / WV1 1,886,717 / CLR 22,570).
  First version had all 12 months: the explorer's meta query (GROUP BY month over up to 37 M rows + joins) timed out -> current month.
- 8 explorers `alc-cont-<l>` (mis_alc_explorers.json + RPT entries in stmj-explorer.js), titles "CONT % - <portal level>".
  Measures: CONT % = AVG(CONT_PCT) (the row's value; average in subtotals), CONT % SUM = SUM (100 per store x MAJ_CAT; a check).
  pick_default current + pick_show session (see [[v2pulse-alc-auto-sale-live]]). Page queries ~4-7 s (1-3 M rows).
- Library: deploy\add_alc_contribution_folder.sql/.bat (folder) then add_alc_contribution_reports.sql/.bat (8 report rows,
  portal order). Stamp 20261215cont. Generator: scratchpad gen_cont.py (not kept) - the SQL file holds the full view text.

## State (15-Dec-2026)
- Done: views in Snowflake; folder + 8 report rows in the LOCAL database; all 8 checked on localhost:8882.
- Not done: share deploy (with DISPLAY MASTER / AUTO SALE LIVE / STORE MASTER): pulse_deploy.sh + update.bat, then the server
  .bat files: add_alc_disp_master, add_alc_auto_sale_live, add_alc_store_master, add_alc_contribution_folder, add_alc_contribution_reports.
