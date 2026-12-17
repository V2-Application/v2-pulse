"""STORE PRD-0005 dashboard: Season wise summary on the Summary tab + season slicer (user 19-11-2026). Season = SSN (article master)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = "746b5d32-45a9-4f47-814b-cefd1d633fd7"
DIM = {"col": "SSN", "key": "season", "type": "text", "group": "Article", "label": "Season"}
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
code = rep["dataset"]
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == code)
if "season" not in {d["key"] for d in ds["dimensions"]}:
    ds["dimensions"].append(DIM)
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{code}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_season.json"), "w"), indent=1)
p = rep["definition"]["pages"][0]
print("page filters", p.get("filters"))
hier = next(v for v in p["visuals"] if v["title"] == "Hierarchy")
H = 5
VIS = {"id": "sseason", "type": "table", "title": "Season wise summary", "dims": ["season"],
       "measures": ["stores", "hus", "arts", "qty", "value", "max_age"], "x": 0, "w": 12, "h": H, "limit": 50,
       "sort": {"by": "qty", "dir": "desc"}}
for k in ("filters",):
    if hier.get(k):
        VIS[k] = hier[k]
if not any(v["id"] == "sseason" for v in p["visuals"]):
    top = hier["y"]
    VIS["y"] = top
    for v in p["visuals"]:
        if v["y"] >= top:
            v["y"] += H
    p["visuals"].insert(p["visuals"].index(hier), VIS)
for pg in rep["definition"]["pages"]:
    sl = pg.setdefault("slicers", [])
    keys = [s["dim"] for s in sl]
    if "maj_cat" in keys and "season" not in keys:
        sl.insert(keys.index("maj_cat") + 1, {"dim": "season"})
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
q = {"dataset": code, "dims": ["season"], "measures": VIS["measures"], "limit": 50, "sort": VIS["sort"]}
if p.get("filters"):
    q["filters"] = p["filters"]
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print(r.status_code, r.text[:900])
