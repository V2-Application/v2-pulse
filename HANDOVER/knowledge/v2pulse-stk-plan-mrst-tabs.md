---
name: v2pulse-stk-plan-mrst-tabs
description: "Current MRST Display Gap (STK PLAN explorer, renamed 08-Dec-2026) (08-Dec-2026): the ST-MJ (MRST) report with tabs ST DIV / ST FL DIV / ST FL SUBDIV / ST-SSN / ST_MAJCAT, /mis/stk-plan-explorer?tab="
metadata:
  type: project
  modified: 2026-12-08
---

08-Dec-2026 (V65022 with Claude Code). User: "this is the MRST report - make a new report on Pulse under Planning > STK PLAN,
same format, tabs at the top ST DIV, ST FL DIV, ST FL SUBDIV, ST-SSN, ST_MAJCAT, data according to the selected tab".

**What:** MIS page `/mis/stk-plan-explorer?tab=st-div|st-fl-div|st-fl-subdiv|st-ssn|st-majcat` (link-only, group Planning).
Each tab = the Detail view grouped by ST+DIV / ST+FL+DIV / ST+FL+SUB_DIV / ST+SSN / ST+MAJ_CAT (P.init + groupDefault);
each tab keeps its own saved state (localStorage `stkpl.state.<tab>`). Tab bar = new generic opt-in `P.tabs` / `P.tabKey`
in pages/stmj-explorer.js (drawn above the toolbar, `M.go(?tab=...)`, keeps `embed=1`).

**Server:** `pulse/modules/mis_stk_plan_explorer.py` (key `stkpl`, `/api/v1/mis/stk-plan-explorer`), included in mis.py
(guarded try/except). Source = `PULSE.STMJ_EXP` (the ST-MJ Explorer's table - nothing new built or scheduled) + at query time
`STK_FLR` = `Z__FLR` (AKS_SILVER.SLV_SP_FLOOR_DIV via the ST-MJ build; "FF,GF" when a division sits on two floors; blank
when the space plan has no floor) and `STK_SSN` = AKS_SILVER.SLV_DIM_PRODUCT.SSN (latest UPDATED_AT per maj-cat).
Catalogue, meta, tiles = mis_stmj_explorer's. Config: own table `PULSE.STKPLN_EXP_CONFIG` (made by the engine on the first
admin save); until then `config()` returns the ST-MJ Explorer's admin config, so the page shows the MRST columns / headings.
No link_keys (no XLINK families), link_source False, no Rebuild button.

**Also changed:** web.py frame allow-list + `/mis/stk-plan-explorer`; pulse-misxl.js embeds `/mis/stk-plan-explorer?...`
library links like pln-explorer (static index.html `?v=20261208stk1`); core.js page entry, LINK_ONLY, script map, PAGES_V
`20261208stkpl1`. Deploy backup `_pulsebak\20261208-090609-stk-plan-mrst-tabs`. Git branch `feat/stk-plan-mrst-tabs`.

**Not verified at write time:** Snowflake could not be queried from the laptop (MFA on the password connection), so the
SSN fill rate of SLV_DIM_PRODUCT and the Z__FLR coverage were not measured. Needs update.bat (new .py) before the API exists.
Library link in Reports > Planning > STK PLAN to be added after the restart.

**Renamed 08-Dec-2026 (user):** title "Current MRST Display Gap" (page title, server name, Excel stem CURRENT_MRST_DISPLAY_GAP_<TAB>); URL / API / config table unchanged. Backup _pulsebak\20261208-090955-mrst-display-gap-rename.

**Library (08-Dec-2026):** `deploy/add_current_mrst_display_gap.sql`, run at every start-up by seed.py DEPLOY_FOLDER_SQL (idempotent): report `pln-current-mrst-display-gap` (link, matrix/folder copied from the ROLLING GAP · ST-MJ report, url /mis/stk-plan-explorer?tab=st-div) filed in STK PLAN; renames ROLLING GAP · ST-MJ to "Planning Rolling GAP ST-MJ" only while it has the old name. Failure is logged in api.log ("deploy folder script"), never blocks start-up.

**ST DIV tab in the user's Excel format (09-Dec-2026, V65022 with Claude Code; FORMAT FOR GAP.xlsx, sheet DIV):** own engine
`pulse/modules/mis_stk_plan_div.py` (key `stkdv`, `/api/v1/mis/stk-plan-div`, config table `PULSE.STKPLN_DIV_CONFIG` made on the
first admin save; until then `config()` returns the Excel's 71 columns + heading blocks as layout groups). The page switches
`P.api` to it only for `?tab=st-div` (stateKey `stkpl.state.st-div.x4`); the other four tabs are unchanged. Same rows as the
STK PLAN explorer (STMJ_EXP + floor/season) plus at query time: LYSP fix / MBQ of the report month from `PULSE.V_RPT_DISPLAY_GAP`
(split over the 81 store x maj-cat keys that have 2 rows), MODEL MBQ = model fix x BGT density, and store totals (window) for
CONT%, ST-FLR INST GND, INST VS BGT FIX, ST-GP-PSF. Column map and the Excel's broken formulas (QTY GAP E/D-1, CONTB% BA/AY-1,
TD STR -> EH/EI/CQ/DR) are in the module docstring. GAP flags are text columns (fmt "t": 'GAP' beyond +/-20%).
**Blank until a source is named (user: "we will update it later"):** BGT GND FRESH / C_ART / BS_FIX split, ACT GND (4 columns),
LYSP-GND AUTO, SSN TILL-LM, BGT-GP AVG-PSF. AUTO-GND TD = L_<cm>__AUTO_FIX_MTD (equals L-7D in the current data).
Checked 09-Dec on HA10: INST 715 - store BGT fix 713.94 = 1.06 (= V_RPT_DISPLAY_GAP FIX_BGT); 18 divisions in ~5 s.

**DISPLAY folder (15-Dec-2026, user: "a separate gap report for each gap, under a new folder DISPLAY"):** Planning > STK PLAN >
DISPLAY > FIXTURE (GONDOLA) GAP (BGT VS MODEL-FIX, BGT VS MODEL-G/D%, BGT VS AUTO(L7D)-FIX, BGT VS AUTO(L7D)-G/D%, INST GONDOLA
VS BGT FIX) and DISPLAY > STK QTY GAP (BGT VS MODEL / AUTO / LYSP QTY GAP). One gap column (+ GAP flag for qty) and the two
numbers it compares per report, same tree / rows / formulas as MRST FIXTURE GAP / MRST QTY GAP. Server: DISPLAY_GAPS in
`pulse/modules/mis_mrst_gap_hier.py` (pages /mis/stk-plan-mrst-gap-d<key>, APIs /api/v1/mis/mrst-gap-d<key>, admin sets
PULSE.MRST_GAP_D<KEY>_CFG); two columns only in these reports' catalogue: SD_FLR_BGT_FIX (store x floor BGT fix) and
SD_LYSP_MBQ. Library: `deploy/add_stk_plan_display_folder.sql` (seed.py DEPLOY_FOLDER_SQL), report codes pln-disp-*.
core.js / index.html version 20261215dispgap1.
Same day: DISPLAY is a top-level Planning folder (after RXL- PLAN/TARGET), not inside STK PLAN (user). Fix: the gap reports
(14-Dec MRST/MRDC GAP and the DISPLAY ones) jumped from the report page to the MIS workspace - `pulse/theme/overrides.js`
EMBEDDED (own-link auto-open) lacked `stk-plan-(mrst|mrdc)-gap-*`, which pulse-misxl.js frames; both lists must name the same pages.
Same day (user: "group / ungroup columns - keep as is what we have already developed"): the DISPLAY reports (`_DisplayGap`)
open with CURRENT MRST DISPLAY GAP's SAVED layout (div.ENGINE config: heading blocks, column outline = the 1 2 / − group bar,
names, widths) cut to the report's columns, until an admin saves the report's own layout. The two DISPLAY-only columns take
the block / outline of their neighbour (SD_FLR_BGT_FIX ~ SD_FLR_INST, SD_LYSP_MBQ ~ SD_BGT_MBQ).
