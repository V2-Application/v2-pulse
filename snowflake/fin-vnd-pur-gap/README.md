# VND-PUR GST INPUT GAP (Finance)

Finance's `VND-PUR-DATE-WISE-INV-WISE-GST-INPUT-( MTD )-GAP-REPORT` at article level: vendor purchase lines where the
goods receipt (MM, GRC) and the purchase invoice (FI, PI) differ.

| Remark | Rule |
|---|---|
| PI PENDING | GRC posted, no PI yet |
| SHORT GRC | PI posted, DIFF = MM - FI below 0 (bill more than the GRC value) |
| SHORT PI | PI posted, DIFF above 0 (bill less than the GRC value) |

Flow:

1. VM job `gst_input_gold.py` (task GST_INPUT_GOLD_DAILY, 05:55 IST) reads SAP `ZMM_VND_PUR` for the month to date.
   The same lines fill `GOLD.GST_IN_VND_RAW` (02-VND-PUR-DATE-WISE) and the article gap lines in
   `GOLD.GST_IN_VND_GAP_RAW`, one GRC day per transaction.
2. `GOLD.SP_REFRESH_VND_PUR_GAP()` builds `GOLD.MIS_VND_PUR_GAP` (stage + swap): remarks, SEG / DIV / SUB DIV / MJ from
   `GOLD.ZMC_MASTER`, the small-difference cut-off.
3. `PULSE.V_MIS_VND_PUR_GAP` (plain select + LAST_REFRESHED) is the dataset `mis_vnd_pur_gap`.

Files: `snowflake_vnd_pur_gap.sql` (run with sf_admin.py as PROGRAMMER_DEV_ROLE, idempotent),
`gen_0049_migration.py` (writes `db/migrations/0049_fin_vnd_pur_gst_gap_report.sql`).
