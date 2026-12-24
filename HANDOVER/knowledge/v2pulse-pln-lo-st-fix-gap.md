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
**Sister report pln-lo-stflfixgap (ST FL FIX GAP, per store x floor), switched 24-Dec-2026** (user: "same do this report, get
data from MRST"): `build` hook _stflfix_build, live from STMJ_EXP of the ST-MJ month + DFS SP Live PULSE.V_PLN_LAYOUT (same month):
- FL / ST FL FIX = the store's SP Live floors and MAX(INSTALLED_FIX) per floor ('NA' floors dropped). Matches the Excel exactly
  (HD22 548 / 570, HH18 731, HK04 455 / 626); total 2,56,726.
- PURCHASE / ALLOCATION = SUM(D_<m>__CURR_FIX) / SUM(L_<m>__GANDOLA) of the maj-cats on that floor; a maj-cat's floor = its SP
  Live floor, else MODE floor of its store's sub-division, then division (same rule as the CURRENT MRST floor tabs), else
  'NOT IN SP' (24-Dec: 157 rows, 5,393 BGT fix; no gap on those rows).
- The per-floor budget does NOT match the 25-Nov Excel (e.g. HD22 Excel 548 / 545, live 464 / 654): the Excel split came from an
  older plan. Totals: 1,380 store-floor rows, 522 stores, PURCHASE = ALLOCATION = 2,30,440, gap +4,940, 853 GAP rows.
- Gap blank for a store with no ST-MJ budget at all (HH18, HC05 = upcoming).
- TRAP: STMJ_EXP.Z__FLR is the store's floor LIST ("0,1,2"), not a per-row floor; Z_NOW__FLR_INSTALLED_FIX is empty.
