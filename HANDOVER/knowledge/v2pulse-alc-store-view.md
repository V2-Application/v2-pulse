---
name: v2pulse-alc-store-view
description: Reports > Allocation > MSA VS ALLOC REVIEW (30-Nov-2026) - the ARS MSA vs Alloc Review store page as allocation explorers, one per grid tab; data flow, objects, traps
metadata:
  type: reference
  modified: 2026-11-30
---

What: the ARS page "MSA vs Alloc Review" at store level (ARS /reports/msa-alloc?level=store&werks=<store>) in V2Pulse.
Per ARS run (approved), per store: every MAJ_CAT (tab MJ) and the same rows per grid value (tabs MERGE_RNG_SEG, RNG_SEG,
FIT, M_YARN_02, WEAVE_2, FAB, CLR, M_VND_CD) - plan (DISP_Q, MBQ@100%, MBQ@growth), OP_STK, REQ@100%, REQ_OP, SHIP RL /
TBC / TBL, SHIP, HOLD, CL_STK, FILL %, FILL <80%, EXCESS >100%, EXCESS >DISP+45D, GRT QTY, MJ_REQ_REM, MSA LEFT,
MSA REM OPTS, OPTS LISTED / SHIPPED, STATUS (NO NEED / MET / SHORT / NOTHING SHIPPED / OVER PLAN).

## Data flow
1. ARS (SQL Server HOPC866, Rep_Data): proc `dbo.usp_ars_alloc_review_store_view` (source kept in ARS project
   `exports\alloc_review_snapshot_sql\05_usp_ars_alloc_review_store_view.sql`). Checked row for row against the ARS page.
2. ARS report 90 "DAILY REPORT AFTER ALLOC/LISTING (Snowflake)" (event `listing.approved`) runs it with
   `@APPROVED_ONLY = 1` (= the run approved last) as step label `ALC_REVIEW_STORE_VIEW` and appends
   `V2RETAIL.BRONZE.ARS_ALC_REVIEW_STORE_VIEW` (all VARCHAR, `_SESSION_CODE` = ARS run id). ~1.5-1.7 M rows a run,
   ~2.5 min in the proc + ~1.5 min upload. First load done by hand 30-Nov for run 20261128_091021_954 (1,547,387 rows).
3. Snowflake views (deploy\32_alc_store_view_views.sql, owner DATA_PLATFORM_ADMIN, SELECT to PULSE_SVC_ROLE):
   `PULSE.V_RPT_ALC_STORE_VIEW` (typed; ARS_SESSION, RUN_DATE from the run id) and one per grid
   `PULSE.V_RPT_ALC_SV_<GRID>` (WHERE GRID = ...).
4. V2Pulse: explorers `alc-sv-<grid>` in `pulse/modules/mis_alc_explorers.json` + the RPT map in
   `pulse/mis_ui/pages/stmj-explorer.js` (allocation block); page `/mis/alc-explorer?rpt=alc-sv-<grid>`.
   Library: folder MSA VS ALLOC REVIEW (tree custom:allocation, top level) with 9 Detailed reports, made by
   `deploy\add_alc_store_view_folder.bat` (.sql). Generator for the JSON + RPT entries: ARS project
   `exports\v2pulse_store_view\build_store_view.py`.

## Decisions and traps
- One explorer per grid, not one with a GRID filter: the engine has one pick (the ARS session), and every grid's rows
  add up to the same shipment (all 9 views: SHIP 4,24,899 on 28-Nov), so a mixed view would total it 9 times.
- MSA LEFT and MSA REM OPTS are MAJ_CAT figures repeated on each store row: their sum is right within one store, not
  across stores. Labelled "MSA LEFT (MAJ_CAT)". FILL % is a weighted ratio (SUM FILL_QTY / SUM MBQ), right in any subtotal.
- A new Grid Builder grid gets rows in the BRONZE table automatically but no explorer: add a view, a spec entry
  (build_store_view.py GRIDS) and a report row.
- The BRONZE table grows by one run per approve (append). Nothing trims it yet.
- ARS page quirk: its store page shows MSA LEFT 0 for MAJ_CATs missing from its national list; these views carry
  the real MSA left.

## Phase 1 (30-Nov-2026): the ARS page's analysis as explorers
Folder MSA VS ALLOC REVIEW now has 3 sub-folders (deploy\add_alc_review_phase1_folders.bat, idempotent):
- 01 MAJ_CAT VIEW `alc-mv-<grid>` over `PULSE.V_RPT_ALC_MV_<GRID>` (base `V_RPT_ALC_MAJCAT_VIEW`) - the ARS national
  table: STORES / PLAN STORES / STORES SHORT, plan, stock, need, ship RL/TBC/TBL, OVER 100% (MJ, bottom-up on sizes),
  MSA, MSA LEFT, SHIP %, MJ_REQ_REM (MJ split), PARAMETER (a drill level), FILL % (weighted) + stores below 80 %,
  excess / GRT and their stores (MJ), MSA REM OPTS (MJ). ARS proc `usp_ars_alloc_review_majcat_view` -
  checked = ARS_RPT_MSA_ALLOC_NAT on all 40,791 rows of run 20261128_091021_954 (every column, PARAMETER too).
- 02 STORE VIEW `alc-sv-<grid>` (phase 0, moved here).
- 03 `alc-store-options` (V_RPT_ALC_STORE_OPTIONS: store x option, status, RULE in plain words; drill by RULE = why MSA
  was left), `alc-msa-rdc` (V_RPT_ALC_MSA_RDC: MAJ_CAT x RDC MSA / used / left / ship + live GRT stock / pending),
  `alc-sv-grt` (V_RPT_ALC_SV_GRT: MJ store rows with GRT_QTY > 0, RDC > store > MAJ_CAT).
Data: ARS report 90 steps ALC_REVIEW_MAJCAT_VIEW / ALC_REVIEW_MSA_RDC / ALC_REVIEW_STORE_OPTIONS (@APPROVED_ONLY = 1)
append BRONZE.ARS_ALC_REVIEW_MAJCAT_VIEW / _MSA_RDC / _STORE_OPTIONS. Views: deploy\33_alc_review_phase1_views.sql.
Generator: ARS project exports\v2pulse_phase1\build_phase1.py.
- Option-level figures in STORE OPTIONS (MSA / USED / MSA LEFT of the option) repeat on every store row: averaged in
  subtotals (right per option, not a total across options).
- Not linked as "linked columns": the engine's links are opt-in with their own build tables; the explorers share
  store / MAJ_CAT / RDC keys, so Jump to + filters line up.
- Local review: a read-only copy of the MIS page + these explorers can run on a PC (ARS project scratch
  review_app.py pattern: stub /api/v1/mis/me, Snowflake SELECT-only, writes refused).
