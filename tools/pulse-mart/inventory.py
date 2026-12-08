import json, sys
sys.path.insert(0, r"C:/Users/nikhil.chhokra/Projects/pulse-mart/live")
from pulse.modules import bi_catalog as cat, hero_catalog as h
seen = {}
for d in cat.DATASETS + h.DATASETS:
    seen[d["code"]] = d
out = []
for code, d in seen.items():
    cols = {x["col"] for x in d["dimensions"]} | {x["col"] for x in d["measures"] if x.get("col")}
    if d.get("scope"): cols.add(d["scope"])
    out.append(dict(code=code, view=d.get("view"), snap=d.get("snapshot_dim"), scope=d.get("scope"),
                    refresh=d.get("refresh", ""), ncols=len(cols), cols=sorted(cols),
                    snap_col=next((x["col"] for x in d["dimensions"] if x["key"] == d.get("snapshot_dim")), None)))
json.dump(out, open(r"C:/Users/nikhil.chhokra/Projects/pulse-mart/inventory.json", "w"), indent=1)
for o in out: print(o["code"], o["view"], o["snap_col"], o["scope"], o["ncols"], "|", o["refresh"][:70])
print(len(out))
