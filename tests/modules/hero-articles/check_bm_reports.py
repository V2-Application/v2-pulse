"""Run every B&M table report's query exactly as the V2Pulse gateway would: params bound by gateway.bind_params,
{scope} replaced by gateway.scope_sql, at company scope and at one-store scope, against Snowflake."""
import os, sys, time
sys.path.insert(0, os.environ["PYLIB"]); sys.path.insert(0, os.getcwd())
sys.stdout.reconfigure(encoding="utf-8")
from pulse.data import gateway
from pulse.db import Scope
from pulse.modules import bm_reports as b
sys.path.insert(0, r"C:\Users\nikhil.chhokra\snowflake-ops")
import sfconn

conn = sfconn.connect(warehouse="COMPUTE_WH", database="V2RETAIL", verbose=False)
cur = conn.cursor()
ok = True
CASES = {"bm-art-colour-stock": [{"major_category": "M_JEANS"}], "srm-routing-summary": [{}], "srm-ppt-routing-pending": [{}, {"division": "MENS"}], "srm-asn-ready": [{}, {"division": "MENS"}], "srm-fabric-routing-pending": [{}, {"division": "MENS"}], "srm-grc-pend-po-wise": [{}, {"division": "MENS"}]}
ONLY = [a for a in sys.argv[1:]]
for r in [x for x in b.REPORTS if not ONLY or any(x["code"].startswith(o) for o in ONLY)]:
    for scope, label in ((Scope(all=True), "company"), (Scope(all=False, sites=["HJ08"]), "store HJ08")):
        for given in CASES.get(r["code"], [{}, {"zone": "Z5", "division": "MENS"}]):
            bound = gateway.bind_params(r["params"], given)
            pred, sb = gateway.scope_sql(r["scope"], scope)
            sql = r["sql"].replace("{scope}", pred)
            t0 = time.time()
            try:
                cur.execute(sql, {**bound, **sb})
                rows = cur.fetchmany(100000)
                cols = [d[0].lower() for d in cur.description]
                print("%-22s %-11s %-34s %6.1fs %6d rows  %s" % (r["code"], label, str(given)[:34], time.time() - t0, len(rows),
                                                              (dict(zip(cols[:4], rows[0][:4])) if rows else "-")))
            except Exception as e:
                ok = False
                print("ERROR", r["code"], label, given, str(e)[:300])
print("ALL OK" if ok else "FAILURES")
