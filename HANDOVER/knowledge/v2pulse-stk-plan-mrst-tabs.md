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

## 22-Dec-2026: CURRENT MRST 1 .. 8 (copies with their own layout)
User (V65022 / Mohit Kumar): "8 copies of the same report for now, numbered - CURRENT MRST 1, 2 ...", "separate reports with own layout, keep all 5 tabs".
- Server: `mis_stk_plan_div.py` `COPIES` / `routers_copies` (included in mis.py next to router_fl). Per copy n: APIs `/api/v1/mis/stk-plan-div-c<n>` and `-c<n>-fl`, config `PULSE.STKPLN_DIV_C<n>_CONFIG` (made on the first admin save, shared by both APIs like the original), presets `..._CONFIG_VIEWS`.
- Same `_source` / `_cols` as the original, so any data or formula change in CURRENT MRST reaches all copies. Layout: `_StkPlanCopy.config` returns CURRENT MRST's config (`ENGINE.config`) until the copy has its own save; after that the copy is independent.
- Page: `stmj-explorer.js` `mrstPage(n)` (n=0 = the original, unchanged behaviour; state keys `stkplc<n>.state.<tab>`; `main: "stk-plan-explorer"` so the original's presets list too). Ids/paths `stk-plan-mrst-gap-c<n>`: chosen so the existing allow-lists (web.py frame prefix, overrides.js EMBEDDED, pulse-misxl.js) already cover them. core.js TABS / LINK_ONLY / MODULE entries added; PAGES_V `-mrstc1`.
- Library: `deploy/add_current_mrst_copies.sql` (seed.py DEPLOY_FOLDER_SQL), report codes `pln-current-mrst-copy-<n>`, cards at the original's sort_order + n in its folder (STK PLAN OTHER-LOC); first run moves later cards down 10. Cards are made only on the first run, so a deleted or moved card is not put back.
- Trap: a local server start runs the seed against the live Postgres, so starting a local server with this branch puts the 8 cards in the real library before production has the pages.
- To rename a copy: change the card/report name in the library and the `TITLE` in mrstPage (title shown on the page).

## 22-Dec-2026: STK PLAN OTHER-LOC cards moved into DISPLAY
User: "move all these reports into the DISPLAY folder just above STK PLAN" (chose all 15). All 16 cards of Planning > STK PLAN OTHER-LOC
(15 Detailed + ROLLING GAP · ONE LINER) were moved once, directly in Postgres (nav.item folder_id), into Planning > DISPLAY
(a4453a65-…), after its own 6 reports (sort 110..260, same order). STK PLAN OTHER-LOC (3976956b-…) is empty and was kept.
The startup scripts find these reports by the folder their cards are in (ROLLING GAP ST-MJ card, CURRENT MRST card), so they follow
the move: all 7 related deploy scripts were dry-run after the move and changed nothing.
- Same day, user: "no need to move ROLLING GAP report": ROLLING GAP · ONE LINER (80) and PLANNING ROLLING GAP ST-MJ (90) moved back to
  STK PLAN OTHER-LOC; the other 14 stay in DISPLAY. Because add_current_mrst_display_gap.sql filed CURRENT MRST in the ROLLING GAP
  card's folder (and deleted its card anywhere else), it was changed (v5) to keep the card in the folder it is already in; the
  ROLLING GAP folder is used only for the rename and when no card exists. Dry-run of all 7 scripts after that: no change.

## 23-Dec-2026: CONT% / CONTB% GAP per "FORMAT FOR GAP (1).xlsx" + formula on every heading
User: "the CONT% and CONT% GAP formulas are in this Excel, implement them in all reports; hover or click a column to see its formula".
Excel (sheets DIV, SUB_DIV): CONT% = row / SUMIFS(store) for BGT sale V, MTD sale V, BGT disp Q, 0001 stk Q, AUTO stk Q and LYSP SALE-Q
(new STK QTY column AW); CONTB% = CONT% sale / CONT% 0001 stk (=IFERROR(AY5/BB5,0)), GAP beyond +/-30%.
- mis_stk_plan_div.py `_cols`: new column SD_LYSP_SALE_Q (SUM S_LYSP_MONTH__SALE_Q, after 0017); SD_CT_LYSP_Q (same id, so saved
  layouts keep it) is now the LYSP SALE-Q share (store total SDH_ST_LYSP_SQ in `_source`; was LYSP MBQ); SD_CB_BGT / SD_CB_MTD =
  sale share / 0001 share - 1 (user chose ratio - 1, not the Excel's bare ratio, which flags almost every row); flags at +/-30 (`_flag(p, 30)`).
  Applies to CURRENT MRST, its 8 copies, MRST CONTB% GAP and anything else built on `div._cols`.
- Saved column sets from before 24-Dec get SD_LYSP_SALE_Q inserted after SD_STK_0017 at read time (`_StkPlanDiv.config`).
- Formulas: `_TIPS` / `tip_of` -> catalogue column "tip"; the engine's /meta now passes "tip" (mis_explorer_engine.py); the page shows it
  first in the heading's hover text and as an "fx" icon (click = box). Other reports without tips are unchanged.
- Data trap: CO / FA_CO divisions carry most of a store's 0001 stock Q but no BGT sale (HB09: 68%), so apparel divisions' CONTB% is large
- 23-Dec-2026 (user: "remove CO from all the reports"): division CO is left out of CURRENT MRST DISPLAY GAP (all tabs) and all 8 copies - `EXCL_DIV` / `_source_x` in mis_stk_plan_div.py, a WHERE on DIV inside `_source`, so CO is out of the rows AND the store totals (CONT% / CONTB% shares re-add to 100% without it). FA_CO stays. The MRST GAP hierarchy reports (mis_mrst_gap_hier.py) are not changed. HB09 MENS: CONT% 0001 6.96 -> 13.66, CONTB% +394% -> +152%.
  (+200..+400%) - the Excel's SUMIFS behaves the same.

## 23-Dec-2026: ST-FLR INST GND empty on the store tabs (ONE LINER, ST DIV, ST-SSN)
- Cause: it read STMJ_EXP.Z_NOW__FLR_INSTALLED_FIX, filled from DFS's floor day-trend view. DFS's 17-Dec rename of
  SILVER.VW_DT_ST_FLR_TR dropped FLR-INSTALLED_FIX altogether (only AVG_FIXTURE left), so the column is NULL on every row.
  The floor tabs were fine (SP Live V_PLN_LAYOUT INSTALLED_FIX per floor).
- Fix: the ST-MJ build (mis_stmj_explorer.py, D_ pivot over AKS_GOLD.VW_MIS_DISP_VS_SALE - the same pass, no extra scan) adds
  D__ST_INSTALLED_FIX = the store's ST_INSTALLED_FIX (MRST one-liner value, = the Excel's '00-ST-ONE-LINER'!D) on every row of
  the store. The catalogue ignores it (no yyyymm in the name). mis_stk_plan_div `_st_inst()` = COALESCE(Z_NOW__FLR_INSTALLED_FIX,
  D__ST_INSTALLED_FIX) once the built table has the column (checked via stmj._meta cat cols), so nothing breaks before a build.
- SP Live floor sum vs MRST store installed: same for 445 / 507 stores (HB09 921 vs 1130) - MRST is the Excel's source.
- ST FIX GAP (mis_pln_explorers `_stfix_build`) reads the same column from STMJ_EXP instead of V_PLN_ST_INST_FIX (2-4 min per
  query on X-Small); the view stays the fallback until a build has made the column.
- mis_stk_plan_div `_source(ready, keys)` (Nikhil, 22-Dec): the V_RPT_DISPLAY_GAP LYSP join runs only for shown LYSP columns;
  `_NO_DGAP` lists the LYSP columns that come from STMJ_EXP itself (LYSP SALE-Q, CONT% LYSP SALE-Q, LYSP SSN / MTH sale).

## Tab hierarchy + empty floors (23-Dec-2026)
- User: "each tab contains the previous tabs' hierarchy, never a later tab's". Levels: ONE LINER = ST; ST DIV = ST, DIV;
  ST FL DIV = ST, FL, DIV; ST FL SUBDIV = ST, FL, DIV, SUB DIV; ST-SSN = ST, FL, DIV, SUB DIV, SSN; ST_MAJCAT = all + MAJ CAT.
  A tab with FL uses the floor engine (`-fl` API). ST FL SUBDIV / ST-SSN saved state key bumped to `.x6`.
- Floor (STK_FLR) = SP Live (V_PLN_LAYOUT, report month) floor of the store x maj-cat; missing -> the floor the store's
  sub-division mostly sits on in SP Live, else its division's ("NA" not copied); else 'NOT IN SP' (divisions not in the
  space plan - FA, MKT_GIFT, FA_CO, SSNL - and stores with no SP Live). Dec-2026: 65% -> 91% of rows with a real floor.

## MRST - BGT VS AUTO / MODEL < 70% / > 130% reports (23-Dec-2026)
- User first asked for +/-30% gaps + new columns on MRST - BGT VS AUTO / MODEL, then: "undo, keep this report as it is - add
  2 new reports MRST BGT VS AUTO < 70% and > 130%, same for MODEL, with all the new changes"; rows picked by the QTY gap.
- Copies 11, 12, 21, 22 (9, 10, 13, 14 are Pinku's MRDC < 70% / > 130%, branch pinku/mrdc-gap-fill-rate; mis_stk_plan_div.py COPY_PICK / COPY_LIM / COPY_EXTRA; pages stk-plan-mrst-gap-c11, c12, c21, c22; cards
  deploy/add_mrst_gap_limit_reports.sql, filed after the AUTO / MODEL cards in Planning > DISPLAY):
  c21 AUTO < 70% = SD_QG_AUTO < -30, c22 AUTO > 130% = > +30, c11 MODEL < 70% = SD_QG_MDL < -30, c12 MODEL > 130% = > +30.
  The filter is the engine hook `Explorer.force_cf` (a column filter on every rows / totals / col-values / export / tree / rollup
  request); `_StkPlanCopy._measure_sql` always computes the pick's column. TOTAL = all rows, SUB TOTAL = the picked rows.
- Their GAP flags are +/-30% (`_cols(..., lim)` / `_meta_fn(floor, lim)`, catalogue cached per (floor, lim)); every other
  MRST report keeps +/-20% (QTY) and 30% (CONTB%).
- Their extra columns (in every report's Columns picker, never in a default set - `_EXTRA_IDS`): SD_FILL_RATE (STK QTY,
  after TTL STK) = 100 * (0001 + SIT "V_PV__STORE-HUB-SIT-QTY") / BGT MBQ, the same as the preset library's MRST DIV SALE &
  STOCK GAP (Sales Gap, mis_mrst_gap.py G__FILL; equal on HB09 22-Dec); SD_GAP_L7D_F / SD_GAP_MDL_F (fixture G/D% flag);
  SD_QD_AUTO / SD_QD_MDL (BGT MBQ - AUTO L(7D) / MODEL MBQ, before the QTY GAP %). Until a MIS admin saves the report's own
  layout it opens with MRST - BGT VS AUTO's / MODEL's + these columns.
