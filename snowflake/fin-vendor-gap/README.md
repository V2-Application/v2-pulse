# CREDITOR GAP REPORT (Finance, 30-Dec-2026)

Built as VENDOR GAP REPORT (migration 0076); renamed CREDITOR GAP REPORT in 0077, linked right after the CREDITORS
REPORT and above GRC DONE BUT PI PENDING (user, 30-Dec-2026). `gen_0076_migration.py` still writes 0076 as applied.
0079 (`gen_0079_migration.py`): fitScreen on the long tables. 0080: PI NO in the detail tables (and in the CREDITORS
REPORT SALE THROUGH bills table, field renamed PI NO (MIRO)); edited in place, so the generators no longer give the
full live definition.
0081 (`gen_0081_migration.py`, from 0079 + 0080's edit): tabs 02 and 03 merged into one tab 02 GRC VS PI (filter on both
gap types; the data keeps them apart), with PI NO, qty and value on every row; PART PI rows get PI_VALUE from EKBE.
0082 (`gen_0082_migration.py`, from 0081): tab 04 ADVANCE gets the advance ageing columns Adv 0-30 ... Adv > 730
(GOLD.FIN_VENDOR_GAP.ADV_AGE_*, from the creditors ADV_AGE_*, filled on tabs 04 / 05 / 06; they add up to the advance).
0083 (`gen_0083_migration.py`, from 0082): PAYABLE (VENDOR) and NET CREDITORS (VENDOR) on the vendor tables of tabs
04 / 05 / 06 (VND_PAYABLE / VND_NET_CREDITORS = the whole vendor in the creditors report, NET = ADVANCE - PAYABLE, on the
first row of each vendor in the tab only, so totals count a vendor once). Tab 06 PAYABLE (vendor payable on every row) dropped.

PI_NO = the MIRO invoice no (51...): RE bills from the creditors MIRO_NO (tab 08 from BKPF.AWKEY, AWTYP RMRP); a KA
tagged to one RE gets that RE's PI (GOLD.CREDITORS_KA_SOURCE.SRC_MIRO); tab 02 PART PI and tab 05 list the PI
documents on the GRC / PO from EKBE (up to 120 characters); tab 03 as built. Tabs 01 and 09 have none.

Ten vendor gap reports as tabs of one V2Pulse report (FINANCE > COMMERCIAL > GAP REPORTS and 00-ALL FINANCE REPORTS).
Financier (bill discounting) vendors are left out of every tab: M1 203083, Kredx 203374 / 203954, ABCL 203907,
Ujjivan 204030, SMFG 204172. GRC = SAP goods receipt (MIGO); PI = SAP invoice (MIRO).

| File | What |
|---|---|
| `fin_vendor_gap.sql` | table `GOLD.FIN_VENDOR_GAP`, procedure `GOLD.SP_REFRESH_FIN_VENDOR_GAP`, view `PULSE.V_FIN_VENDOR_GAP` (select for `PULSE_SVC_ROLE`), task `GOLD.TASK_REFRESH_FIN_VENDOR_GAP` (08:45, 12:45, 16:45, 20:45 IST) |
| `run_sql.py` | runs the file as DHYANU_SVC / PROGRAMMER_DEV_ROLE: `python run_sql.py fin_vendor_gap.sql [--call]` |
| `gen_0076_migration.py` | writes `db/migrations/0076_fin_vendor_gap.sql` (dataset `fin_vendor_gap`, report, folder links); run from the repo root |

One row per gap item. `GAP_TYPE` is the tab, `GAP_STATUS` the kind of gap, `GAP_VALUE` its amount, `AGE_GROUP` one
bucket set for every tab (`0 NOT DUE YET`, `1 0-30` ... `6 OVER 365`, `NA`).

| Tab | Source and rule |
|---|---|
| 01 PO VS GRC PENDING | EKKO / EKPO / EKET / EKBE: open PO lines (not deleted, delivery not completed) with PO qty above the net GRC qty, one row per PO. Item numbers compared without leading zeros (EKPO `00010`, EKET / EKBE `10`). DELIVERY DATE = latest schedule date of the pending lines; AGE = days past it (negative = not due yet). GAP = pending qty x net price. |
| 02 GRC VS PI PENDING | `GOLD.FIN_GRC_PI_PENDING` (report GRC DONE BUT PI PENDING). |
| 03 GRC VS PI VALUE MISMATCH | GRCs since 01-Apr-2025, per PO + GRC, PI qty equal to or above the GRC qty and PI value off by more than Rs 10 and more than 1%. |
| 04 VENDOR ADVANCE OUTSTANDING | creditors report, ADVANCE > 0; STATUS = advance type. |
| 05 ADVANCE VS GRC ADJUSTMENT | open advance whose PO (creditors PO NO) already has a GRC. |
| 06 PAYMENT TAGGED VS UNTAGGED | open advances with the creditors tag status; GAP = untagged part. |
| 07 TDS PENDING / MISMATCH | open RE / KR bills: TDS from BSIK (QBSHB amount on QSSHB base) against the vendor set-up (LFBW subject types + TDS_CODE_SNAPSHOT rates). Bills whose rate matches a set-up rate are not listed. Open bills only. |
| 08 DUPLICATE PI / INVOICE | only bills in the creditors report (user, 30-Dec-2026) that have another copy in BSIK + BSAK since 01-Apr-2025: same vendor, reference and amount in one fiscal year, net of reversals of the same amount. GAP = amount, except the first open copy when no other copy is paid yet. Copies / paid copies in DUP COUNT and REMARKS. Also same vendor, reference and FY with amounts within Rs 10 (bills of Rs 500 and above; e.g. 302249 ref 720 KR 10,601.12 / RE 10,600.02), status LIKELY DUPLICATE (SAME REF, AMOUNT WITHIN RS 10). 29-Dec: 90 rows / Rs 5,61,523.98 (was 1,422 incl. paid copies). |
| 09 VENDOR LEDGER VS CREDITORS | SAP balance on the creditors snapshot date (BSIK + BSAK cleared after it) against the creditors report net, per vendor, difference > Rs 1. |
| 10 OVERDUE VENDOR PAYMENT | creditors report, payable past the due date, HOLD / DRS / SOR / TBC left out; STATUS = overdue group. |

Checked 30-Dec-2026 (snapshot 29-Dec): tab 02 = FIN_GRC_PI_PENDING (1,107 rows / Rs 64,38,066.68); tab 04 = creditors
advance without financiers (2,556 / Rs 21,78,68,319.02); tab 10 = creditors OD total (2,732 / Rs 89,79,24,273.56);
PO 5200014431 by hand (45 lines, 148,185 qty, Rs 70,52,477.68).

Gotcha: the creditors report TDS column is the TDS base on some bills and the TDS amount on others (9,500 open RE / KR
bills: 4,516 equal BSIK QSSHB, 4,878 equal QBSHB), so tab 07 reads BSIK directly.
