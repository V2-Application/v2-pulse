# GATE ENTRY GRC PENDING - excess qty / value fix (17-Dec-2026)

Dashboard WM_GE_GRC_PENDING_DASHBOARD and its day wise / GE-PO wise / article reports read
`PULSE.V_WM_GE_GRC_PENDING_DETAIL` (the _GE and _DATE views aggregate from it). Base table
GOLD.GE_GRC_PENDING is built by an external script (not changed here).

Issue: 33 gate entries whose PO is cancelled in SAP (all EKPO lines deletion-flagged, so the
table has no PO article line, ARTICLE null) kept their full gate entry invoice qty / value:
5,09,760 qty / Rs 12.43 cr shown vs 2,01,272 / Rs 4.40 cr real. Fix: `WHERE ARTICLE IS NOT NULL`.
PO pending qty / value unchanged. Applied on live 17-Dec (ownership kept with PROGRAMMER_DEV_ROLE).
Rollback: `V_WM_GE_GRC_PENDING_DETAIL_ROLLBACK.sql`.
