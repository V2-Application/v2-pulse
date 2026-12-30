# CREDITORS REPORT - Snowflake objects (Finance)

V2Pulse library report **CREDITORS REPORT** (dataset `fin_creditors`, Finance > 3-COMMERCIAL): vendor open items as of
each day from SAP's creditors report ZRFI_CREDITOR02, the same as finance's 04-CREDITORS-REPORT-WISE file. The report
definition is in `db/migrations/0036_fin_creditors_overdue_ageing.sql`, generated from the console script
`v2pulse_creditors_report.js` in this folder.

| Object | What |
|---|---|
| `V2RETAIL.GOLD.CREDITORS_OPEN_ITEM` | One row per open item per day. Loaded daily at 05:50 IST by the Finance VM job `creditors_gold.py` (RFC `ZRFC_CREDITORS_LOVABL`, one call per vendor). 35 days plus month-ends are kept. |
| `V2RETAIL.GOLD.CREDITORS_GRC_GST` | GSTIN on each vendor's bills in Finance Hub's GRC bill check (edge function `grc-gst-sf-sync`). |
| `V2RETAIL.GOLD.CREDITORS_ADV_DOC` | Special-GL items from `BRONZE.BSIK` (company code 1100): document, vendor, indicator, advance GL. Merged daily and kept. |
| `V2RETAIL.GOLD.CREDITORS_ADV_PO` | POs read from advance line texts, checked against the vendor in `BRONZE.EKKO`, with account assignment and material group from `EKPO` / `T023T`, and the PO's GL from `ACDOCA`. |
| `V2RETAIL.GOLD.FN_TEXT_PO(text)` | Reads a PO number from an FI line text. |
| `V2RETAIL.GOLD.SP_REFRESH_CREDITORS_ADV()` | Rebuilds the two advance tables. The creditors job calls it every morning. |
| `V2RETAIL.GOLD.CREDITORS_FIN_MAP` | Finance's DIV / SUB-DIV / Nature per vendor, from the finance creditors file (`load_creditors_fin_map.py`). |
| `V2RETAIL.PULSE.V_FIN_CREDITORS` | The report view (`01_v_fin_creditors.sql`). |

Files:

| File | What |
|---|---|
| `01_v_fin_creditors.sql` | Tables and the view. |
| `02_creditors_adv.sql` | Advance tables, function and procedure. |
| `load_creditors_fin_map.py` | Loads `CREDITORS_FIN_MAP` from finance's xlsb. |
| `sf_admin.py` | Runs a SQL file as DHYANU_SVC / PROGRAMMER_DEV_ROLE, with the key from `~/.snowflake`. |
| `v2pulse_creditors_report.js` | The dataset and report console script. |

The SQL is idempotent and already applied in V2RETAIL (owner PROGRAMMER_DEV_ROLE). The SQL is run with
`python sf_admin.py --user DHYANU_SVC --role PROGRAMMER_DEV_ROLE --run 01_v_fin_creditors.sql`.

## Nature (05-Dec-2026)

SAP leaves NATURE blank for some vendors (3,627 lines on the 02-Dec snapshot). The view fills it from the vendor code's
first digit: 2xxxxx = TRADING, 3xxxxx = CAPITAL, anything else = EXPENSES. Where SAP has a value, SAP's value is kept.
`NATURE_SOURCE` says SAP or VENDOR CODE.

## Cashflow (05-Dec-2026)

This applies to advances with special GL indicator **A** (down payments):

- **Advance type** comes from the advance GL's name:

  | GL | Name | Type |
  |---|---|---|
  | 2410000010 | Advance to Trade Creditor | TRADING |
  | 2410000030 | Advance to Capex Creditor | CAPITAL |
  | 2411000010 | Advance to Employees | EMPLOYEE |
  | other 241… (Service, Power & Fuel, Rent, Advertisement) | | EXPENSES |

- **PO**: SAP's PO field is empty on these lines. The PO is typed in the line text instead, e.g.
  `ADV AGAIN PO52*13421` = 5200013421 (two digits, then the number zero-filled to 10 digits), or the full 10 digits.
  The PO is used only when EKKO shows it belongs to the same vendor.
- **PO GL**: from ACDOCA lines that carry the PO. `KTOSL = KBS` is the account-assigned GL; failing that, `BSX` is the
  stock GL. Only POs that already have a goods receipt or an invoice have one. EKKN is not in BRONZE.
- `CASHFLOW_GROUP` is the advance type for 'A' lines, and NATURE for every other line.
- `CASHFLOW_HEAD` for 'A' lines is the PO GL name; failing that, the PO material group; failing that, the advance GL name.
  The generic group "Material group 1" on service POs is skipped. For every other line it is NATURE.
  `CASHFLOW_HEAD_FROM` says which source was used.

02-Dec snapshot, 'A' lines: 1,696, worth Rs 45.46 Cr.

| Group | Lines | Amount |
|---|---|---|
| TRADING | 28 | Rs 17.66 Cr |
| EXPENSES | 1,024 | Rs 14.71 Cr |
| CAPITAL | 641 | Rs 12.95 Cr |
| EMPLOYEE | 3 | Rs 0.14 Cr |

Heads by source: PO GL 217 lines, PO material group 479 lines, advance GL 1,000 lines.

## DIV / SUB-DIV / Nature from the finance file (15-Dec-2026)

Finance relabels SAP's DIV, SUB-DIV and Nature in its creditors file (09-CREDITORS-REPORT-WISE, sheet CR_REPORT_O). On
the 14-Dec file, 5,295 of 16,731 lines differed on DIV, 4,487 on SUB-DIV and 7,623 on Nature. Examples: BILL DISCOUNTING
is recon 1320000013 (-191 Cr), and CHITTA and NONTRADING do not exist in SAP.

`load_creditors_fin_map.py <file.xlsb> <YYYY-MM-DD>` builds the map in `CREDITORS_FIN_MAP`:

- It matches the file's lines to `CREDITORS_OPEN_ITEM` on vendor, document number and posting date. It refuses to load
  if fewer than 95% of the lines match.
- For each attribute, a vendor with a single value gets the row (vendor, '*'). Otherwise it gets one row per SAP value,
  holding the file's most common value for it.
- A document whose file value still differs from that pick gets its own row (`DOC_NO`, `POSTING_DATE` set). Finance
  splits APPS / NON-APPS per document; for example BRITE INTERNATIONAL 202491, bill 1200306870, is APPS while its
  other four bills are NON-APPS. The 14-Dec file gives 137 DIV and 3 SUB-DIV document rows.
- The load is a delete + insert in one transaction.

The view takes the document row first, then the `*` row, then the vendor + SAP value row, then the SAP value. Nature then falls back to the
vendor code, as before. The SAP values stay in `SAP_DIVISION`, `SAP_SUB_DIVISION` and `SAP_NATURE`. `*_SOURCE` says
FINANCE FILE, SAP or VENDOR CODE.

Checked line by line against the 14-Dec file:

| Attribute | Before document rows | With document rows (15-Dec) |
|---|---|---|
| DIV | 16,594 | 16,731 |
| SUB-DIV | 16,728 | 16,731 |
| Nature | 16,731 | 16,731 |

The 137 DIV misses were APPS / NON-APPS lines that finance splits per document; no SAP field explains that split, so
the map now carries those documents. A document posted after the loaded file follows the vendor pick until the next
file is loaded. The view rows (16,779), payable (Rs 685.98 Cr) and grants did not change.

## Due date and overdue from the finance file (15-Dec-2026)

The OVERDUE AGEING page now ages on finance's **DUE DATE** (CR_REPORT_O column 15), not SAP's due date. The loader
adds two kinds of document rows to `CREDITORS_FIN_MAP`:

- `DUE`: the file's DUE DATE where it differs from SAP. It is either a date (finance changed the credit term, NEW CR
  TERM; 231 documents on 14-Dec) or a status: DRS, HOLD, SOR or TBC (3,604 documents).
- `EXCLUDE`: documents open in SAP on the file date that finance left out of its file (48 on 14-Dec): the financier
  offset pairs of UJJIVAN 204030 and ADITYA BIRLA CAPITAL 203907 (KA payable = SA advance, Rs 1.36 Cr each side),
  SIMBA LOGISTICS 600653, three MIX VENDOR codes, VISHAL&SONS 600651 and V2 AFS SAMPLE 700152. The view does not show them.

In the view, `DUE_DATE` and `OD_DAYS` follow the file (SAP values in `SAP_DUE_DATE`, `SAP_OD_DAYS`; `DUE_DATE_SOURCE`
says which). A DRS / HOLD / SOR / TBC line goes to overdue group `X <status>`, to `FIN_DUE_STATUS` and to `OD_ON_HOLD`
instead of a day bucket. `DUE_STATUS` shows the status too.

Checked against the 14-Dec file, every one of the 16,731 lines: payable, advance, net, due date / status, overdue
group, DIV, SUB-DIV and Nature all equal. Totals equal the file's Summary on Vendors: payable Rs 684.49 Cr,
advances Rs 42.94 Cr, net Rs -641.55 Cr.

| Overdue group (Rs Cr) | Payable | Advances |
|---|---|---|
| 0 NOT DUE | 390.26 | 0 |
| 1 OD 1-30 | 114.86 | 0 |
| 2 OD 31-60 | 116.22 | 0 |
| 3 OD 61-90 | 22.54 | 0 |
| 4 OD 91-180 | 2.34 | 0 |
| 5 OD 181-365 | 2.35 | 0 |
| 6 OD OVER 365 | 2.79 | 0 |
| X DRS | 0 | 42.21 |
| X HOLD | 26.81 | 0.20 |
| X SOR | 5.81 | 0.23 |
| X TBC | 0.52 | 0.30 |

Documents posted after the loaded file use SAP's due date and are shown until finance's next file is loaded.

## Overdue ageing (15-Dec-2026)

Page OVERDUE AGEING splits the payable by days past the due date (`OD_DAYS`). The AGEING page counts days since
posting instead. Advances are not included.

| Column | Value |
|---|---|
| `OD_NOT_DUE` | The line's payable when OD_DAYS <= 0. |
| `OD_TOTAL` | The line's payable when OD_DAYS > 0. |
| `OD_1_30` .. `OD_OVER_365` | The line's payable when OD_DAYS is 1-30, 31-60, 61-90, 91-180, 181-365 or over 365. |
| `OD_AGE_GROUP` | '0 NOT DUE' .. '6 OD OVER 365'. |

SAP's AGE_GROUP is not an overdue bucket: it mixes due and not-due lines.

14-Dec snapshot, payable Rs 685.98 Cr:

| Bucket | Lines | Payable |
|---|---|---|
| Not due | 8,433 | Rs 409.29 Cr |
| 1-30 days | 2,401 | Rs 120.07 Cr |
| 31-60 days | 1,683 | Rs 118.85 Cr |
| 61-90 days | 719 | Rs 25.85 Cr |
| 91-180 days | 884 | Rs 5.61 Cr |
| 181-365 days | 1,129 | Rs 3.06 Cr |
| Over 365 days | 1,530 | Rs 3.25 Cr |

The buckets add up exactly to the payable.

## Known issue (resolved)

SAP transport S4DK929523 (03-Dec-2026) broke `ZRFC_CREDITORS_LOVABL` with "Length error in the IMPORT statement". SAP
fixed ZCREDITORS2 in S4DK929731, which was released to PROD on 07-Dec-2026, and the daily load runs again from 11-Dec.

## KA source RE and 60-day sale-through (29-Dec-2026)

`03_creditors_ka_source_st.sql` (run before `01_v_fin_creditors.sql`) builds two tables, refreshed by the task
`GOLD.TASK_REFRESH_CREDITORS_KA_ST` at 06:30 and 10:30 IST (procedure `GOLD.SP_REFRESH_CREDITORS_KA_ST`, about 45 s):

| Table | One row per | What it holds |
|---|---|---|
| `GOLD.CREDITORS_KA_SOURCE` | KA document in the creditors snapshots | REs the KA cleared (BSAK, through re-tagged KAs); for exactly one RE: its MIRO, PO, GRN, gate entry, vendor invoice no and date |
| `GOLD.CREDITORS_BILL_ST` | GRN of an open item or of a KA source RE | units, units sold within 60 days of the GRN, ST %, band, merchandise-only KPI units / sold |

The 60-day % uses the same formula as FinanceHUB sell-through (`st-sync-sell-through`, st-10), so a bill shows one
number in both places: per GRN x generic article, units sold in GRN date .. +59 days (cut at the last sales date) divided by
stock available (vendor receipts from the first receipt to the cut, less sales before the GRN, at least the receipts
inside the window), capped at 1, weighted by the GRN units. Checked 29-Dec: GRNs 5010092297 / 5010115975 / 5010612945 give
29.48 / 21.73 / 40.08, the same as FinanceHUB. Report totals (`st_units`, `st_sold_60`) leave out placeholder codes (6 digits
or fewer after the leading zeros), GRNs with no 60-day figure and discounting partners.

Bands: GREEN = 40% or more after 60 days, RED = below 40%; under 60 days GREEN EARLY (already 40% or more) or PENDING.
The view shows them on trading lines only; discounting partners (M1, Kredx, ABCL, Ujjivan, SMFG) are DISCOUNTING
PARTNER. `ST_TERM` splits credit term under / from 60 days. On 28-Dec: 453 KAs got their source RE (PO NO filled
8,216 -> 8,669 lines); checked on all 7,718 open RE rows that the BKPF / EKBE path gives the same MIRO, PO and GRN as SAP.

### On track at due date (29-Dec-2026)

`GOLD.CREDITORS_BILL_ST_DAY` keeps each GRN's 60-day % for every day of its window (DAY_NO 1-60, same formula; day 60 or
the last day loaded equals `CREDITORS_BILL_ST.ST_PCT_60` on all 18,533 GRNs with a figure). The view reads the day before
the bill's due date (the sales known that morning) and compares it with the FinanceHUB target for that age: none under
day 30, 15% at day 30 rising to 29% at day 44, 30% at day 45 rising to 39.33% at day 59, 40% from day 60.
`ST_DUE_BAND`: ON TRACK / BEHIND AT DUE DATE; before the due date ON TRACK / BEHIND SO FAR (NOT DUE YET) or NOT DUE YET
(UNDER 30 DAYS); TOO EARLY AT DUE (DUE BEFORE DAY 30); NO GRN SALE-THROUGH (SEE ST BAND); NO DUE DATE. On 60+ day terms
a bill past its due date gets ON TRACK exactly when its ST BAND is GREEN.
