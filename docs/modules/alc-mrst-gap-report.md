# MR-ST-MJ-ALC-GAP-REPORT (local build from Snowflake)

```
python build.py                                   # latest ARS session in BRONZE.ALC_ARS_GRID_MJ
python build.py --session 20261018_090624_364     # a given session
python build.py --no-excel                        # CSVs only
python tieout.py 2026-10-17 "01-ST-ONE-LINER CMD" # compare a built sheet with the template's cached values
```
Use the bundled snow-cli Python (`%LOCALAPPDATA%\pyapp\data\snowflake-cli\...\python.exe`); it has pyxlsb, and the
Snowflake connection is `..\alloc-gap\sfconn.py`. A run takes about 2 minutes for the SQL and CSVs, plus the Excel fill.

Output: `out\<report date>\MR-ST-MJ-ALC-GAP-REPORT-<report date>-ALL-ST-ALL-ALC.xlsb`. The **report date is the session day
minus one**: the template named 2026-10-17 holds session `20261018_090624_364`. The template
(`Desktop\v2-tna-sahayak\...TEMPLATE.xlsb`) is copied and never modified.

## How it works
1. `build.py` reads the template's **SCH-ST** sheet (the team's live run-day schedule) into a temp table.
2. `sql/alc_gap_report.sql` builds every data sheet. Its column aliases are the template's column letters, and each
   formula is the template's own: the row-3 logic notes plus the row-14/15 formulas.
3. Each sheet is written as a typed text file and pasted (values) by `fill_template.ps1` into the copy at its first
   data row. Headers, totals rows, formats and the DASHBOARD COUNTIFS formulas stay live.

| Sheet | Grain | First data row | Source |
|---|---|---|---|
| 02-ST-MJ | store x major category, SEG APP + GM | 16 | `BRONZE.ALC_ARS_GRID_MJ` (session) + masters |
| 03-CO-MJ | major category | 16 | rolled up from 02, plus 04 |
| 04-CO-ART | gen-article x colour | 16 | `ALC_ARS_MSA_OP_CL` (GEN_CLR + DETAIL), DC bin snapshot, ET_STOCK_DATA, sales, GRC, LIPS |
| 01-ST-ONE-LINER, 01-ST-ONE-LINER CMD | store | 15 | rolled up from 02 |
| DIV-SUMMARY | SEG x DIV, by season block | 10 | 02 |

Masters (BGT GND/DISP, ALC GND, installed GND, puja stores and MJs, ALC frequency, cover days, MJ status,
size-applicable) are `BRONZE.ALC_GAP_MST_*`. `..\alloc-gap\load_masters.py` loaded them from gap-allocation.xlsb on
2026-10-16. Re-run it when the team changes them.

## Tie-out (session 20261018_090624_364 vs the template's cached CMD sheet)
- Every quantity column (sale, SLOC stock, intra, PRD, STO, PTL, pending DO, DC pending, display, MBQ, allocation,
  hold, fill rate, short, excess, low/high-FR MJ counts) is exact on 462 of 464 stores.
- The company ALC DISP total is 30,640,351, the same as the template.
- HO52 and HX13 are slightly higher in the template on every column (open item).
- DC PEND-Q = STO + V06 + V07 + PTL block AP:BB + PND DO-Q. The later DH24 PTL columns (V06/V19/V23/V24/V05) are not in
  it. This was reverse-engineered from the cached values, because the template cell has no formula.

What does not tie, and why:
- **SCHLD ST (O)** and the counts that depend on it (CZ, DA, DC). The output follows the SCH-ST formula: 234 stores
  scheduled for TUE, the same as SCH-ST's own cached flags. The cached CMD column marks 457 stores, so it was pasted from
  another day.
- **DIV-SUMMARY**: the template's cached figures total 2.9M ALC DISP against 30.6M on its own CMD sheet, so they are stale.
- **PUJA ST, ALC FREQ, ST STAT (3 CLOSED stores), store names**: these come from masters dated 2026-10-16, while the
  template used a newer MR-ST.
- **CMD DJ and EJ:EN**: the template only has these formulas on a few rows. The output fills every row.

## Columns with no live source (left 0 or blank)
- 02: AD/AE (0006/0017 stock), AM (V06), AI/AJ (PRD FRK/KOL) and BG (DH24 PTL V05) are not in the ARS grid.
- 02: M (ST PIC), DB, DJ:DN, DP:DW (RL/WRL/NL option counts) have no source.
- **Store aging** (02 EU:EX, 01 DU:DX, CMD EF:EI) has no live source. `GOLD.FACT_STOCK_AGING` stopped on 2026-05-14,
  and the MRST dump tables stopped in April 2026. The team takes these from the MR-ST report.
- 04: N/O (fabric article and vendor), Y (art status), AU:AX (hub in-transit, PRD, STO at article level) and CG (I-ROD
  count) have no source.
- 03: CA:CE, CG, CH, the HOLD MSA columns, DU:DW ("AMIT SIR" hold gaps) and EB have no source.

## Choices made where the template could not be followed literally
- 04 rows are every gen-colour with ARS MSA in the session, plus every one with DH24/DW01 stock in the bin snapshot
  (about 232k). The team's version lists the rows of the MR-DC-VEND-GEN-CLR-ART report.
- 04 attributes (vendor, merge vendor, ref art, MRP, design no, buying type, fit) come from `GOLD.DIM_PRODUCT_V2`.
- 04 store stock is `ET_STOCK_DATA` on the report date. INTRA is `TRAME`.
- 04 DC V01/V02 is the bin snapshot by storage type. PROC GRT is `GRT STK` in the latest snapshot before the run day,
  and UN-PROC GRT is SLOC 0032.
- 04 F_AGING and F-LAST AGING are days from the first and last DC GRC (`ET_GRC_DATA` 101 at DH24/DW01) to the run day.
  This is an assumed definition, so check it with the team.
- 04 LAST DO date is the latest `LIPS.ERDAT` from DH24/DW01 in the last 30 days. Older DOs cannot change the 0-15 day test.
- TEMPLATE FIX, 03 DX ("BGT DISP IS ZERO"): the template tests H (size applicable, Y/N) for ACT/T-ACT, so it could
  never fire. The output tests F (MJ status).
- TEMPLATE FIX, 02 ES (DW01 PROC GRT): the template sums 04 BD (DH24) again. The output uses 04 BI.
- DASHBOARD rows 9 and 10 swap their labels ("HIGH FILLRATE IN UPC" counts LOW-FR%). This is left as in the template.
- RULE CHANGE (allocation team, 2026-10-22), 04 CT (AGING GAP) and CU (MANUAL ALC): both also need remaining MSA after
  allocation (CA) > 0. As written in the template, they fired on gen-colours with nothing left at the RDCs. On 2026-10-20,
  MANUAL ALC went from 220,806 to 353 rows and AGING GAP from 133,553 to 4. The xlsb from build.py and V2Pulse both follow this.
- FIX 2026-10-22, 01-ST-ONE-LINER AR (DW01_PTL_V06_Q, the sum of 02 AS) was missing from the 01 SQL; 01 CMD had it.
- HEADINGS: on both 01 sheets, the template's PTL headings are in a different order from what their formulas sum (the
  column headed "DH24 PTL V06_Q" sums 02's DH24_PTL_V07_Q). The values follow the formulas, so extract_headers.py names
  each 01 PTL column, and "(MBQ) ST-TTL", after the 02 column it sums.
