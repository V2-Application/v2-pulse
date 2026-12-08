---
name: v2pulse-pln-display-gap
description: "Planning Explorer DISPLAY GAP reports (pln-dgap-*, 23-Nov-2026): BRD Display GAP Report (Excel MR-ST-TTL-SCM 06-ST-MJ) on the dev team's GOLD.ST_MJ_GAP via PULSE.V_PLN_DISPLAY_GAP"
metadata:
  type: project
  modified: 2026-11-23
---

23-Nov-2026 (V65022 / Mohit Kumar with Claude Code; BRD "Display GAP Report" from Nishant Singh, Nov-26 cycle).

**What:** 6 Planning Explorer reports in `pulse/modules/mis_pln_explorers.py` - VIEWS key `dgap` + REPORTS
`pln-dgap-1l` (one liner Zone > Region > Store), `pln-dgap-fix` (fixture gap, all comparisons), `pln-dgap-fix-prv`,
`pln-dgap-fix-lysp`, `pln-dgap-fix-auto`, `pln-dgap-qty` (quantity / MBQ gap). One report per BRD view (mode x comparison).
The page list in `pulse/mis_ui/pages/stmj-explorer.js` (PLN block, `var RPT = {...}`, = `page_spec()` output) got the same 6 entries;
PAGES_V / index.html core.js stamp `20261123dgap`. Backup `_pulsebak\20261123-083333-display-gap`.
Linked in V2Pulse Reports > Planning (dept:MERCH) > MRST as kind:'link' items to `/mis/pln-explorer?rpt=<code>` (opens embedded via pulse-misxl.js).

**Data:** `V2RETAIL.PULSE.V_PLN_DISPLAY_GAP` (owner DPA, SELECT to PULSE_SVC_ROLE) = `PULSE.V_DGAP_BASE` + store hierarchy from
`PULSE.V_PLN_STORE`. `V_DGAP_BASE` is the dev team's `GOLD.ST_MJ_GAP` formula copied verbatim over `GOLD.ST_MJ_PLAN` (loaded daily
~06:00 IST) + `GOLD.ST_MJ_GAP_CONFIG` (threshold), checked equal to `GOLD.ST_MJ_GAP` row by row on 23-Nov. Why a copy: DPA (the
PULSE view owner) has no SELECT on `GOLD.ST_MJ_GAP` (owner PROGRAMMER_DEV_ROLE), so PULSE_SVC got "does not exist or not
authorized"; DPA and PULSE_SVC_ROLE do read ST_MJ_PLAN / CONFIG. TRAP: a login with secondary role PROGRAMMER_DEV_ROLE passes such
tests - always test PULSE views with `USE SECONDARY ROLES NONE`. If the dev team changes ST_MJ_GAP's formula, re-copy it.
Standard (no-restart) reports on the same base: `PULSE.V_RPT_DISPLAY_GAP` + BRD views `V_RPT_DGAP_FIX_ALL/_FIX_PRV/_FIX_LYSP/_FIX_AUTO/_QTY`
(Masters dgap-*, dataset display_gap, report "DISPLAY GAP - SUMMARY" in Planning > MRST). MONTH_ID = report month (yyyymm; months kept 2026-10..12,
the month after the current one is rebuilt daily). N_GAP_* = 1 when the row's own ratio breaches +/-20%. Gap % in the explorer =
SUM(BGT) / SUM(base) - 1 on the group's totals (NULL when the base is 0; the BRD row rule gives 0). Stores not in V_PLN_STORE
(DFS placeholders ST-CD-0xx, 0 fixtures) show as zone 'UPCOMING STORES'. Nothing is built or scheduled by V2Pulse.

**Open with the business (23-Nov):** DEN_LAST_SOURCE = FALLBACK on every row (no LAST AVG DENCT feed - it repeats the current
density); ST_MJ_PLAN fixtures / density come from the MRST_SCM_MJ logic (HL02 M_TEES_HS density 216) and differ from the Excel
(120) and DFS VW_MIS_DISP_VS_SALE; AUTO is not 0 (BRD assumed 0). Who runs the ST_MJ_PLAN loader is unknown (not a Snowflake task,
not in the DFS repo).


## Add-on tag is lost on every frontend build (24-Nov)
A frontend build/deploy regenerates pulse/static/index.html and drops all hand-added <script> tags (24-Nov 08:50 build index-bz4OPqi8.js dropped 15 add-ons). After a build, re-add:
    <script defer src="/assets/pulse-dgapfmt.js?v=20261124dg4"></script>
(% sign + red GAP + fit-to-screen on the DISPLAY GAP pages; the file itself in pulse/static/assets is not touched by the build). Restored 24-Nov 09:15, backup _pulsebak\20261124-091506-dgap-tag-restore.

## v3 (24-Nov-2026, manager review) - LIVE
PULSE.V_RPT_DISPLAY_GAP (and so all V_RPT_DGAP_* pages + the summary) now reads:
- rows, BGT FIX (report month), PRV FIX (month before), MBQ AS PER BGT FIX = BGT_DISP_Q: AKS_GOLD.VW_STORE_BGT_FIX
  (every row is there twice -> keep latest UPDATED_AT; density DEN_CUR = BGT_DISP_Q / BGT_FIX)
- L7D AUTO FIX: AKS_GOLD.VW_AUTO_SALE_LIVE = DFS Auto Sale Live = approved run per month (AKS_OPS.AUTO_SALE_NEW_APPROVAL)
- unchanged: LYSP / LYSP AUTO (V_DGAP_BASE = GOLD.ST_MJ_PLAN), MODEL (GOLD.MRST_SCM_MJ), threshold (ST_MJ_GAP_CONFIG)
- months: DEC-2026 .. next month (Jan-27 appears on 1-Dec). Rollback SQL: Desktop\reports\mrst\display_gap\13 - BEFORE V_RPT_DISPLAY_GAP.sql (V65022 laptop).

- v4 (24-Nov-2026): MODEL FIX = AKS_GOLD.VW_STORE_BGT_FIX.ST_MODEL_FIX (report month), replaces GOLD.MRST_SCM_MJ. Rollback: 16 - BEFORE V_RPT_DISPLAY_GAP.sql. Summary dataset display_gap: Pulse Mart serve switched off (script 59) so it reads Snowflake live.

- v6 (26-Nov-2026): BGT VS MODEL / L7D-AUTO / PRV MTH % = (1 - VALUE / BGT) x 100 (user); blank when BGT 0, value missing or model 0. Helper columns FIX_BGT_W_PRV, GN_MODEL, GN_L7D, GN_PRV (= 2xBGT - VALUE) let the V2Pulse growth measures (num/den - 1) give 1 - SUM(V)/SUM(BGT); dataset display_gap re-pointed by V2Pulse script 60. Rollback: 18 - BEFORE V_RPT_DISPLAY_GAP.sql.

- v7 (26-Nov-2026): the three % are now (VALUE / BGT - 1) x 100 (+ = value above budget); GN_* hold the value itself, so the V2Pulse measures (gn_* / bgt_w_* - 1) need no change. Rollback: 19 - BEFORE V_RPT_DISPLAY_GAP.sql.
