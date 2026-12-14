# DO PENDING dashboard - whole DO qty - 14-Dec-2026

DO qty / scanned qty in DO PENDING counted only the lines still pending: `PULSE.SP_REFRESH_DO_PEND` drops fully
picked lines (18-Nov rule). Example DO 8002844398: 8 lines, 52 qty; report showed 3 lines, 24.

`V_WM_DO_PEND_LINES_PT.sql` = `PULSE.V_WM_DO_PEND_LINES_P` + `TOTAL_DO_QTY` / `TOTAL_SCAN_QTY` for the whole DO,
from `PULSE.MSA_DO_SCAN_PENDING` (picking not started) or `PULSE.MSA_DO_PICK` (picking started); every DO is in one
of the two. The DO's lines not in the report are added to its first report line of the same SEG (a SEG with no
report line: the DO's first line), so rows add up to the whole DO (checked for all 10,720 DOs on 14-Dec).
The refresh procedures are unchanged.

## Dashboard settings (V2Pulse, saved on live - not files in this repo)
DO PENDING - dashboard `e02cf15b-756f-46e5-a4a8-452f976159ef`, dataset `wm_do_pend`:
- Source `V2RETAIL.PULSE.V_WM_DO_PEND_LINES_PT` (was `_P`).
- Measures `total_do_qty` "Whole DO qty", `total_scan_qty` "Whole DO scanned qty",
  `pend_pct_do` "Pending % (whole DO)" = pend_qty / total_do_qty.
- DO wise (`s5t1`): Lines, Whole DO qty, Whole DO scanned qty, Pending qty, Pending % (whole DO), Max age
  (DO qty / Scanned qty taken out); limit 100000.
- Pending % (whole DO) also in DO date wise (`s1t3`), Segment wise (`seg1`), Store wise (`s2t1`), SEG wise (`s3t0`);
  those keep their DO qty / Scanned qty (pending lines) columns (user, 14-Dec). The other tables keep Pending %.
