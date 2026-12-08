"""Pre-check before switching V2Pulse to SHARED_XS_WH: the warehouse must exist and BOTH V2Pulse roles
(PULSE_SVC_ROLE via the 'pulse' profile, PULSE_MIS_ROLE via 'mis') must be able to see and use it.
SHOW WAREHOUSES lists only warehouses the role holds a privilege on, and needs no running warehouse.
Exit 0 = OK to switch. Exit 1 = do NOT switch (nothing has been changed)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # the v2pulse folder, so "pulse" imports
from pulse.data import snowflake as sf

ok = True
for profile in ("pulse", "mis"):
    try:
        conn = sf.connect(profile, {"job": "shared_wh_preflight"}, warehouse="SHARED_XS_WH")
        try:
            cur = conn.cursor()
            cur.execute("show warehouses like 'SHARED_XS_WH'")
            n = len(cur.fetchall())
        finally:
            conn.close()
        print("%-5s profile: SHARED_XS_WH %s" % (profile, "visible - OK" if n == 1 else "NOT visible (missing, or no USAGE grant)"))
        ok = ok and n == 1
    except Exception as e:  # noqa: BLE001
        print("%-5s profile: check failed: %s" % (profile, str(e)[:200]))
        ok = False
print("PRE-CHECK PASSED" if ok else "PRE-CHECK FAILED - run 01_create_shared_wh.sql first; nothing was changed")
sys.exit(0 if ok else 1)
