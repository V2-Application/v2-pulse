---
name: v2pulse-stmj-vertical-silver-switch
description: "29-Oct-2026 V2Pulse \"ST-MJ vertical inventory\" + \"ALL-GRID\" reports switched to DFS SILVER.VW_INV_MR_ST_MJ_VERTICAL(_ALL_GRID) via daily PULSE copies"
metadata:
  type: project
  modified: 2026-10-29T09:31:46.687Z
---

29-Oct-2026 (user asked): Reports > Central > Inventory, both reports now read the DFS auto-published views instead of GOLD.INV_VERT_*.
- Report 1 = BI report 5a01a40a-33f8-4239-8943-52cc8d0876fa on dataset inv_vertical -> source V2RETAIL.PULSE.INV_MRST_VERT_DAY (history from 28-Oct; old source PULSE.V_BI_INV_VERTICAL). Same column names as before; SAP_/WM_/HUB_/BCG_/PTL_ split from SRC; 9 grid dims + sap_lines measure removed; new PL_* plan measures + page "Sale plan (month)" (fill rate = PL_CL_Q / PL_DISP_Q).
- Report 2 = master inv-vertical-excel-file -> PULSE.INV_MRST_VERT_ALL_GRID (latest day, view columns as-is, scope ST_CD).
- Load: PULSE.SP_REFRESH_INV_MRST_VERT(force) (owner DPA, execute as owner) via task PULSE.TASK_REFRESH_INV_MRST_VERT (07:30/08:30/09:30/11:30/13:30 IST, AKS_WH_L, ~3 min); skips unless MIS_VERT_INV_ART_LOG BUILT_AT or view LAST_ALTERED changed; 50%-row guard; log PULSE.INV_MRST_VERT_META (RUN_IDs not monotonic - order by STARTED_AT).
- Why copies: the SILVER views are rebuilt on every DFS save (grants lost) and ALL_GRID is too slow live. DPA needed SELECT on AKS_GOLD.VW_MTF_SALE_DISP_MAJ_CAT / _MVGR (granted 29-Oct by MCP ACCOUNTADMIN).
- The view's CL_Q sums ALL sources: SAP 10.24 Cr + LQUA WM bins (double count of DC SAP) + hub/BCG/PTL = 13.11 Cr on 28-Oct; never total across SRC.
- Zone null for DC/HUB + unmapped stores -> 'DC/HUB' / '(not mapped)' (old view's labels).
- Restore notes: session scratchpad mrst_vert/BACKUP_before_switch.md (may be gone). Old views/datasets inv_vertical_grid, inv_vertical_excel untouched.
Related: [[v2pulse-mis-handover]], [[v2pulse-stmj-explorer]]
- 29-Oct later (user: "view has columns, report shows limited"): dataset got dim src + all-source measures op_q..neg_v (cols OP_Q..NEG_V); report got page p_all "All columns (as view)" (2nd tab) = table with every view column in view order (BI tables cap 5,000 rows, max 25 dims); Overview "By store" got sap_op_v/in/out/neg_v, wm_cl_q, pl_sale_q, pl_disp_q, pl_fr_pct; SRC slicer on every page.
- Data visibility = user's org scope (STORE_CODE RLS): RTNR63 and V00743 (Yogesh Kumar, MIS) are Site HO-NEW (RH01) -> empty; V23375 has Company scope. Granting company scope via API was blocked for Claude (permission-grant) - user must do it in Admin > Users.
- 29-Oct: DFS vertical view's PL_CM__SHORT_Q = disp - CL and EXCESS = CL - disp with NO 0 floor (ALL_GRID view has GREATEST(...,0)); user wants min 0 -> proc floors PL_SHORT_Q / PL_EXCESS_Q at 0 (deliberate deviation from the view). 28-Oct: short 58.5 L, excess 1.07 Cr (ALL_GRID at fabric-MVGR grain: 92.0 L / 1.23 Cr - finer grain, so larger).
- V2Pulse BI query limit: max 20 measures per visual (error 'measures: List should have at most 20 items') - validate_definition does NOT check it, so saving succeeds and the visual breaks. Overview ovst trimmed (pl_sale_v dropped).
- 29-Oct: user wanted report-1 style filter bar on ALL-GRID; master UI (React, no source) can't get it -> NEW BI dashboard 'ST-MJ vertical ALL-GRID' (report 57d42f6e-03d4-4395-90ad-412155e0c347, dataset inv_vertical_allgrid on view PULSE.V_BI_INV_MRST_VERT_ALL_GRID = ALL_GRID table + zone/region/cluster + T_SAP_* counted-once cols; % cols agg max) linked in Central > Inventory; master kept for full CSV. Hierarchy filter bar comes from dim groups Time/Store/Merchandise. First open ~15 s (two 5,000-row tables).
- 29-Oct (user): folder link 'ST-MJ vertical ALL-GRID - Excel file (download)' (nav item d7410cb9-448d-4aa5-b614-5fe1cd8b2591, kind master) REMOVED from Central > Inventory; master inv-vertical-excel-file itself kept (Masters library, still refreshed). Folder now = ST-MJ vertical inventory + ST-MJ vertical ALL-GRID (dashboard).
- 29-Oct (user asked 'same rights as V23375'): RTNR63 got manual scope grant company:V2 -> 'Company · 494 stores'. Roles/permissions were already identical (HO_STAFF rule + PORTAL_ADMIN manual, 46 perms). V00743 Yogesh Kumar still Site HO-NEW.
- 29-Oct (user): V00743 Yogesh Kumar also got scope grant company:V2 -> Company · 494 stores (roles unchanged: HO_STAFF, PORTAL_ADMIN, REPORT_BUILDER; 46 perms).
16-Nov: TASK_REFRESH_INV_MRST_VERT -> CRON 30 7,9 (DFS vertical source built ~06:31 and ~08:00, once 09:22); TASK_REFRESH_ST_ART_X -> CRON 45 7,9 (after vertical). Morning-only schedule agreed with user.
16-Nov USER RULE: all V2Pulse reports rebuilt BEFORE 07:30 IST (DFS done by 05:00). Final schedule: worker explorers (ST-MJ/ST-ART/Day Trend) ~05:30 after MIS_LOAD_RUN; TASK_REFRESH_PO_VAR_EXP 0 5,7; TASK_REFRESH_INV_MRST_VERT 45 6 (DFS MIS_VERT_INV_ART_LOG built 06:31 'system', 08:00-09:22 'scheduler'); TASK_REFRESH_ST_ART_X 0 7. No midday catch-ups (user wants morning only).
16-Nov: added TASK_REFRESH_INV_MRST_VERT_RETRY (CRON 15 7, AKS_WH_L, DPA) and TASK_REFRESH_ST_ART_X -> CRON 0,20 7 (user asked for a 07:15 second try).
