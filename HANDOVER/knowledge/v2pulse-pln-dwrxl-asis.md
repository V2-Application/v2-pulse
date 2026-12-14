# Planning: DAY-WISE RXL TD-MTD SALES SUMMARY (the workbook as is)

13-Dec-2026. Page `/day-wise-rxl-td-mtd-sales-summary`, library Planning (dept:MERCH) > SALE PLAN > DAY-WISE RXL TD-MTD SALES
SUMMARY (one link per sheet, seeded by `sopchk.seed` -> `dwrxlx.seed`).

User's ask: show the planning team's `DAY-WISE-RXL-TD-MTD-SALES-SUMMARY-<date>-NEW.xlsb` in its own format and layout, **with the
Excel's own data**: "take it as separate or independent ... as is excel copy paste ... do not join with any other table", "keep
excel data as is do not join from any table". So nothing is recomputed from Snowflake sources. The file IS the data.

## How it works
- Layout: `pulse/modules/dwrxlx_spec.json`, made by `tools/dwrxl/build_dwrxl_spec.py <workbook saved as .xlsx>` (openpyxl
  cannot read .xlsb styles). The spec holds, per sheet:
  - the header rows, with merged headings, fills and theme tints resolved;
  - each column's number format (`fmt` num/pct/date/text plus `dp` decimals);
  - the columns Excel hides (`xhide`);
  - the summary rows on top (`top_rows`), the first data row (`data_from`) and the heading cells (`h`, `hf` date formats).
  Re-run the builder only when the workbook's columns change.
- Data: an admin uploads the day's workbook on the page with the **Upload workbook** button, which needs `mis.admin` and runs in
  two steps: check, then confirm. `dwrxlx.parse` reads the values Excel last computed (pyxlsb for .xlsb, openpyxl for .xlsx).
  - pyxlsb reports error cells as `'0x17'`; they are mapped to `#REF!` and the other Excel error texts.
  - Every sheet must be present and every column heading must match the template (digits ignored, because the headings hold
    dates). Otherwise the upload is rejected and nothing is loaded.
- Storage (deploy/pln_dwrxlx.sql, created 13-Dec, owned by DATA_PLATFORM_ADMIN, PULSE_SVC_ROLE select/insert/delete):
  - `PULSE.DWRXLX_<KEY>_H` has one table per sheet: AS_OF = the date in A1 of 01-DAY-WISE-TD-MTD-RXL, ROW_NO = the Excel row.
    C001 = `TOTAL` on the summary rows and C002.. = columns A...
  - `DWRXLX_META_H` holds one row per date, with HDR = the file's headings as JSON (the dates in headings change daily).
  - The views `DWRXLX_<KEY>` / `DWRXLX_META` show the latest AS_OF. An upload replaces its date in one transaction.
- Keys: REG, DAY, ZONE, TER, LYSM_SALE, LYSM_GM, YTLM, L30D.
- Page: the shared sopchk page (app.js). Hooks were added to `sopchk.Pack`:
  - `_columns` returns the headings of the shown date's file.
  - `_extra` adds `upload`, `start` (open DAY) and `f0` (DAY opens filtered to DATE = report date, as the workbook is saved; the
    filter follows the date picker).
  - spec `asis` stops sopchk copying "TOTAL" into the first shown column.
  - Column `dp` makes app.js print Excel's decimals without good/bad colours.
- `DwrxlPack._ver` (the time of the last upload) keys the gateway cache, so a new file shows at once in that process.

## Notes
- The source workbook's REG-WISE sheet is all `#REF!` (broken formulas in the file itself). It shows as is.
- Parsing the 4.5 MB .xlsb takes about 35 s locally (16,123 rows on the main sheet); the upload runs in a threadpool.
- `pyxlsb==1.0.10` was added to requirements.txt, so update.bat must install it.
- The older DFS explorer "Day Wise RXL Summary" (PULSE.DWRXL_EXP, mis_dfs_rpt_explorers.py) is a separate, computed report.
  Do not mix the two up.
