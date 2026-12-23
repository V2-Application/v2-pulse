"""Refresh only the two live-SAP lookups behind GOLD.V_RDC_BULK_BIN_MVMT (no Excel):
GOLD.BULK_BIN_SAP_EXREF (external box label -> SAP HU, cumulative) and GOLD.BULK_BIN_SAP_VIA_HUB (hub -> store leg).
Runs daily before Snowflake task GOLD.TASK_RDC_BULK_BIN_DAILY materialises GOLD.RDC_BULK_BIN_MVMT for V2Pulse."""
import time

import build_bulk_bin_report as b

if __name__ == "__main__":
    t0 = time.time()
    conn = b.connect()
    conn.cursor().execute(f"USE ROLE {b.GOLD_ROLE}")
    b.load_ext_map(conn)
    b.load_via_hub(conn)
    conn.close()
    print(f"bulk bin SAP lookups refreshed in {time.time()-t0:.0f}s", flush=True)
