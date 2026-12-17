"""Remove the 'Last refreshed' table visual (id lastref_<page>) from every Warehouse (wm_*) dashboard page
and move the visuals below it back up. Backs up each definition to backup_dash_<id>.json first.
The LAST_REFRESHED column stays in the PULSE views, datasets and masters.
Usage: set PE / PP, then python remove_last_refreshed_visuals.py [--dry]"""
import json
import os
import sys

from pulse import call

DRY = "--dry" in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__))

reps = call("GET", "/api/v1/bi/reports?scope=all")["data"]
for meta in reps:
    if not str(meta.get("dataset", "")).startswith("wm_"):
        continue
    d = call("GET", f"/api/v1/bi/reports/{meta['id']}")["data"]
    original = json.dumps(d)
    changed = []
    for p in d["definition"]["pages"]:
        lr = [v for v in p["visuals"] if v["id"].startswith("lastref") or v.get("title", "").lower() == "last refreshed"]
        for v in lr:
            p["visuals"].remove(v)
            for o in p["visuals"]:          # visuals below the removed one move up by its height
                if o["y"] >= v["y"] + v["h"]:
                    o["y"] -= v["h"]
            changed.append(p["name"])
    if not changed:
        print(f"-- {d['name']}: nothing to remove")
        continue
    open(os.path.join(HERE, f"backup_dash_{d['id']}.json"), "w", encoding="utf-8").write(original)
    print(f"{'DRY ' if DRY else ''}{d['name']}: removing from pages {changed}")
    if not DRY:
        body = {k: d[k] for k in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles", "definition")}
        res = call("PUT", f"/api/v1/bi/reports/{d['id']}", body)
        print("   ", res)
