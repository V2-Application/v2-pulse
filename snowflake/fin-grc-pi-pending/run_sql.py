"""Run a ;;-separated Snowflake script as DHYANU_SVC / PROGRAMMER_DEV_ROLE (key file via sf_admin.py; no password here).
Usage: python run_sql.py fin_grc_pi_pending.sql [--call]   (--call also runs GOLD.SP_REFRESH_FIN_GRC_PI_PENDING())"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.environ.get("SF_ADMIN_DIR",
                r"C:\Users\Administrator\Desktop\New folder\POS_SYNC_POSTING\VM_RUNNING_CODE\MIS_GAP_REPORTS\deploy"))
from sf_admin import connect  # noqa: E402

conn = connect("DHYANU_SVC", "PROGRAMMER_DEV_ROLE")
cur = conn.cursor()
cur.execute("use secondary roles none")
cur.execute("use warehouse COMPUTE_WH")
body = open(sys.argv[1], encoding="utf-8").read()
for stmt in [s.strip() for s in body.split(";;")]:
    if not stmt or all(l.strip().startswith("--") or not l.strip() for l in stmt.splitlines()):
        continue
    first = next(l for l in stmt.splitlines() if l.strip() and not l.strip().startswith("--"))
    cur.execute(stmt)
    print("OK", first[:90])
if "--call" in sys.argv:
    cur.execute("call V2RETAIL.GOLD.SP_REFRESH_FIN_GRC_PI_PENDING()")
    print("CALL", cur.fetchone()[0])
