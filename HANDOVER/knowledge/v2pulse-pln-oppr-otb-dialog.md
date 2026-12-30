---
name: v2pulse-pln-oppr-otb-dialog
description: "Planning > PR-PO buttons > SEG OP PR (pln-oppr-seg): a click on OTB / an option count opens the options behind it, as DFS OPTION PRPO > SUMMARY does, from the newest session in AKS_GOLD.OPT_PRPO_SESSION (30-Dec-2026)"
metadata:
  type: project
  modified: 2026-12-30
---

30-Dec-2026 (user: click OTB in V2Pulse, get the options dialog DFS shows, always from the latest DFS session). Built and checked locally;
see "Checked" for what was not.

**Data (read only, DFS-owned, nothing created):** `V2RETAIL.AKS_GOLD.OPT_PRPO_SESSION` - one row KIND = 'MAIN' per session (JSON: name,
takenAt, auto) and one or more KIND = 'MAJ' rows per maj-cat (MJ; a long JSON is cut into PARTs, join in PART order).
`rows[i] = [[RNG_SEG, TTL_OPT, OPT, MONTH_ID, PUR, LM_OTB, REV_PUR, TAGGED, N_GEN, OTB, STATUS, N_AVAIL], [[level, GEN-CLR, PO month, qty], ...]]`.
The positions are DFS's (planning-service optPrPo.js, db-scripts/633); VW_OPT_PRPO_SUMMARY_SEG reads the same ones, so if DFS changes
the order the view and this dialog change together.
- "Latest" = the newest SESSION_ID with a MAIN row = the newest Execute in DFS, saved or not - the view's own rule. Saved-only would be a
  business decision and needs the DFS view changed too.
- Access: the view and the table are both granted to DATA_PLATFORM_ADMIN (PULSE_SVC holds it), not to PULSE_SVC_ROLE.

**App:**
- Server: mis_pln_explorers.py, `GET /api/v1/mis/pln-x/pln-oppr-seg/otb-opts?maj=&seg=&month=MAY-2027&kind=all|tobe|tagged|untagged` (mis.view).
  Not cached: 0.3-3 s a click.
- Page: stmj-explorer.js PLN block, OPPR_* / opprOpts. OTB = every option; OPT TO BE TAG / NO OF OPT TAGGED / UNTAGGED = the options they count.
- Shared cell code: P.cellLink got two opt-ins - `any[<column>]` (a link at 0 and below too) and `can(row)` (only rows it says yes to).
  Without them (DC reports) a link still needs a count above 0.
- Links only on rows with MAJ_CAT + RNG_SEG + MONTH_YEAR: not on TOTAL / SUB TOTAL, nor on rows grouped by fewer levels. Detail view only, not Tree.
- The dialog is always on the newest session; the grid follows within about 5 minutes of an Execute (_vmeta). In between the two can differ:
  the dialog's footer names its session and execution time, the grid's is the "Plan as of" tile.
- The CSV writes PO MONTH as "Feb-2027": Excel reads "Feb-27" as 27 February.

**TRAP - version stamp:** a change in pages/*.js needs `PAGES_V` in core.js bumped (it versions the page scripts) AND `core.js?v=` in index.html
(it versions core.js). index.html alone leaves browsers on the old page script.

**Checked:** tests/modules/pln-oppr-otb/check_otb_opts.py (needs env.bat): each dialog adds up to its own row of the summary view, incl. a 0 and
a negative OTB and the 246-option LS_NAIL_PAINT. In the browser with the real page files, explorer routes and Snowflake data but a test
harness in place of the sign-in; not on the full app nor on DataCenter.

**Not built:** the stores of an option (DFS: click on an OPT number), the GEN CLR count pop-ups, the MAJ_CAT OP PR button (no RNG_SEG on its rows).
