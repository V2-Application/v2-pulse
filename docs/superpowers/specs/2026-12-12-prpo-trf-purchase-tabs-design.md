# PR-PO report: PR-PO | TRF IN | PURCHASE buttons + MAJ_CAT click to TRF IN

Date: 12-Dec-2026 · Report: `pln-var-po-pr-po-mj` (B&M > OTB > PR vs PO vs GRC vs OTB · MAJ-CAT (DEL MONTH))

## Intent

When reading PR vs PO vs GRC vs OTB for a maj-cat and delivery month, the user wants the matching DFS plan numbers one
click away: the store transfer-in requirement (TRF IN REQ, from the live Transfer In plan) and, on the purchase side,
transfer-in requirement vs transfer-out (the DFS view `AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE`, made 12-Dec-2026 in DFS script 624).

## What the user asked for (their words, settled)

- Three buttons on the report page: **PR-PO** (default, today's report), **TRF IN**, **PURCHASE**.
- **TRF IN** shows TRF IN REQ from the live Transfer In plan; clicking rows drills like the other explorers.
- **PURCHASE** shows TRF IN REQ vs TRF OUT (`VW_MTF_TRF_REQ_VS_OUT_LIVE`).
- In PR-PO, clicking a **MAJ_CAT** opens **TRF IN filtered to that MAJ_CAT**, and **to the delivery month** of the row clicked.
- Approach: option 1 - the buttons switch between explorer reports on the same page (picked 12-Dec-2026).

## Goals / non-goals / anti-goals

- Goal: one page, three views, consistent explorer behaviour (filters, presets, export, columns all keep working).
- Non-goal: a combined side-by-side grid (option 2, rejected); CLR-level data (DFS has no TRF IN REQ at CLR).
- Anti-goal: changing what the existing TRF IN / purchase plan reports show for people who open them from the menu.

## Approaches considered

1. **Buttons switch between explorer reports (picked).** TRF IN = existing `pln-trf-in`; PURCHASE = one new planning
   report over the new DFS view; MAJ_CAT click = a cross-report jump with filters. Reuses everything the page already has.
2. Combined grid per MAJ_CAT x month (rejected): grains differ (PR-PO has no store / RDC), new kind of page, more work.

## Design

### Buttons (front end, `pulse/mis_ui/pages/stmj-explorer.js`, PLN block)
- A tab strip like STK PLAN's (`P.tabs` / `P.tabKey`) above the toolbar on the three reports `pln-var-po-pr-po-mj`,
  `pln-trf-in` (only when reached from the strip or a jump, see below) and the new `pln-trf-req-out`.
- Each button opens `/mis/pln-explorer?rpt=<code>`; each report keeps its own saved state (filters, columns).
- *My call:* on `pln-trf-in` the strip shows only when the address carries `from=prpo` (the buttons and the jump add it),
  so people opening TRF IN from the Planning menu see the page unchanged.

### MAJ_CAT click (PR-PO -> TRF IN)
- Port the ALC block's `xj` pre-filter (JS 7439-7451) to the PLN block: `?xj={"MAJ_CAT":"<v>"}` writes
  `filters.MAJ_CAT=[v]` into the report's stored state, then strips the param.
- New `xm=<n>` param: sets the month picker M1 to `r:<n>` (CM+n), from the row's `BAND` (CM = 0, CM+n = n).
- Detail view: the MAJ_CAT cell is a link (the `P.jump` pattern). Tree view: the right-click menu gets
  "Open TRF IN for this MAJ_CAT". Month comes from the row's BAND / DEL_MONTH when that level is on the row or its
  path; otherwise no month is passed and TRF IN opens on CM.
- *My call:* PR-PO rows at levels above MAJ_CAT (SEG / DIV / SUB-DIV) do not link.

### TRF IN view
- Existing report `pln-trf-in` (`PULSE.V_PLN_TRF_IN` over `AKS_GOLD.VW_MTF_IN_PLAN_LIVE`). TRF IN REQ is its
  `TRF_IN_Q` measure (`TRF_IN_STK_Q`), already in the default columns. No backend change.
- *My call:* the heading stays "TRF-IN-Q" (the label is shared by every report on the `trf` view: stock plan, carry forward, excess); say if you want it renamed
  "TRF IN REQ" everywhere.

### PURCHASE view (new report `pln-trf-req-out`)
- Snowflake: `V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT` over `AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE`, adding SEG / DIV / SUB_DIV
  from the maj-cat master the same way `V_PLN_PP` does; grants as in `deploy/pln_var_po_pr_po_mj.sql`.
  Script: `deploy/pln_trf_req_out.sql` (+ `.bat`), run by hand like the PR-PO one.
- Backend: `VIEWS["trf-req-out"]` with `month=True` (MONTH_ID yyyymm -> month columns, M1/M2 picker, as TRF IN),
  measures TRF IN REQ-Q, CM TRF OUT-Q, REQ vs OUT DIFF, STORES; `REPORTS["pln-trf-req-out"]` titled
  "TRF IN REQ vs TRF OUT · RDC-MJ", levels RDC > SEG > DIV > SUB_DIV > MAJ_CAT > SSN, detail mode. Matching JS `RPT` entry.
- *My call:* no menu entry of its own - it is reached through the PURCHASE button (no change to the live menu).

## Constraints

- Live data: the page reads production Postgres and Snowflake; nothing here writes to either except the one new view.
- Python 3.11 on the server; front end is plain JS in `stmj-explorer.js` (no build step).
- Deploy follows the README routine (share sync, `pulse_deploy.sh`, `update.bat`), done by the user.

## Left to the builder

- Exact join for SEG / DIV / SUB_DIV in the new view (copy `V_PLN_PP`).
- Tab strip styling (reuse the STK PLAN strip as is).
