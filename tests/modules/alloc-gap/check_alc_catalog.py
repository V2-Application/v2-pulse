"""Validate the allocation gap catalog with the BI engine's own checks, then (--live) run the exact SQL of every
visual on Snowflake at company scope and at one-store scope."""
import sys, os, time, types, datetime as dt
sys.path.insert(0, os.environ["PYLIB"]); sys.path.insert(0, os.getcwd())
from pulse.modules import bi, hero_catalog as hc, alc_gap_catalog as ac, analytics  # noqa: F401
from pulse.iam import roles
from pulse.db import Scope
ok = True
for d in ac.DATASETS:
    bi._validate_dataset(bi.DatasetIn(name=d["name"], description=d["description"], source_object="%s.%s" % (hc.PULSE, d["view"]),
        dimensions=d["dimensions"], measures=d["measures"], snapshot_dim=d.get("snapshot_dim"), scope_column=d.get("scope"),
        refresh_note=d.get("refresh", ""), audience_roles=d["audience"], cache_seconds=d["cache"]))
    print("dataset ok:", d["code"], len(d["dimensions"]), "fields,", len(d["measures"]), "measures")
assert all(d in hc.DATASETS for d in ac.DATASETS) and all(r in hc.REPORTS for r in ac.REPORTS)
by_code = {d["code"]: d for d in ac.DATASETS}
ids = set()
for r in ac.REPORTS:
    bi.validate_definition(r["definition"], by_code[r["dataset"]])
    assert not set(r["audience"]) - set(roles.ROLES)
    ids.add(hc.rid(r))
print("reports ok:", len(ac.REPORTS), "unique ids:", len(ids))
import pulse.seed  # noqa: F401
if "--live" not in sys.argv:
    sys.exit(0)
sys.path.insert(0, r"C:\Users\nikhil.chhokra\snowflake-ops")
import sfconn
cur = sfconn.connect(warehouse="COMPUTE_WH", database="V2RETAIL", verbose=False).cursor()
cur.execute("alter session set TIMEZONE = 'UTC'")
today = dt.date(2026, 10, 16)
presets = {"mtd": (today.replace(day=1), today)}
store = Scope(all=False, sites=["HD22"])
total = 0
def run(d, q, scope, label):
    global ok
    sql, binds, cols = bi.build_query(d, q, types.SimpleNamespace(scope=scope, user_id=None))
    t0 = time.time()
    try:
        cur.execute(sql, binds); rows = cur.fetchall(); s = time.time() - t0
        print("  %-5.1fs %4d rows  %-50s %s" % (s, len(rows), label[:50], str(rows[0][:4])[:80] if rows else "EMPTY"))
        return s
    except Exception as e:
        ok = False; print("  ERROR %s %s\n%s" % (label, str(e)[:300], sql[:800])); return 0
for r in ac.REPORTS:
    d = dict(by_code[r["dataset"]]); d["source_object"] = "%s.%s" % (hc.PULSE, d["view"]); d["scope_column"] = d["scope"]
    print("==", r["name"])
    for p in r["definition"]["pages"]:
        extra = [{"dim": s["dim"], "op": "between", "values": [x.isoformat() for x in presets[s["preset"]]]}
                 for s in p.get("slicers") or [] if s.get("mode") == "range" and s.get("preset")]
        for v in p["visuals"]:
            total += run(d, bi.visual_query(d, v, (r["definition"].get("filters") or []) + extra), Scope(all=True),
                         "%s / %s" % (p["name"], v["title"]))
        if d["scope"]:
            v = p["visuals"][-1]
            total += run(d, bi.visual_query(d, v, (r["definition"].get("filters") or []) + extra), store,
                         "[store HD22] %s / %s" % (p["name"], v["title"]))
print("total warehouse seconds: %.0f" % total)
print("ALL OK" if ok else "FAILURES")
