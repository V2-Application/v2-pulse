# BRS - bank reconciliation statement (Finance)

V2Pulse shows FinanceHUB Bank Reconciliation's BRS for BOM-7601 (Bank of Maharashtra A/C 60532657601): the main
statement and its 4 gap sections, exactly as in the BRS xlsx finance downloads from FinanceHUB
(finance's "BRS BOM.xlsx" + the 4 gap files are cut out of that file). Nothing is recalculated here.

| Report | Dataset | View |
|---|---|---|
| BRS - BANK RECONCILIATION STATEMENT | fin_brs_statement | PULSE.V_FIN_BRS_STATEMENT |
| BRS GAP - CREDIT RECEIVED BUT ENTRY NOT YET DONE IN BOOKS (S1) | fin_brs_s1 | PULSE.V_FIN_BRS_S1 |
| BRS GAP - AMOUNT DEBITED BY BANK ENTRY PENDING IN BOOKS (S2) | fin_brs_s2 | PULSE.V_FIN_BRS_S2 |
| BRS GAP - CHEQUES DEPOSITED BUT NOT YET CREDITED BY BANK (S3) | fin_brs_s3 | PULSE.V_FIN_BRS_S3 |
| BRS GAP - CHEQUES ISSUED BUT NOT YET PRESENTED FOR PAYMENT (S4) | fin_brs_s4 | PULSE.V_FIN_BRS_S4 |

## Data flow
1. FinanceHUB page /bank-reconciliation -> VM-CRM task BRS_RECO_WORKER (fh_worker.py) builds the BRS xlsx and saves
   its lines in FinanceHUB `public.bank_reco_lines` (sections STATEMENT, S1-S4, MEMO_IN, MEMO_OUT).
2. `fin_brs_pulse.py` (this folder; runtime copy `Desktop\New folder\FIN_BRS_PULSE`, scheduled task "FIN BRS to
   Snowflake", `run_fin_brs_pulse.cmd`, every 30 min 08:00-22:00 IST) takes the latest done PROD run per as-on date,
   checks its lines against the run's own totals and replaces that date in `GOLD.FIN_BRS_RUN` / `GOLD.FIN_BRS_LINE`
   (`fin_brs.sql`, run with `run_sql.py`). A re-run of a date (e.g. "After posting to main") replaces it.
3. V2Pulse datasets have snapshot_dim BRS AS ON: each report opens on the latest BRS; a date picks an earlier one.

## Checks (28-Dec-2026)
FinanceHUB's BRS for 24-Dec (run b3790b0b) = S1 40 / 51,76,30,985.50; S2 109 / 1,18,78,319.80; S3 1 / 7,50,00,000;
S4 356 / 10,08,97,354.19; difference -0.38. All 15 PROD as-on dates 30-Nov..24-Dec: section counts and totals =
each run's own result. Finance's BRS BOM.xlsx = run 14353a17 (22-Dec), later replaced by re-run eefb17b6.
