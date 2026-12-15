---
name: v2pulse-inst-fix-gap
description: "INSTALLED FIXTURE VS BGT FIX GAP REPORT (/inst-fix-gap): the gap Excel's 3 sheets as they are, on the L-ART Tagging Report page, from a JSON snapshot"
metadata:
  type: project
  modified: 2026-12-15
---

15-Dec-2026, V64150: "I need this report (INSTALED FIXTURE VS BGT FIX GAP REPORT.xlsx) as the L-ART TAGGING format structure, nothing
else, only format and structure", in Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT, Detailed · Gap section.
(A first try put L-ART tagging DATA in the Excel's layout - wrong way round; removed before commit.)

- Page `/inst-fix-gap` = the L-ART page (pulse/instfix/index.html, /sop-checklist/app.js); API `/api/v1/inst-fix-gap`;
  `pulse/modules/instfix.py` (FilePack: a sopchk.Pack reading a JSON file instead of Snowflake), spec `instfix_spec.json`.
- Tabs = the Excel's sheets, its columns in order, plus S.NO first and the GRAND TOTAL as the TOTAL row on top (L-ART layout):
  DIVISION SUMMARY, STORE SUMMARY (one liner), STORE-DIV DETAIL (detailed, each store's "<name> - TOTAL" row kept, with the
  store code so store filters / scope keep it). Gondola numbers 1 decimal (Excel #,##0.0, spec "dp").
- Data = the workbook's values (Excel's cached results): `python tools/load_instfix_xlsx.py [path]` -> `pulse/modules/instfix_data.json`,
  commit + deploy. Its sources (Sheet1 FRESH DISP FIX, Sheet2 FIX BGT-NEW) are not in the file nor in Snowflake, so no live feed.
- One menu entry (`instfix-div`); sheet spec "mkind": "detail" puts it in the Detailed · Gap matrix column (new Pack option).
- The Excel itself: installed total is 2,56,585.7 on Division Summary / Store-Div Detail but 2,21,033.7 on Store Summary - shown as is.
- Seeded from sopchk.seed at app start (writes the menu entry to the DB env points at; local env.bat = LIVE).
