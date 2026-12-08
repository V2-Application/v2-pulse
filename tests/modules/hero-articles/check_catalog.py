"""Offline + live checks for the Hero Articles catalog, run against the staged V2Pulse code.
  1. every dataset passes bi._validate_dataset, every dashboard passes bi.validate_definition
  2. roles / nav / seed import cleanly and analytics.view reaches the intended roles
  3. (--live) the exact SQL the BI engine builds for every visual runs on Snowflake, at company scope and at
     one-store scope, with each page's default date preset applied the way the browser applies it."""
import sys, os, time, types, datetime as dt
sys.path.insert(0, os.environ["PYLIB"]); sys.path.insert(0, os.getcwd())
from pulse.modules import bi, hero_catalog as hc, bi_catalog
from pulse.iam import roles
from pulse.db import Scope

ok = True
for d in hc.DATASETS:
    body = bi.DatasetIn(name=d["name"], description=d["description"], source_object="%s.%s" % (hc.PULSE, d["view"]),
                        dimensions=d["dimensions"], measures=d["measures"], snapshot_dim=d.get("snapshot_dim"),
                        scope_column=d.get("scope"), refresh_note=d.get("refresh", ""), audience_roles=d["audience"],
                        cache_seconds=d["cache"])
    bi._validate_dataset(body)
    print("dataset ok:", d["code"], len(d["dimensions"]), "fields,", len(d["measures"]), "measures")
by_code = {d["code"]: d for d in hc.DATASETS}
for r in [x for x in hc.REPORTS if "--only" not in sys.argv or x["name"] == sys.argv[sys.argv.index("--only") + 1]]:
    bi.validate_definition(r["definition"], by_code[r["dataset"]])
    n = sum(len(p["visuals"]) for p in r["definition"]["pages"])
    unknown = set(r["audience"]) - set(roles.ROLES)
    assert not unknown, unknown
    print("report ok: %-45s %s pages, %2d visuals, id %s" % (r["name"], len(r["definition"]["pages"]), n, hc.report_id(r["name"])))
assert "analytics.view" in roles.ALL and "analytics.view" in roles.ROLES["PORTAL_ADMIN"][2]
have = sorted(c for c, (_, _, p) in roles.ROLES.items() if "analytics.view" in p)
print("analytics.view roles:", have)
assert set(have) - {"PORTAL_ADMIN"} == set(hc.ALL_HERO) | {"HR"}, set(have) ^ set(hc.ALL_HERO)
from pulse.modules import home
nav = [n for n in home.NAV if n[0] == "analytics"][0]
print("nav:", nav)
import pulse.seed  # noqa: F401
sql = bi_catalog.snowflake_sql()
assert "V_BI_HERO_POSITION" in sql and "V_BI_HERO_SALES" in sql
print("bi-sql generator includes analytics.views")
print("module_of(analytics.view) =", roles.module_of("analytics.view"))

if "--live" not in sys.argv:
    sys.exit(0)

sys.path.insert(0, r"C:\Users\nikhil.chhokra\snowflake-ops")
import sfconn
conn = sfconn.connect(warehouse="COMPUTE_WH", database="V2RETAIL", verbose=False)
cur = conn.cursor()
cur.execute("alter session set TIMEZONE = 'UTC'")


def run(d, q, scope, label):
    global ok
    ctx = types.SimpleNamespace(scope=scope, user_id=None)
    sql, binds, cols = bi.build_query(d, q, ctx)
    t0 = time.time()
    try:
        cur.execute(sql, binds)
        rows = cur.fetchall()
        secs = time.time() - t0
        first = rows[0] if rows else None
        print("  %-5.1fs %4d rows  %-44s %s" % (secs, len(rows), label[:44], "" if not first else str(first[:3])[:70]))
        if not rows:
            print("        ^ EMPTY")
        return secs
    except Exception as e:
        ok = False
        print("  ERROR %-44s %s\n%s" % (label, str(e)[:300], sql[:600]))
        return 0


today = dt.date(2026, 10, 16)
presets = {"mtd": (today.replace(day=1), today), "fytd": (dt.date(2026, 4, 1), today)}
store = Scope(all=False, sites=["HW57"])
total = 0
for r in [x for x in hc.REPORTS if "--only" not in sys.argv or x["name"] == sys.argv[sys.argv.index("--only") + 1]]:
    d = dict(by_code[r["dataset"]]); d["code"] = d["code"]; d["source_object"] = "%s.%s" % (hc.PULSE, d["view"])
    d["scope_column"] = d["scope"]
    print("==", r["name"])
    for p in r["definition"]["pages"]:
        extra = []
        for s in p.get("slicers") or []:
            if s.get("mode") == "range" and s.get("preset"):
                a, b = presets[s["preset"]]
                extra.append({"dim": s["dim"], "op": "between", "values": [a.isoformat(), b.isoformat()]})
        for v in p["visuals"]:
            q = bi.visual_query(d, v, (r["definition"].get("filters") or []) + extra)
            total += run(d, q, Scope(all=True), "%s / %s" % (p["name"], v["title"]))
        v = p["visuals"][-1]
        q = bi.visual_query(d, v, (r["definition"].get("filters") or []) + extra)
        total += run(d, q, store, "[store HW57] %s / %s" % (p["name"], v["title"]))
print("total warehouse seconds: %.0f" % total)
print("ALL OK" if ok else "FAILURES")
