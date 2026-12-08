# -*- coding: utf-8 -*-
"""Checks for the Carry Bag Consumption pack (pulse/modules/carry_bag.py), run from the repo root.
  1. the dataset passes bi._validate_dataset and the dashboard passes bi.validate_definition; audience roles exist
  2. (--live) the exact SQL the BI engine builds for every visual runs on Snowflake, at company scope and at one-store
     scope, over FY26-27 to date; prints rows and seconds, and fails on any error.
Usage:  python tests/modules/carry-bag/check_carry_bag.py [--live]"""
import os
import sys
import time
import types

sys.path.insert(0, os.getcwd())
from pulse.modules import bi, carry_bag as cb  # noqa: E402
from pulse.iam import roles  # noqa: E402
from pulse.db import Scope  # noqa: E402

d0 = cb.DATASETS[0]
body = bi.DatasetIn(name=d0["name"], description=d0["description"], source_object="%s.%s" % (cb.PULSE, d0["view"]),
                    dimensions=d0["dimensions"], measures=d0["measures"], snapshot_dim=d0.get("snapshot_dim"),
                    scope_column=d0.get("scope"), refresh_note=d0.get("refresh", ""), audience_roles=d0["audience"],
                    cache_seconds=d0["cache"])
bi._validate_dataset(body)
print("dataset ok:", d0["code"], len(d0["dimensions"]), "fields,", len(d0["measures"]), "measures")
r0 = cb.REPORTS[0]
bi.validate_definition(r0["definition"], d0)
assert not set(r0["audience"]) - set(roles.ROLES), set(r0["audience"]) - set(roles.ROLES)
print("report ok:", r0["name"], len(r0["definition"]["pages"]), "pages,", sum(len(p["visuals"]) for p in r0["definition"]["pages"]), "visuals")

if "--live" not in sys.argv:
    sys.exit(0)

sys.path.insert(0, r"C:\Users\nikhil.chhokra\snowflake-ops")
import sfconn  # noqa: E402
conn = sfconn.connect(warehouse="SHARED_XS_WH", database="V2RETAIL", verbose=False)
cur = conn.cursor()
cur.execute("alter session set TIMEZONE = 'UTC'")
ok = True
d = dict(d0, source_object="%s.%s" % (cb.PULSE, d0["view"]), scope_column=d0["scope"])
fy = [{"dim": "date", "op": "between", "values": ["2026-04-01", "2026-12-03"]}]
for scope, tag in ((Scope(all=True, sites=[]), "company"), (Scope(all=False, sites=["HB09"]), "HB09")):
    print("== scope", tag)
    for p in r0["definition"]["pages"]:
        for v in p["visuals"]:
            q = bi.visual_query(d, v, fy)
            sql, binds, cols = bi.build_query(d, q, types.SimpleNamespace(scope=scope, user_id=None))
            t0 = time.time()
            try:
                cur.execute(sql, binds)
                rows = cur.fetchall()
                print("  %-5.1fs %5d rows  %s/%s %-50s %s" % (time.time() - t0, len(rows), p["id"], v["id"], v["title"][:50],
                                                          "" if not rows else str(rows[0][:4])[:80]))
                if not rows:
                    print("        ^ EMPTY")
            except Exception as e:  # noqa: BLE001
                ok = False
                print("  ERROR %s/%s %s\n%s\n%s" % (p["id"], v["id"], v["title"], str(e)[:300], sql[:800]))
conn.close()
print("ALL OK" if ok else "FAILURES")
sys.exit(0 if ok else 1)
