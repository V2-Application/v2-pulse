---
name: v2pulse-alc-auto-sale-live
description: Reports > Allocation > ALLOCATION > MASTER > AUTO SALE LIVE (15-Dec-2026) - AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE as an allocation explorer; objects, aggregation decisions, deploy state
metadata:
  type: reference
  modified: 2026-12-15
---

What: user asked "new report: AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE as auto sale live". Filed next to DISPLAY MASTER in Allocation >
ALLOCATION > MASTER (see [[v2pulse-alc-disp-master]], same pattern).

## Source
`V2RETAIL.AKS_GOLD.VW_AUTO_SALE_AJAY_LIVE` = AKS_GOLD.AUTO_SALE_AJAY_PLAN joined to AKS_OPS.AUTO_SALE_AJAY_APPROVAL: the APPROVED
auto sale plan only, one run per MONTH_YEAR; a month nobody approved is absent. ~140 columns. One row per ST_CD x MAJ_CAT x month
(checked unique). 15-Dec: NOV-2026..APR-2027, 298,527 rows a month, 659 stores (about 214 not in the MIS store master -> ZONE 'NA'),
453 MAJ_CATs. PULSE_SVC_ROLE has no SELECT on it (owner ACCOUNTADMIN; DPA has SELECT).

## Objects
- View `V2RETAIL.PULSE.V_RPT_ALC_AUTO_SALE_LIVE` (deploy\35_alc_auto_sale_live_view.sql, owner DPA, SELECT to PULSE_SVC_ROLE):
  every source column, + ZONE / REG from SLV_MIS_STORE_MASTER; RUN_ID, OP_DATE, CREATED_AT, APPROVED_AT as text;
  ARS_SESSION = MONTH_YEAR, MONTH_DT = MONTH_DATE. Per-month FINAL_Q / FINAL_V checked equal to the source.
  If the source gains or drops columns, re-generate the view + spec (the view lists columns explicitly).
- Explorer `alc-auto-sale-live` (mis_alc_explorers.json + RPT entry in stmj-explorer.js); `/mis/alc-explorer?rpt=alc-auto-sale-live`.
  New spec key `pick_default: "current"` (mis_alc_explorers.py): the dropdown opens on the newest month starting on or before
  today, labelled "(current)", because the plan runs months ahead (else it would open on APR-2027).
- Subtotals: Q / V / stock / MBQ / excess / short / month totals summed; L7 / MTD / L30 GM % weighted (GM V / V); per-day,
  %, PSF, ASP, density, days, factors, REF_*, and store-level repeats (APF, RXL_L, STORE_AUTO_L, BTM_UP_RXL, *_ST_PSF:
  one value per store x month) averaged. FINAL_MONTH_AVG_Q/V hold month totals (= TTL_MONTH_SALE_Q) -> summed.
- Library: rpt.report `alc-auto-sale-live` (link, report_detail) in MASTER: deploy\add_alc_auto_sale_live.sql/.bat.
- Version stamp 20261215asl (core.js PAGES_V, index.html core.js?v=).

## State (15-Dec-2026)
- Done: Snowflake view (shared, so prod has it); library row in the LOCAL database; checked on localhost:8882 (opens on DEC-2026,
  298,527 rows, totals = source).
- Not done: share deploy (pulse_deploy.sh + update.bat + add_alc_auto_sale_live.bat on the server), together with DISPLAY MASTER.
