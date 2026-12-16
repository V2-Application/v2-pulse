---
name: v2pulse-pln-sale-auto-gap
description: "Planning > GAP REPORTS > BGT VS AUTO SALE GAP (pln-sale-auto-gap, 10-Dec-2026): BGT (Month Plan Live) vs approved Auto Sale Live (Ajay) SALE_Q/V_RXL_CAP, via PULSE.V_PLN_SALE_AUTO_GAP"
metadata:
  type: project
  modified: 2026-12-10
---

10-Dec-2026 (user: "use the auto sale v and auto sale q columns from this [Auto Sale Live (Ajay)] to create a similar report to bgt vs lysp").

**Columns (user's list, in order):** MONTH YEAR ST_CD ST_NAME STATE STATUS SEG DIV SUB_DIV MAJ_CAT SSN BOOKFOLD | BGT SALE Q, AUTO SALE Q, BGT SALE V, AUTO SALE V.
No MTD / % / gap labels (not asked for; BGT vs LYSP has them).

**Data:** `V2RETAIL.PULSE.V_PLN_SALE_AUTO_GAP` (deploy/pln_sale_auto_gap.sql, owner DATA_PLATFORM_ADMIN, SELECT to PULSE_SVC_ROLE).
- BGT = `AKS_GOLD.GLD_MONTH_PLAN_APPROVED.WITH_STR_FINAL_Q/_V` (V in rupees).
- AUTO = `AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE.SALE_Q_RXL_CAP / SALE_V_RXL_CAP` (= screen's AUTO-SALE QTY / VAL (TTL)).
  TRAP: SALE_V_RXL_CAP is stored in LAKHS; the view multiplies by 100000. Do not use FINAL_Q/FINAL_V (older calculation).
- Months = months with an approved Ajay run (Nov-26..Apr-27 on 10-Dec); FULL join on month x store x maj-cat; Product Master inner join,
  store / STATUS / BOOKFOLD exactly as V_PLN_SALE_MTH_RPT. 298,527 rows per month, nothing dropped.
- Checked 10-Dec: per-month totals equal both sources (DEC-2026 AUTO 46,210.9 L / 1,30,52,774; BGT 48,161.7 L / 1,36,57,996).

**App:** `mis_pln_explorers.py` VIEWS["sale-auto-gap"] (copy of "sale-mth-gap" with its own view/meas) + REPORTS["pln-sale-auto-gap"];
RPT entry in stmj-explorer.js (page_spec output); PAGES_V / core.js stamp `20261210autogap`.
Menu: deploy/add_pln_sale_auto_gap.sql = folder GAP REPORTS > BGT VS AUTO SALE GAP, report matrix report_detail.

**+ gap columns (10-Dec-2026, user: "add gap % and <70% / >130% columns like lysp"):** view adds DIFF_BGT_AUTO_V_PCT /
GAP_BGT_AUTO_Q_PCT = (BGT / AUTO - 1) x 100 and GAP_V / GAP_Q labels; explorer adds DIFF-(BGT-AUTO)-V, GAP-(BGT-AUTO)-Q,
BGT VS AUTO DIFF GAP V / Q (+ CNT_* counts off layout), copied from sale-mth-gap. TRAP (same as LYSP): the 70/130 bands are applied
to a growth % (0 = equal), so almost every row reads '<70%' (Mar/Apr-27: all rows). Copied as the user's LYSP rule; flagged to the user.
15-Dec-2026: raised again; user checked and confirmed "the formula is fine" (bands on (BGT/AUTO - 1) x 100 stay, do not change them).
Column labels renamed (user: "just update the column name"; later all three reports, see v2pulse-pln-sale-act-gap.md): DIFF-(BGT-AUTO)-V -> "BGT vs AUTO % - V", GAP-(BGT-AUTO)-Q -> "BGT vs AUTO % - Q"
(mis_pln_explorers.py, VIEWS["sale-auto-gap"] meas DIFF_V / GAP_Q; ids unchanged so saved layouts keep working). Menu / 1_LINER
descriptions in Postgres/Snowflake still say the old names (not changed).

**Library layout (10-Dec-2026, user screenshot "bring this here ... below in a fresh line"):** in Planning > GAP REPORTS the matrix
(pulse/theme/overrides.js, PLN_GAP_ROWS branch) packed every sub-folder into one block under the first heading, so BGT vs AUTO SALE GAP
showed inside the BGT VS LYSP SALE GAP block. Now each main folder under GAP REPORTS gets its own heading + its own packed rows, one
block below the other. Inside BGT VS LYSP SALE GAP itself nothing changed (one block, no heading).

**Full gap set (10-Dec-2026, user: "create all other gap reports"):** same as BGT VS LYSP SALE GAP, built by AUTO copies of its scripts:
- `deploy/add_pln_sale_auto_gap_folders.sql`: folder's 1_LINER (pln-sale-auto-gap-1l, report_one, sort 10; core report sort 20 via
  fix_pln_sale_auto_gap_sort.sql) + sub-folders DIFF GAP V (>130%) / V (<70%) / Q (>130%) / Q (<70%), each a 1_LINER (gap_one) and a GAP REPORT (gap_detail).
- `deploy/gen_pln_auto_gap_masters.py` -> `pln_sale_auto_gap_masters.sql` (Snowflake views V_PLN_SALE_AUTO_GAP_V_GT130 / _V_LT70 / _Q_GT130 / _Q_LT70)
  + `add_pln_sale_auto_gap_masters.sql` (mst.master pln-sale-auto-gap-*, GAP REPORT links -> /masters/view/...). No MTD columns, no all-rows master.
- `deploy/gen_pln_auto_gap_1liners.py` -> `add_pln_sale_auto_gap_1liners.sql` (bi.dataset pln_sale_auto_gap + 5 library dashboards, ids uuid5 'v2pulse:bi:<code>').
- Rows on 10-Dec: V >130% 60,949; V <70% 16,92,963; Q >130% 60,949; Q <70% 16,92,771 (most rows are <70%, see TRAP above).
- Folder id 5ae29f2d-499f-40c9-816b-f79a091edc19 added to PLN_GAP_ROWS in overrides.js (row layout when the folder is opened).
- Masters / dashboards / menu are data in Snowflake + Postgres = live at once; the core explorer report and the library block layout need the code deploy.
