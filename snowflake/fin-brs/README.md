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

## PNB-0252 + gap reports beside the BRS (0063, 28-Dec-2026)
User: "have the brs gap report against the brs and add the pnb brs too and same gap reports 4".
- Every bank has its own 5 reports, each on its own per-bank PULSE view (a report's as-on picker = that bank's dates):
  BOM-7601 -> `PULSE.V_FIN_BRS_STATEMENT`, `V_FIN_BRS_S1..S4` (reports renamed "BRS BOM-7601 ...");
  PNB-0252 (Punjab National Bank A/C 4615008700000252) -> `PULSE.V_FIN_BRS_PNB_STATEMENT`, `V_FIN_BRS_PNB_S1..S4`
  (datasets fin_brs_pnb_statement, fin_brs_pnb_s1..s4). Both read `GOLD.V_FIN_BRS_STATEMENT_BASE` / `V_FIN_BRS_LINE_BASE`.
- The statement is now read from the file's own STATEMENT lines (labels as in FinanceHUB's xlsx), not rebuilt from
  totals.
- `pulse/theme/overrides.js` GAP_PAIRS: each bank's 4 gap reports (REVENUE > GAP REPORTS) are drawn on the row of its
  statement (REVENUE > REPORTS).
- PNB run 1c23daba (16-Dec, as on 15-Dec) is a BOM statement uploaded under PNB-0252 (difference Rs 30.34 Cr):
  `fin_brs_pulse.py` EXCLUDE_RUNS skips it; PNB 15-Dec = run 9457ee5d (difference -1,60,10,793.99 = the opening gap
  carried from 01-Dec). The 22-Dec PNB run 6fb1bbbf failed in FinanceHUB (no BRS), so PNB has one date until finance
  runs it again.

## Gap report names (0067, 28-Dec-2026)
User: "remove the brs pnb or brs bom account and gap sentence just keep the name of the gap".
- The 8 gap reports are named by the gap only (e.g. "CREDIT RECEIVED BUT ENTRY NOT YET DONE IN BOOKS"). This applies to the report name, its table titles and its FINANCE folder links.
- The bank shows from the row each gap sits on, beside its bank's statement. The two statements keep "BRS BOM-7601 - ..." / "BRS PNB-0252 - ...".
- `gen_0061_migration.py` / `gen_0063_migration.py` still write the old names; they are history, and 0067 renames after them.
