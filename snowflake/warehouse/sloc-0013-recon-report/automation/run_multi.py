"""Run a SQL file statement by statement (statements end with ';' at end of line; no ';' at line end inside literals)."""
import re
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

sf = h.SF()
sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE"); sf.cur.execute("USE SECONDARY ROLES ALL"); sf.cur.execute("USE WAREHOUSE COMPUTE_WH")
sql = open(sys.argv[1], encoding="utf-8").read()
for st in re.split(sys.argv[2] if len(sys.argv) > 2 else r";\s*\n", sql):
    body = "\n".join(l for l in st.splitlines() if not l.strip().startswith("--")).strip()
    if body:
        sf.cur.execute(st)
        print(sf.cur.fetchall()[:3])
