# Hourly Scanning Dashboard - DC fallback from delivery (17-Dec-2026)

Dashboard "Hourly Scanning Dashboard" (dataset scm_hourly_scanning) reads PULSE.SCM_HOURLY_SCANNING,
rebuilt from `PULSE.V_SCM_HOURLY_SCANNING` by SP_REFRESH_SCM_HOURLY_SCANNING.

Issue: DO 8003743345 (15-Dec, numeric HHT login '4', 5,980 pcs) was not in ZWM_PICKING_PEN_PRD_RFC
and a numeric login has no DC card prefix, so its scans landed in DC 'UNKNOWN' (DH24 short vs SAP).
Fix: DC falls back to the delivery plant (max LIPS.WERKS per VBELN) after the picking-pending map and
the card prefix, so only former UNKNOWN rows move (all deliveries since Nov map; UNKNOWN now 0).
Applied on live 17-Dec and table refreshed. Rollback: `V_SCM_HOURLY_SCANNING_ROLLBACK.sql`.
