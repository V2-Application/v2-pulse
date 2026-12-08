---
name: v2pulse-mis-responsive
description: "12-Nov-2026 MIS workspace responsive design - html.mis-phone/mis-tablet classes, compact Calibri 8pt on small screens (user rule), bottom sheets, iPhone safe areas"
metadata:
  type: project
  modified: 2026-11-12T05:53:43.454Z
---

Built 12-Nov-2026 (backup _pulsebak\20261112-112216-responsive). core.js devClass(): html.mis-phone (<=640px) / html.mis-tablet (641-1024) / none = desktop (unchanged); MIS.isPhone(); drawer backdrop .side-bg. mis.css "RESPONSIVE" section + explorer CSS rules (stmj-explorer.js after the th.c.over rule) keyed on those classes.

User rules: compact screens = **Calibri 8 pt, compact** ("why compact - to see more content"); do not enlarge fonts/touch targets. Consider iPhone and MacBook. Neat, not messy.

Design: phone/tablet bars (.sx-tb/.sx-frow/.sx-pathrow/.sx-crumb/.sx-path) one line, swipe sideways, right-edge fade mask; tiles = swipe strip on phone (scroll-padding fixes snap); phone: only FIRST frozen column pinned (td.frz~td.frz static), Format button (.sx-fmtbtn) + sxf-bar hidden, .pop = bottom sheet (dim via body:has(>.pop)), modal = bottom sheet, assistant button round + hidden while a sheet is open. iPhone: viewport-fit=cover + env(safe-area-*), maximum-scale=1 (no zoom on input focus), text-size-adjust, .side 100dvh; landscape phone (tablet class, height<=500) compact masthead. Mac: font stack falls back to -apple-system.
Google Fonts (Carlito) is BLOCKED from the site/network - do not add external font links; self-host under /mis/static if a real Calibri twin is ever needed.
Testing trick: Chrome window resize via the extension works sometimes (got 400px); iframes blocked by X-Frame-Options.
Related: [[v2pulse-rows-radio-font-group]] [[v2pulse-mis-handover]]
- 12-Nov later: "+" in the heading icon bar (colMenu): Add a column after this (picker of catalogue cols not shown, month families excluded), New heading over this column, Move under heading / Take out (tap alternative to drag - phones cannot drag). forAll() = admin w/o preset -> PUT config cols+layout; others -> st.pcols (PCOLS_ON now = pcols set, no preset needed; Reset to standard layout clears it). UNIFORM BARS block at the END of the explorer CSS array (body.sx-page prefix): 8pt, 24px controls, no .sx-gm box, drill path + toolbar one line with fade. User called the mixed sizes "messy" - keep every new control 8pt/24px.
- Sidebar (main V2Pulse app): pulse/modules/home.py NAV group "MIS" = only ("mis","MIS workspace","/mis") since 12-Nov; needs update.bat.
- 12-Nov calc cols: engine _calc_sql/_calc_terms (BODMAS recursive descent, {ID} refs must be in selected keys, a/b -> NULLIF, invalid calc silently skipped) in _rows_sql (outer SELECT *, calc) + nodes (g0 -> g); requests carry calcs [{id, expr}] (client CQ(), realKey for M1/M2); config.calcs (ConfigReq.calcs, _clean_calcs) = admin defs; st.calcs = own (PRESET_KEYS). Ids C_* (calc), B_* (blank, export kind "b"). Needs update.bat (server). Backup _pulsebak\20261112-121639-calccols.
- 12-Nov fx: inline formula edit in the calc heading (.sx-fxl line, [label] syntax, fxParse/fxText, '[' suggestions); Excel functions in engine _CALC_FN (IF IFERROR AND OR NOT ROUND ROUNDUP ROUNDDOWN INT ABS SQRT POWER MOD MIN MAX SUM AVERAGE, ^ %, comparisons; typed num/bool) mirrored by client calcCheck/CALC_FN. Backup _pulsebak\20261112-124322-xlfuncs. Needs update.bat.
