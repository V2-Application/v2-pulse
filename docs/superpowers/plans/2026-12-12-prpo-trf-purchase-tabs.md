# PR-PO | TRF IN | PURCHASE buttons Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On the PR vs PO vs GRC vs OTB · MAJ-CAT report, add PR-PO | TRF IN | PURCHASE buttons and a MAJ_CAT click that opens TRF IN filtered to that maj-cat and delivery month.

**Architecture:** The three buttons switch between three Planning explorer reports on `/mis/pln-explorer` (`pln-var-po-pr-po-mj`, existing `pln-trf-in`, new `pln-trf-req-out`). The new report reads a new Snowflake view `PULSE.V_PLN_TRF_REQ_OUT` over DFS's `AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE`. The click-through ports the allocation block's `xj` pre-filter to the Planning block and adds `xm` (month picker M1 = CM+n).

**Tech Stack:** Python 3.11 / FastAPI (`pulse/modules/mis_pln_explorers.py`), plain JS (`pulse/mis_ui/pages/stmj-explorer.js`, no build), Snowflake SQL.

**Spec:** `docs/superpowers/specs/2026-12-12-prpo-trf-purchase-tabs-design.md`

## Global Constraints

- Branch: new branch `feat/prpo-trf-purchase-tabs` off the current HEAD; never commit `env.bat` or `keys\`.
- The local app reads LIVE production Postgres and Snowflake. The only production write in this plan is `CREATE VIEW V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT` (Task 1) - ask the user before running it. No nav/menu SQL, no `update.bat`, no worker.
- Quantities in `VW_MTF_TRF_REQ_VS_OUT_LIVE` are already pieces (checked: JB_SHIRT_FS 202705 = 16663.8 in it, in `V_PLN_TRF_IN` and in `V_PLN_PP`) - no `* 1000`.
- Report code `pln-trf-req-out`, title `TRF IN REQ vs TRF OUT · RDC-MJ`, view key `trf-req-out`.
- Button labels exactly `PR-PO`, `TRF IN`, `PURCHASE`; PR-PO is the report that opens by default (the menu link).
- `pln-trf-in` opened from the Planning menu (no `from=prpo` in the address) must look and behave exactly as today, with its own saved state.
- BAND -> month: `CM` -> 0, `CM+n` -> n; the month picker value is `"r:<n>"`.
- Comments follow the file's style: date + the user's words in quotes where it is a user request.

## Review Focus

1. A maj-cat with `&`, spaces or `/` (e.g. `L_H_HOT_PANT`, any `A&B` name) must survive the URL round trip - build the address with `URL.searchParams`, never string concatenation. (Task 3 check: `xj` with `"A&B C/D"`.)
2. TRF IN opened by the click must not overwrite the menu TRF IN's saved filters/columns - separate state key `.prpo`. (Task 3 check.)
3. Browser Back from TRF IN must return to PR-PO with its filters intact (the jump uses `location.href`, not `replace`). (Task 4 check.)
4. Inside the V2Pulse frame (`embed=1`) every button and jump keeps `embed=1`. (Task 3/4 checks.)
5. A PR-PO row with no BAND on it (MAJ_CAT level in Tree, or Detail grouped without BAND) opens TRF IN on CM, not on a stale remembered month - `xm` absent means set `mA` to `"r:0"`. (Task 4 check.)

---

### Task 1: Snowflake view `PULSE.V_PLN_TRF_REQ_OUT`

**Files:**
- Create: `deploy/pln_trf_req_out.sql`
- Create: `tests/modules/pln-prpo-tabs/check_trf_req_out_view.py`

**Interfaces:**
- Produces: view `V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT` with columns `MONTH_ID` (yyyymm number), `MONTH_YEAR`, `RDC_CD`, `RDC_NM`, `SEG`, `DIV`, `SUB_DIV`, `MAJ_CAT`, `SSN`, `STORES`, `TRF_IN_REQ_Q`, `CM_TRF_OUT_Q`, `REQ_VS_OUT_DIFF`.

- [ ] **Step 1: Write the check script** (runs with the envbat loader: `venv\Scripts\python.exe <scratchpad>\envbat.py env.bat venv\Scripts\python.exe tests\modules\pln-prpo-tabs\check_trf_req_out_view.py`). It connects with `pulse.data.snowflake.connect("mis")` and asserts:
  - every column above exists in `INFORMATION_SCHEMA.COLUMNS` for `PULSE.V_PLN_TRF_REQ_OUT`;
  - `COUNT(*)`, `SUM(TRF_IN_REQ_Q)`, `SUM(CM_TRF_OUT_Q)` equal the same on `AKS_GOLD.VW_MTF_TRF_REQ_VS_OUT_LIVE` (the join must not drop or duplicate rows);
  - `COUNT_IF(SEG IS NULL)` is printed (not asserted - maj-cats missing in the product master).
- [ ] **Step 2: Run it** - Expected: FAIL, view does not exist.
- [ ] **Step 3: Write `deploy/pln_trf_req_out.sql`** in the style of `deploy/pln_var_po_pr_po_mj.sql` (header comment with date + user's words, `COMMENT=`, the two GRANTs). Body: the `pm` CTE copied from `V_PLN_PP` (`SLV_DIM_PRODUCT`, `QUALIFY ROW_NUMBER() OVER (PARTITION BY MAJ_CAT ORDER BY 1) = 1`), `LEFT JOIN` on MAJ_CAT so no row is dropped.
- [ ] **Step 4: Ask the user** "Create view V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT in production Snowflake?" then run the file with the `mis` profile connection (statement by statement).
- [ ] **Step 5: Run the check** - Expected: all asserts pass.
- [ ] **Step 6: Commit** `deploy/pln_trf_req_out.sql`, the check script - "PURCHASE tab source: PULSE.V_PLN_TRF_REQ_OUT over DFS VW_MTF_TRF_REQ_VS_OUT_LIVE".

### Task 2: Backend report `pln-trf-req-out`

**Files:**
- Modify: `pulse/modules/mis_pln_explorers.py` (new block after the `var-po-pr-po-mj` block, before `EXPLORERS = ...` ~line 1912)
- Create: `tests/modules/pln-prpo-tabs/check_reports.py`

**Interfaces:**
- Consumes: Task 1 view.
- Produces: `VIEWS["trf-req-out"]`, `REPORTS["pln-trf-req-out"]`, route `/api/v1/mis/pln-x/pln-trf-req-out/*`, and `page_spec()["pln-trf-req-out"]` (Task 3 pastes it into JS).

- [ ] **Step 1: Write `check_reports.py`** asserting (offline, no DB):
  - `"pln-trf-req-out" in REPORTS and "pln-trf-req-out" in EXPLORERS`;
  - `REPORTS["pln-trf-req-out"][4] == ["RDC", "SEG", "DIV", "SUB_DIV", "MAJ_CAT", "SSN"]` and `[5] == ["TRF_IN_REQ", "CM_TRF_OUT", "REQ_OUT_DIFF", "STORES"]`;
  - for every code in `("pln-var-po-pr-po-mj", "pln-trf-in", "pln-trf-req-out")`, the JS `RPT` literal in `stmj-explorer.js` (parse the `var RPT = {...};` line of the PLN block with `json.loads`) has an entry equal to `page_spec()[code]` (fails until Task 3);
  - with `--live`: `SELECT <every measure source column>, <every level column> FROM V2RETAIL.PULSE.V_PLN_TRF_REQ_OUT LIMIT 1` runs.
- [ ] **Step 2: Run** - Expected: FAIL, `pln-trf-req-out` not in REPORTS.
- [ ] **Step 3: Add the block**: `VIEWS["trf-req-out"] = dict(view=f"{SCH}.V_PLN_TRF_REQ_OUT", month=True, asof=None, grain=["RDC_CD", "MAJ_CAT", "SSN"], stores=False, src=..., note=..., meas=[S("TRF_IN_REQ", "TRF IN REQ-Q", "TRF_IN_REQ_Q"), S("CM_TRF_OUT", "CM TRF-OUT-Q", "CM_TRF_OUT_Q"), S("REQ_OUT_DIFF", "REQ vs OUT DIFF-Q", "REQ_VS_OUT_DIFF"), S("STORES", "STORES", "STORES", "d", flow=False)], tile=("TRF_IN_REQ", "TRF IN REQ (all months)"))`, RDC level via `extra=[("RDC", "RDC", "RDC_CD", "RDC_NM")]` if `stores=False` drops it (follow how `VIEWS["pp"]` gets its RDC level - copy that). `REPORTS["pln-trf-req-out"] = ("trf-req-out", "TRF IN REQ vs TRF OUT · RDC-MJ", "report_detail", "detail", [...levels], [...measures])`. If `month=True` with `asof=None` breaks `meta`, use `asof=None` -> add `CURRENT_TIMESTAMP() AS AS_OF` to the view in Task 1's file instead and set `asof="AS_OF"`.
- [ ] **Step 4: Run offline + `--live`** - Expected: all pass except the JS-literal assert (Task 3).
- [ ] **Step 5: Commit** "pln-trf-req-out: TRF IN REQ vs TRF OUT · RDC-MJ planning report".

### Task 3: Buttons, `from=prpo` state, `xj`/`xm` pre-filter (JS)

**Files:**
- Modify: `pulse/mis_ui/pages/stmj-explorer.js` - shared tab strip (~2925-2935), PLN block `RPT` literal (7545), PLN `stateKey` (~7584), new handler before `register("pln-explorer", P)` (~7714)

**Interfaces:**
- Consumes: `page_spec()["pln-trf-req-out"]` (Task 2).
- Produces (PLN block): `fromPrpo(): boolean` (`M.qs("from") === "prpo"`); `PRPO = ["pln-var-po-pr-po-mj", "pln-trf-in", "pln-trf-req-out"]`; `prpoHref(code, extra?: {xj?: object, xm?: number}): string`; tab objects may carry `href` (shared strip uses `M.go(t.href)` when present, else today's `?tab=`).

- [ ] **Step 1:** Add the `pln-trf-req-out` entry to `RPT` exactly as `json.dumps(page_spec()["pln-trf-req-out"], ensure_ascii=True)` gives it (`·` escaped like the others). Run `check_reports.py` - Expected: PASS.
- [ ] **Step 2: Shared strip** - in the tab `click` handler, `if (t.href) M.go(t.href); else <today's ?tab= code>`. STK PLAN tabs have no `href`, so they are unchanged.
- [ ] **Step 3: PLN tabs** - `P.tabs` getter: returns `function () { return [{k:"pln-var-po-pr-po-mj", t:"PR-PO"}, {k:"pln-trf-in", t:"TRF IN"}, {k:"pln-trf-req-out", t:"PURCHASE"}].map(add href = prpoHref(k)) }` when `rk()` is `pln-var-po-pr-po-mj` or `pln-trf-req-out`, or `pln-trf-in` with `fromPrpo()`; otherwise `undefined`. `P.tabKey = rk`. `prpoHref` builds with `new URL("/mis/pln-explorer", location.origin)`, sets `rpt`, `from=prpo`, keeps `embed=1` if present, and sets `xj` (JSON) / `xm` when given.
- [ ] **Step 4: State key** - append `(rk() === "pln-trf-in" && fromPrpo() ? ".prpo" : "")` to the PLN `stateKey` getter.
- [ ] **Step 5: `xj` / `xm` handler** - port the ALC IIFE (7439-7451) for PLN, placed before `register`: reads `xj` (object of level -> value) and `xm`; does nothing without `xj`; writes into `M.store` under `P.stateKey`: `filters = {<k>: [String(v)]}`, `fopen = true`, `view = "detail"`, `page = 1`, `mA = "r:" + n` where `n = /^\d{1,2}$/.test(xm) ? Number(xm) : 0`; then strips `xj`/`xm` from the address (keep `rpt`, `from`, `embed`). Confirm by reading `register()` (453-522) that PLN state is read from `M.store.get(P.stateKey)` after this runs.
- [ ] **Step 6: Check in the browser** (user signed in, local server restarted):
  - `/mis/pln-explorer?rpt=pln-var-po-pr-po-mj` shows the 3 buttons, PR-PO on; PURCHASE opens the new report with data; TRF IN opens TRF IN with the strip.
  - `/mis/pln-explorer?rpt=pln-trf-in` (menu) shows no strip and its old saved layout.
  - `/mis/pln-explorer?rpt=pln-trf-in&from=prpo&xj={"MAJ_CAT":"A%26B C/D"}&xm=2` opens with Maj-cat filter `A&B C/D` (0 rows is fine) and M1 = CM+2; the address afterwards has no `xj`/`xm`.
  - with `&embed=1` added, clicking each button keeps `embed=1`.
- [ ] **Step 7: Commit** "PR-PO report: PR-PO | TRF IN | PURCHASE buttons".

### Task 4: MAJ_CAT click-through (JS)

**Files:**
- Modify: `pulse/mis_ui/pages/stmj-explorer.js` - tree row context menu (~5001-5005, shared), PLN block (after Task 3's handler)

**Interfaces:**
- Consumes: `prpoHref(code, {xj, xm})`, `fromPrpo()` (Task 3).
- Produces: PLN `P.jump = {of(col, d), label(j), go(j)}` (same shape the Detail cell wiring at 4569-4573 already calls); shared hook `P.nodeMenu(n): Array<menuItem>` appended to the tree row menu; PLN `bandNo(band: string): number|null`.

- [ ] **Step 1: `bandNo`** - `"CM"` -> 0, `/^CM\+(\d{1,2})$/` -> n, anything else -> null.
- [ ] **Step 2: Detail** - PLN `P.jump.of(col, d)`: only when `rk() === "pln-var-po-pr-po-mj"` and `col === "MAJ_CAT"` and `d.MAJ_CAT` non-empty; returns `{mc: d.MAJ_CAT, n: bandNo(d.BAND)}`. `label(j)` = `"TRF IN for " + j.mc + (j.n != null ? " · " + (j.n ? "CM+" + j.n : "CM") : "")`. `go(j)` = `location.href = prpoHref("pln-trf-in", {xj: {MAJ_CAT: j.mc}, xm: j.n})`. First confirm what `m.src` and the keys of `r.d` are for the MAJ_CAT column in PLN Detail (log once in the browser); adapt `col`/`d` keys to that, not to the guess.
- [ ] **Step 3: Tree** - shared menu: `.concat(P.nodeMenu ? (P.nodeMenu(n) || []) : [])`. PLN `P.nodeMenu(n)`: on `pln-var-po-pr-po-mj`, build `{level: value}` from `n.path` plus `n`; if it has `MAJ_CAT`, return one item `{label: "Open " + P.jump.label(j), icon: "search", fn: () => P.jump.go(j)}` with `j = {mc, n: bandNo(BAND)}`; else `[]`.
- [ ] **Step 4: Check in the browser:**
  - Detail, grouped by the default path: MAJ_CAT cell shows the link style; clicking a CM+3 row opens TRF IN filtered to that maj-cat with M1 = CM+3 and the button strip; Back returns to PR-PO with its filters.
  - Tree: right-click a MAJ_CAT node -> "Open TRF IN for <mc>" -> TRF IN on CM; right-click a BAND node under it -> month = that band.
  - SEG / DIV / SUB-DIV nodes have no such item; other planning reports' cells are not links.
  - `pln-trf-in` from the menu is still unchanged.
- [ ] **Step 5: Commit** "PR-PO: click a MAJ_CAT -> TRF IN for that maj-cat and delivery month".

### Task 5: Whole-branch check

- [ ] Run both check scripts (offline + `--live`); `node --check pulse/mis_ui/pages/stmj-explorer.js`; `python -m py_compile pulse/modules/mis_pln_explorers.py`.
- [ ] Re-run the STK PLAN explorer tabs once (shared strip change) - tabs still switch.
- [ ] Report to the user: what changed, the one production write (view), and that deploy (share sync, `update.bat` for the `.py`) is theirs.
