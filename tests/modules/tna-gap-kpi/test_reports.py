import sys, importlib.util
sys.path.insert(0, r"C:\Users\nikhil.chhokra\snowflake-ops")
import sfconn
spec = importlib.util.spec_from_file_location("bm", "bm_reports.py"); bm = importlib.util.module_from_spec(spec); spec.loader.exec_module(bm)
rs = [r for r in bm.REPORTS if r["code"].startswith("tna-gap")]
conn = sfconn.connect(warehouse="COMPUTE_WH", database="V2RETAIL"); cur = conn.cursor()
for r in rs:
    cur.execute(bm.view_sql(r)); cur.execute("grant select on view %s.%s to role PULSE_SVC_ROLE" % (bm.PULSE, r["view"]))
    for label, vals in (("no filter", {}), ("gap=Gate entry", {"gap": "Gate entry, GRC pending > 2 days"})):
        p = {k: vals.get(k) for k in r["params"]}
        if label != "no filter" and "gap" not in r["params"]: continue
        cur.execute(r["sql"], p)
        rows = cur.fetchall(); cols = [d[0] for d in cur.description]
        print("%-20s %-15s rows=%d cols=%d" % (r["code"], label, len(rows), len(cols)))
        if rows: print("   ", dict(zip(cols[:8], rows[0][:8])))
