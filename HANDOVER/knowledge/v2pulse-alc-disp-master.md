---
name: v2pulse-alc-disp-master
description: Reports > Allocation > ALLOCATION > MASTER > DISPLAY MASTER (15-Dec-2026) - AKS_GOLD.VW_ALLOC_DESP as an allocation explorer; objects, decisions, deploy state
metadata:
  type: reference
  modified: 2026-12-15
---

What: user asked "use v2retail.aks_gold.vw_alloc_desp as DISPLAY MASTER" for the (empty) folder Allocation > ALLOCATION > MASTER
(tree custom:allocation, folder id bcefd9e8-15a8-46e5-9849-c994a00d300d).

## Source
`V2RETAIL.AKS_GOLD.VW_ALLOC_DESP` = Planning > Open Stock > Alloc Disp, live over `AKS_OPS.ALLOC_DESP` (follows every upload).
One row per ST_CD x MAJ_CAT x MONTH_YEAR (text, e.g. `DEC-2026`); measures DISP_Q, DISP_V, DISP_CONSIDERATION (70-100, a %),
FIXTURE (fractions like 0.25), ACC_DENSITY; UPDATED_AT / UPDATED_BY. 15-Dec: 233,382 rows, only DEC-2026, 516 stores, 453 MAJ_CATs,
DISP_Q 31,229,496, DISP_V 7,256,628,380. PULSE_SVC_ROLE has no SELECT on it (owner ACCOUNTADMIN; DPA has SELECT).

## Objects
- Snowflake view `V2RETAIL.PULSE.V_RPT_ALC_DISP_MASTER` (deploy\34_alc_disp_master_view.sql, owner DPA, SELECT to PULSE_SVC_ROLE):
  the source + ST_NM / ZONE / REG / RDC_CD / ST_STAT from SLV_MIS_STORE_MASTER (all 516 match) + SEG / DIV / SUB_DIV from
  DIM_PRODUCT_V2 (most common row per MAJ_CAT; 1 MAJ_CAT has none -> 'NA'). `ARS_SESSION` = MONTH_YEAR and `MONTH_DT`
  = first of the month, because the allocation explorer's PICK is fixed to ARS_SESSION. Totals checked equal to the source.
- Explorer `alc-disp-master` in `pulse/modules/mis_alc_explorers.json` + RPT entry in `pulse/mis_ui/pages/stmj-explorer.js`;
  page `/mis/alc-explorer?rpt=alc-disp-master`, API `/api/v1/mis/alc-x/alc-disp-master`. New spec key `pick_show: "session"`
  (mis_alc_explorers.py) shows the dropdown as "DEC-2026" instead of the date. Subtotals: DISP Q / DISP V / FIXTURE summed,
  DISP CONSIDERATION / ACC DENSITY averaged. Drill: ZONE > REGION > ST_CD and SEG > DIV > SUB_DIV > MAJ_CAT.
- Library row: rpt.report `alc-disp-master` (link, matrix report_detail) in the MASTER folder: deploy\add_alc_disp_master.sql/.bat
  (idempotent; finds the folder by id, else by name ALLOCATION > MASTER).
- Version stamp: core.js PAGES_V and index.html core.js?v= -> 20261215disp.

## State (15-Dec-2026)
- Done: Snowflake view created (it is shared, so prod has it). Library row filed in the LOCAL app database (localhost:8882).
- Not done: the code is only in D:\v2-pulse\v2-pulse, not on the share; the live server needs pulse_deploy.sh + update.bat
  (.py/.json changed) + add_alc_disp_master.bat run on the server. The local 8882 server needs a restart to load the explorer.
