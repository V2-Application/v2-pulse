---
name: v2pulse-mis-excel-grouping
description: 6-Nov-2026 Excel column grouping (outline) + heading tiers + MR-ST-ART template look in the MIS explorers; template analysis facts
metadata:
  type: project
---

User shared C:\Users\NIKHIL VIG\Downloads\HJPR-MR-ST-ART-REPORT-2026-04-09.xlsb ("excel grouping feature", "notice formatting deeply"); sheet 01-ST-ART = template only (rows 1-6, 172 cols A..FP). Template facts: row 3 = source-field mapping row (DRAG = derived), row 4 block / single heading (merged 4:6), row 5 sub-block, row 6 third tier; freeze A7; ONE column outline level (detail cols level 1, key cols level 0, summary right); no conditional formats; headings Calibri 8 black centred wrapped thin borders; theme = Office 2007 (accent5 4BACC6) -> main heading fill DBEEF4, highlights FFC000 orange (CLR, NAT-H/V, L/MIX, KUDDI, AUTO ART, 1-GND, MSA), 2DEFB3 mint (L-ART STATUS), FFFF00 yellow (aging, ACH%, 0.5-wide spacer columns between blocks), E6B9B8 rose (CO DISC%/C-ART/TY-LY), D2DBE5 grey-blue (AVG FIXT/AREA). Analysis copies in scratchpad xlgroup (mini.xlsx = template sheet only), scripts xlscripts/dump.py, styles.py.
Built (scratchpad grp, deploy_grp.sh, also carries sidebar change): config.layout.outline {col:1} (engine _clean_layout keeps it; heading names up to 90 chars); page: Format bar Group/Ungroup + right-click + Shift+Alt+→/←; outline bar row above headings with line + [−]/[+] over the column after a run and [1][2] level buttons; folded state per viewer st.ocl; heading tiers "BLOCK / SUB-BLOCK" (buildHead rewrite, merges same text across adjacent headings, fixHeadTops cumulative); yellow 4px block separator (sx-blk); headings DBEEF4 centred; Excel downloads: template heading format, tier rows merged, column level/hidden/width, collapsed mark after folded group, freeze below headings. 1.5px black grid kept (user's 4-Nov choice). Tested jsdom t6.js + export t_xl2.py.
Not done yet: mapping the template's 172 columns onto ST-ARTICLE config (many template cols are derived/DRAG with no source data).
Related: [[v2pulse-mis-excel-formatting]] [[v2pulse-st-article-explorer]]
