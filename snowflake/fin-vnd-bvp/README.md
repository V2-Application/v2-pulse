# VENDOR WISE BOOKING VS PAID (finance, Dhyanu, 24-Dec-2026)

Ram Sir's Vendor Wise Booking Vs Paid, as FinanceHUB shows it on Ledger Reconciliation > Booking vs Paid,
in V2Pulse under FINANCE > COMMERCIAL > REPORTS and 00-ALL FINANCE REPORTS.

| Page | What |
|---|---|
| 03-SUMMARY_PAID | per vendor as of the day picked: OP VAL, CL VAL-V2, PURCHASE / PAYMENT / CREDIT MEMO / ADJUSTMENT DETAILS (TD / MTD / YTD value + count) |
| 02-TD_MTD_PAID | the same with the TD_MTD headings (CL VAL, BOOKING DETAILS) |
| 01-DETAIL-BILL-Vs-PAID | every vendor line on the day it counts |

## Date rules (user: "bill date + clearing date" = FinanceHUB's Summary rules)

- BOOKING RE / RF / KR and CREDIT MEMO KG: bill date (BLDAT), value DMBTR.
- PAYMENT ZP / KZ, debit, cleared: clearing date (AUGDT).
- ADJUSTMENT KA / XK: clearing date (open items: bill date), signed (credit +).
- As of day D an item counts only if its bill date <= D. CL = items with bill date <= D, open or cleared after D. OP = CL on 31-Mar.

## Files

- `fin_vnd_bvp.sql` creates GOLD.FIN_VND_BVP_DAILY (vendor x day from 1-Apr), GOLD.FIN_VND_BVP_DETAIL (lines),
  GOLD.SP_REFRESH_FIN_VND_BVP(), view PULSE.V_FIN_VND_BVP (KIND SUMMARY / DETAIL) and task GOLD.TASK_REFRESH_FIN_VND_BVP
  (every 2 hours 08:15-22:15 IST, COMPUTE_WH, ~10 s a run).
- `run_sql.py fin_vnd_bvp.sql [--call]` runs it as DHYANU_SVC / PROGRAMMER_DEV_ROLE (key via sf_admin.py).
- `gen_0057_migration.py` writes `db/migrations/0057_fin_vnd_booking_vs_paid.sql` (dataset fin_vnd_bvp + report + links).

## Checked 24-Dec-2026

- FinanceHUB's `ledgerSummarySql` (supabase/functions/_shared/ledger-summary.ts) run on the same BRONZE gives the same
  28 figures for every vendor as of 24-Dec, 23-Dec and 30-Nov (0 vendors differ).
- FinanceHUB's cached copy (vendor_ledger_summary_cache) differs only because it was built from an older BRONZE snapshot.
- Detail totals = summary TD / MTD / YTD (17 adjustment lines cleared before 1-Apr with a bill date in the FY count on
  their clearing date, so they are outside FY 26-27 in both).
- V2Pulse's own build_query on the dataset: one day = FinanceHUB; a range adds up TD and shows OP / CL / MTD / YTD of its last day.

Not here (FinanceHUB-only data): Cr Days, Site Name, Cl Val-VDR (vendor's uploaded ledger), Remarks.
Use the report's "Values in = Lakh" for Ram Sir's sheet.
