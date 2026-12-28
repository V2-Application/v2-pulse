# GRC DONE BUT PI PENDING (V2Pulse, Finance)

Finance's template *GRC DONE, PI PENDING REPORTS.xlsx* has the columns GRC NO, GRC DONE, DIV, SUB DIV, MAJ CAT, PO NO, INV NO., VENDOR CODE, VENDOR NAME, GRC QTY and GRC VAL. This report lists every vendor goods receipt (GRC) that is not yet fully invoiced (PI) in SAP.

## Pages
- **GRC DONE BUT PI PENDING**: one line per GRC and major category, oldest first. It shows the template columns plus PO TYPE, PI STATUS (NO PI / PART PI), PI PENDING QTY / VAL and DAYS PENDING.
- **VENDOR SUMMARY**: per vendor and PO type, the GRC count, GRC qty / value, what is pending and the oldest days pending.

## Rules
- Source: SAP PO history `BRONZE.EKBE`. GR rows are VGABE 1; invoice rows are VGABE 2 and carry LFBNR / LFGJA / LFPOS of the GRC they pay. For service POs (ZSER), both point to the service entry sheet.
- Vendor POs only: ZMNB merchandise, ZMNT trading, ZSER service, ZSUB subcontract, ZSFB. Stock transfers (ZSTO, ZUB1, ZSTA) are not included.
- A line is pending when its net GRC qty is above 0 and above the invoiced qty. The pending qty is capped at the GRC qty, and the value is pro-rata of the GRC value.
- PO items with the final-invoice flag (`EKPO.EREKZ`) are left out.
- DIV / SUB DIV / MAJ CAT come from `SILVER.V_VAR_ARTICLE_MASTER` by article, else by the PO item's MC. If neither is known (service lines), they show NA.
- The vendor name comes from `BRONZE.LFA1`. INV NO = the vendor bill number entered on the GRC.

## Files
- `fin_grc_pi_pending.sql`: table GOLD.FIN_GRC_PI_PENDING, procedure GOLD.SP_REFRESH_FIN_GRC_PI_PENDING, view PULSE.V_FIN_GRC_PI_PENDING (SELECT to PULSE_SVC_ROLE), and task GOLD.TASK_REFRESH_FIN_GRC_PI_PENDING (08:30 / 12:30 / 16:30 / 20:30 IST). Run it with `python run_sql.py fin_grc_pi_pending.sql --call` (DHYANU_SVC / PROGRAMMER_DEV_ROLE).
- `gen_0060_migration.py`: writes `db/migrations/0060_fin_grc_pi_pending.sql`, which creates the dataset `fin_grc_pi_pending` and library report `4d3826cc-499f-4c2f-8986-2775cb61595f`. It adds no folder link yet; the path is still to be decided.

## Checked 28-Dec-2026
- Result: 1,110 lines (902 GRCs, 34 vendor / PO-type rows), Rs 66,04,717.48 pending.
- GRC 5010113890 (S.S GARMENTS, PO 5100223606, 4,939 pcs, 11-Oct-2026) has 78 GR lines and no invoice in SAP PROD EKBE.
- The V2Pulse validators pass, and `bi.build_query` returns both pages on Snowflake.
- Data is as of the previous night's SAP copy, so today's GRCs show up tomorrow.
