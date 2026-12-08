---
name: v2pulse-inv-vert-grid-explorers
description: 29-Oct-2026 ST-MJ Vertical + ALL-GRID Explorers (drill trees) on a shared explorer engine; design rules and deploy state
metadata:
  type: project
  modified: 2026-10-29T10:12:55.475Z
---

29-Oct-2026 (user asked for ST-MJ-Explorer-style reports on SILVER.VW_INV_MR_ST_MJ_VERTICAL and ..._ALL_GRID; user chose all 4 options below).
- Code (C:\Users\NIKHIL VIG\v2pulse-git, uncommitted): pulse/modules/mis_explorer_engine.py = shared Explorer class (all routes); mis_stmj_explorer.py now = ST-MJ spec + build/tick on it (verified identical SQL vs old module, except search adds brackets); mis_inv_vert_explorer.py = VERT + GRID specs; page stmj-explorer.js registers 3 pages via register(id, P) (PAGES block at bottom); core.js tabs inv-vert-explorer / inv-grid-explorer mapped to that file.
- No build of their own: read PULSE.INV_MRST_VERT_DAY (SNAP_DATE = META as-of) / INV_MRST_VERT_ALL_GRID; Rebuild = CALL PULSE.SP_REFRESH_INV_MRST_VERT(TRUE) in a thread. Config tables PULSE.INV_VERT_EXP_CONFIG / INV_GRID_EXP_CONFIG created on first admin save.
- Decisions: (1) stock per source only (SAP_/WM_/HUB_/BCG_/PTL_; GRID computes them as SUM(IFF(SRC=...))) - never all-source CL_Q; (2) ALL-GRID = one grid attribute at a time ("pick", filters.GRID, default vendor), GRID_VAL is level GV; (3) shared engine, not clones; (4) NO store-scope RLS (all stores, like ST-MJ).
- Facts: ALL-GRID plan cols filled only under M_FAB_MAIN_MVGR_1; GRID FR% = (disp-short+excess)/disp (view's rule); ZONE for GRID joined from DAY copy. 102 store x MJ x SRC x SLOC combos split over 2 rows (diff SEG/DIV) - Detail merges them. Queries <1 s on AKS_WH_L.
- Deploy: copied to share 29-Oct 15:44 (backup _pulsebak\20261029-154449-inv-explorers); update.bat run same day; verified in Chrome (ST-MJ unchanged, both new pages correct, no console errors).
Related: [[v2pulse-stmj-explorer]], [[v2pulse-stmj-vertical-silver-switch]], [[v2pulse-mis-handover]]
- 30-Oct-2026 (user: "in MIS workspace remove everything, keep these three"): core.js MIS.VISIBLE = [stmj-explorer, inv-vert-explorer, inv-grid-explorer]; all other tabs/sub-pages hidden from sidebar and their URLs (incl. /mis) replaceState to MIS.HOME=/mis/stmj-explorer. Nothing deleted (pages, APIs, saved reports, dump schedules untouched). index.html core.js?v=20261030. Deployed 30-Oct 09:34 (backup _pulsebak\20261030-093452-mis-three-tabs), static only - no restart; verified in Chrome.
