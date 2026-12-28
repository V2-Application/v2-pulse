# STO-PUR GST INPUT GAP (finance's STO Purchase GAP Report)

User, 28-Dec-2026: "Vendor STO Purchase Gaps 23.12.2026.xlsx make this and have this infront of the sto gap report".

The STO invoices of 05-STO-PUR-INV-WISE-GST-INPUT where the receiving site's goods receipt (MM) and its purchase
invoice (FI, PI) differ. One row per STO invoice, TD and MTD as of the picked day (default yesterday), in finance's file
columns plus GAP REMARKS, the invoice / last GRC / last PI dates and PENDING DAYS.

| Remark | Rule |
|---|---|
| PI PENDING | MM posted, FI qty and value 0 |
| SHORT PI | MM - FI above 0 |
| SHORT GRC | MM - FI below 0 (e.g. PI before the goods receipt) |

A difference below Rs 10 is left out. This is inferred: finance's 23-Dec file leaves Rs 0.47, 2.76 and 2.77 unremarked
and remarks Rs 25.40 and 55.34.

- **Data:** `PULSE.V_FIN_STO_PUR_GAP` (`fin_sto_pur_gap.sql`, a plain view) <- `GOLD.MIS_GST_IN_STO` (SP_REFRESH_GST_INPUT,
  VM job gst_input_gold.py 07:45 IST). Nothing new to schedule.
- **V2Pulse:** migration `0064_fin_sto_pur_gap.sql` (`gen_0064_migration.py`), report `cff1068b-4e59-451a-a547-6decb5ab785e`.
  Pages: STO-INV, SUMMARY, SENDER, RECV-SITE.
- **Placement:** FINANCE > COMMERCIAL > GAP REPORTS and 00-ALL. `pulse/theme/overrides.js` GAP_PAIRS draws it beside
  05-STO-PUR-INV-WISE-GST-INPUT.

## Check (28-Dec-2026, finance's 23-Dec file)
- **All invoices:** all 10,100 STO invoices in the file are in GOLD.MIS_GST_IN_STO for 23-Dec, with the same MM / FI
  qty and value. The exception is 264010000230 (DX01 -> DH24), whose PI was posted on 24-Dec.
- **Gap rows:** the view gives 18 gap invoices for 23-Dec. They are finance's 19 remarked invoices (17 PI Pending,
  2 Short PI) with the same remarks, minus 264010000230.
- **Transfer-in:** 3 intra-state invoices differ in TRF-IN value. Those are transfers, not gap rows.
