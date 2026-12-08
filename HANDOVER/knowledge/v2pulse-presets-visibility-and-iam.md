---
name: v2pulse-presets-visibility-and-iam
description: "Why \"presets not showing for another user\" happened (button hidden in folded Filters row), per-user state, IAM perms live in Postgres not roles.py, keep-scroll router"
metadata:
  type: project
  modified: 2026-11-13T05:34:15.952Z
---

12-Nov-2026 findings for the V2Pulse MIS explorers ([[v2pulse-mis-handover]]):
- The Presets button used to sit inside the Filters row (`.sx-frow`), which is folded for new users and hidden with the toolbar. Other users never saw it. It is now the toolbar's first button `.sx-prtb`, plus `.sx-prstrip` in the folded strip.
- Explorer state is in localStorage (`mis.<stateKey>`), so it is per browser. The `<stateKey>.who` key now resets the state when a different emp signs in on the same browser.
- Effective permissions come from Postgres `iam.role` (admin API `/api/v1/admin/users/{id}` shows `effective`). The ROLES dict in roles.py reaches the DB only via `sync_roles` in the HR sync, and customised roles keep their own permissions. Postgres is localhost-only on DataCenter, so check through the admin API from the logged-in Chrome.
- The access log is at `/api/v1/admin/logs/access?actor=EMP&path=my-views`. Opening the presets panel fires `/my-views` for every other explorer, so you can tell whether someone opened it.
- V00743 (YOGESH KUMAR) is PORTAL_ADMIN plus mis.admin, so their layout and config saves change things for everyone.
- core.js `MIS.go(samePath, true)` now keeps the window and grid scroll (snapScroll/holdScroll). Other `M.go` calls still scroll to the top.
- Another session (T&A work) edits stmj-explorer.js at the same time. Always patch the live file fresh, never a stale scratch copy.

**Why:** the user said "presets not showing for other user" twice. The cause was UI visibility, not permissions or data.
**How to apply:** for "X not showing for user Y" questions, check perms (admin API), then the server log, then UI visibility conditions before changing data.

13-Nov-2026: `PULSE.VW_ST_ART_COMBINED` (ST_ART_EXP a.* plus the XI_/XP_ side tables) breaks whenever an ST_ART_EXP rebuild changes its column count, with the error "declared 447 column(s), but view query produces 542". `SP_RECREATE_VW_ST_ART_COMBINED()` rebuilds it (COPY GRANTS). It is called by SP_REFRESH_ST_ART_X every hour and by `_add_combined` in mis_st_art_explorer.py (probe, then recreate, then fall back to the table). The sf_query MCP needs `allow_write:true` for DDL.

13-Nov-2026: sub-headings are stored as heading entries named "TOP / SUB" in layout.groups. The grid (tiersOf, 2 rows max) and the Excel export (mis_explorer_engine.py) already drew those. The editHeadings dialog now edits a tree (heading → own columns + subs), and applyGroups clusters every entry under the same top name.
