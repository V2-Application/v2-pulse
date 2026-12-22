---
name: v2pulse-pln-lo-st-fix-gap
description: "Planning > LAYOUT > ST FIX GAP-INST VS BGT VS ALLOC (pln-lo-stfixgap): switched 22-Dec-2026 from the 25-Nov Excel load to ST-MJ (PULSE.STMJ_EXP) + PULSE.V_PLN_ST_INST_FIX"
metadata:
  type: project
  modified: 2026-12-22
---

Report `pln-lo-stfixgap` (library card in Planning > LAYOUT, url /mis/pln-explorer?rpt=pln-lo-stfixgap), code block
`lo:lo-stfixgap` in pulse/modules/mis_pln_explorers.py.

**Until 22-Dec-2026:** rows = Excel `...\03-KIDS\...\AUTOMATION\LAYOUT\ST FIX GAP-INST VS BGT VS ALLOC.xlsx` (sheet 00- ST_ONELINER),
loaded ONCE on 25-Nov-2026 into BRONZE.PLNG_LAYOUT_ST_FIX_GAP (no task, loader script not in the repo) -> PULSE.V_PLN_LO_ST_FIX_GAP.

**From 22-Dec-2026 (V65022, user: "fetch the data from ST-MJ MRST", "use ST-MJ gandola as allocation for now"):** a `build`
hook (_stfix_build) makes the query for the ST-MJ month (STMJ_EXP_META latest OK AS_OF; D_/L_ columns are named by month):
- ST FIX = PULSE.V_PLN_ST_INST_FIX (DFS MRST AKS_GOLD.VW_MIS_DISP_VS_SALE.ST_INSTALLED_FIX, one value per store, same in every
  month; matched the Excel for 488/517 stores). Script snowflake/layout-st-fix-gap/v_pln_st_inst_fix.sql (needs to exist in
  Snowflake, owner DATA_PLATFORM_ADMIN + SELECT to PULSE_SVC_ROLE - PULSE_SVC_ROLE has no grant on AKS_GOLD).
- PURCHASE = SUM(D_<m>__CURR_FIX), ALLOCATION = SUM(L_<m>__GANDOLA) per store. TRAP: in STMJ_EXP these two are equal on every
  row (22-Dec), so INST VS ALC GAP = INST VS BGT GAP until the business names a real allocation-gondola source
  (PULSE.ALC_ST_MJ_LATEST.ALC_GND is empty; BRONZE.ALC_GAP_MST_ST_FIXTURE last loaded 16-Oct).
- GAP = ST FIX - budget, flag 'GAP' at |gap| >= 10 (Excel rule). Blank for stores with no ST-MJ rows (upcoming stores: ST-MJ
  only holds stores with sale or stock), not a false gap of the whole ST FIX.
- Column names kept = old view, so the admin layout PLN_X_CFG_PLN_LO_STFIXGAP (heading "DEC BGT") still applies; the heading
  text is fixed and will be wrong after December unless an admin renames it.
22-Dec check: 515 stores, PURCHASE = ALLOCATION = 230,440 (= ST-MJ Dec total), ST FIX 257,613, 83 GAP stores.

TRAP: ST-MJ's own Z_NOW__FLR_INSTALLED_FIX (from BRONZE.MIS_DT_ST_FLR_TR_WIN.NOW__FLR_INSTALLED_FIX) is EMPTY (22-Dec), so
reports reading it (GND GAP REPORT ST-INST GND, ST DIV tab ST-FLR INST GND) show no installed fixtures.
The sister report pln-lo-stflfixgap (ST FL FIX GAP, per floor) is still the 25-Nov Excel load.
