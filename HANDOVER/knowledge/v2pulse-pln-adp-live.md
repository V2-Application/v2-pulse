# AUTO DISPLAY LIVE PLAN (pln-adp-live) - 17-Dec-2026

- Planning > DISPLAY > AUTO DISPLAY LIVE PLAN, `/mis/pln-explorer?rpt=pln-adp-live`. Source: `V2RETAIL.AKS_GOLD.GLD_ADP_LIVE`, a TABLE that
  DFS (Auto Display Plan > accept a saved plan / Auto Display Plan Live > Sync) fills: one approved plan per month, store x maj-cat.
- Code: `pulse/modules/mis_adp_live.py` (columns, headings, totals) + the `adp-live` block in `mis_pln_explorers.py`; card
  `deploy/add_auto_display_live_plan.sql`; page entry = the RPT literal in `stmj-explorer.js` (must equal `page_spec()`).
- Columns are READ from the table (every 5 minutes), never listed in code: DFS adds columns itself. Empty ones are hidden. Order and
  headings come from the newest plan's LAYOUT_JSON (`AKS_OPS.ADP_SAVE_LOG`) until a MIS admin saves a column set.
- Column groups ([+] / [-], closed at first) follow the user's template FixtureCore_FEB-27_2027-02-01_HS.xlsx: `OPEN` / `OPEN_REF` = the columns that
  stay; names = DFS's Excel headings (`HEAD`). New number columns show by themselves also under a saved layout (`with_new`: new = not in the saved
  order; an admin's removed column stays in the order, so it stays off). A layout saved without an order (widths only) keeps its widths and gets DFS's order and groups.
- Totals copy DFS `autoDisplayPlan.js` groupSpec. If DFS changes a rule there, change `measure()`.
- Columns are read by position (`x.$n`): `%` in a name breaks the connector as soon as a filter is applied.
- Test: `python tests/modules/pln-adp-live/check_adp_live.py`.
- 21-Dec-2026 "GAP columns in DFS but not in the report": not a bug. DFS approved the FEB-27 plan at 08:14 with new bands (STORE BGT FIX,
  BGT SALE Q, FINAL AUTO DISP, GAP VS STORE BGT FIX); the API runs 2 uvicorn workers, each caches the table's columns 5 minutes
  (`_vmeta`), so a page opened right after an approval can get the old column list. A reload a few minutes later (or the page's
  Refresh) shows them. Check: `/api/v1/mis/pln-x/pln-adp-live/meta` config.cols vs the grid's header.
