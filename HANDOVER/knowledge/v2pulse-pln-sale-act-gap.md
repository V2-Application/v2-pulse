---
name: v2pulse-pln-sale-act-gap
description: "Planning > GAP REPORTS > BGT VS ACTUAL SALE GAP (pln-sale-act-gap, 10-Dec-2026): BGT (month plan; current month day-wise till the last sale day) vs Day Ref actual sale, via PULSE.V_PLN_SALE_ACT_GAP, + full 1_LINER / GAP REPORT set"
metadata:
  type: project
  modified: 2026-12-10
---

10-Dec-2026 (user: "create bgt vs actual sales report"). Two sessions built it in parallel; the user chose "like AUTO" (this note).
The other version (ACH% = ACT / BGT, bands on ACH%, VAR columns, whole-month BGT) was replaced the same day; its SQL file was overwritten.

**Design = BGT vs AUTO SALE GAP with ACT in place of AUTO** (see v2pulse-pln-sale-auto-gap): columns MONTH YEAR ST_CD ST_NAME STATE STATUS
SEG DIV SUB_DIV MAJ_CAT SSN BOOKFOLD | BGT SALE Q, ACT SALE Q, BGT SALE V, ACT SALE V, DIFF-(BGT-ACT)-V, GAP-(BGT-ACT)-Q, BGT VS ACT DIFF GAP V / Q.
DIFF % = (BGT / ACT - 1) x 100; labels <70% / 70-130% / >130% on that % (the user's LYSP rule, kept on purpose).

**Data:** `V2RETAIL.PULSE.V_PLN_SALE_ACT_GAP` (deploy/pln_sale_act_gap.sql, DPA-owned, SELECT to PULSE_SVC_ROLE).
- LD = last day with sale: MAX(CAL_DATE) <= today with ACT_SALE_V <> 0 in AKS_SILVER.SLV_FCT_DAY_REF. TRAP: Day Ref holds future dates
  (to Nov-27) with 0 sale, so "max date" alone is wrong.
- ACT = Day Ref ACT_SALE_Q / _V (rupees) per month up to LD; negative month totals -> 0.
- BGT, like for like: completed months = GLD_MONTH_PLAN_APPROVED WITH_STR_FINAL (whole month); LD's month = GLD_MONTH_PLAN_DAY_WISE_LIVE
  WITH_STR_FINAL from the 1st to LD. TRAP: day-wise Oct-26 total (51,149 L) differs from the monthly plan (55,146 L); Nov/Dec match.
- Months = month plan months up to LD's month (Oct-26..Dec-26 on 10-Dec). FULL join; Product Master inner join (Oct loses ~24k rows of
  maj-cats not in the Product Master, as the LYSP report).
- 10-Dec totals: BGT 1,17,644 L vs ACT 1,03,183 L; 8,79,209 rows. Condition views: V >130% 79,349 / V <70% 7,56,779 / Q >130% 75,624 / Q <70% 7,60,179.

**App:** mis_pln_explorers.py VIEWS["sale-act-gap"] / REPORTS["pln-sale-act-gap"] (copy of the AUTO block); RPT entry in stmj-explorer.js;
PAGES_V `20261210actgap2`. overrides.js PLN_GAP_ROWS + folder 1605763e-fee9-48c2-a036-755a0ffc7571.
**Menu / set:** add_pln_sale_act_gap.sql (folder + core), add_pln_sale_act_gap_folders.sql (1_LINER + 4 condition folders),
gen_pln_act_gap_masters.py -> pln_sale_act_gap_masters.sql (Snowflake V_PLN_SALE_ACT_GAP_V_GT130 / _V_LT70 / _Q_GT130 / _Q_LT70) +
add_pln_sale_act_gap_masters.sql, gen_pln_act_gap_1liners.py -> add_pln_sale_act_gap_1liners.sql (dataset pln_sale_act_gap + 5 dashboards),
fix_pln_sale_act_gap_sort.sql (1_LINER 10, core 20).
