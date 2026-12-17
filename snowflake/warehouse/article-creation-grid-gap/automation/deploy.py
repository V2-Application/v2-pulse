"""Deploy ARTICLE CREATION vs GRID objects as PROGRAMMER_DEV_ROLE.
Usage: python deploy.py file1.sql [file2.sql ...]   (statements split on ';' at line end)"""
import os
import re
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sf = h.SF()
sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
sf.cur.execute("USE SECONDARY ROLES ALL")
for fn in sys.argv[1:]:
    text = open(os.path.join(HERE, fn), encoding="utf-8").read()
    text = "\n".join(l for l in text.splitlines() if not l.startswith("--"))
    for stmt in [s.strip() for s in re.split(r";\s*\n", text) if s.strip()]:
        print(stmt.splitlines()[0][:100], flush=True)
        sf.cur.execute(stmt.rstrip(";"))
        print("  ok", sf.cur.fetchone(), flush=True)
