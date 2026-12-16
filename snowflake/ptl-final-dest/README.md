# PTL dashboard: Final destination (15-Dec-2026)

Dashboard f38db886 (DO vs Scanning - picking dashboard - PTL), page 2 "Bin wise".

`V_WM_PTL_WAVE_STATUS_DEST` = `V_WM_PTL_WAVE_STATUS` (unchanged) plus:

- `FINAL_DEST`: receiving store(s) of the bin + crate. BIN TO BIN uses
  ZGRT_BINPICK.RWERKS; otherwise ZWM_WAVE_ZONE_OD.DWERKS. Shows the first 3
  stores and "+N more" to keep the column narrow.
- `FINAL_DEST_ALL`: full store list. `FINAL_DEST_CNT`: number of stores.

V2Pulse dataset `wm_ptl_wave_status` now reads `_DEST`; the Bin wise table
shows "Final destination (first 3 stores)" and its row limit is 50000 (was
5000, so all pending bins show). Already applied on live.
