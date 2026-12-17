"""STORE PRD-0005 dashboard, tab "0005 stock without HU": date wise + month wise filter on the date stock last moved
into 0005 (user 19-11-2026). View cols MOVED_IN_DATE_TXT / MOVED_IN_MONTH / MOVED_IN_FROM_SLOC (GOLD.STORE_0005_LAST_IN)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = "746b5d32-45a9-4f47-814b-cefd1d633fd7"
DIMS = [("MOVED_IN_MONTH", "in_month", "Moved into 0005 - month"), ("MOVED_IN_DATE_TXT", "in_date", "Moved into 0005 - date"),
        ("MOVED_IN_FROM_SLOC", "in_from", "Moved into 0005 from sloc")]
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
code = rep["dataset"]
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == code)
json.dump(ds, open(os.path.join(HERE, f"backup_dataset_{code}_before_movedin.json"), "w"), indent=1)
hk = {d["key"] for d in ds["dimensions"]}
ds["dimensions"] += [{"col": c, "key": k, "type": "text", "group": "Moved into 0005", "label": l} for c, k, l in DIMS if k not in hk]
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{code}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_before_movedin.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p10")
keys = [s["dim"] for s in p["slicers"]]
for i, k in enumerate(("in_month", "in_date")):
    if k not in keys:
        p["slicers"].insert(i, {"dim": k})
V = {v["id"]: v for v in p["visuals"]}
a = V["lnart"]
if "in_date" not in a["dims"]:
    a["dims"].insert(a["dims"].index("season") + 1, "in_date")
    a["dims"].insert(a["dims"].index("in_date") + 1, "in_from")
if "lnmonth" not in V:
    y = V["lnrev"]["y"] + V["lnrev"]["h"]
    for v in p["visuals"]:
        if v["y"] >= y:
            v["y"] += 5
    p["visuals"].insert(p["visuals"].index(V["lnrev"]) + 1,
        {"id": "lnmonth", "type": "table", "title": "Month wise - when the stock moved into 0005", "dims": ["in_month"],
         "measures": ["stores", "arts", "qty", "value"], "x": 0, "y": y, "w": 12, "h": 5, "limit": 50,
         "sort": {"by": "qty", "dir": "desc"}})
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
import time
for v in p["visuals"]:
    if v["type"] == "kpi":
        continue
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": code, "dims": v["dims"], "measures": v["measures"], "limit": 3,
                     "filters": p["filters"]})
    print(v["id"], r.status_code, (r.json()["data"]["rows"][:2] if r.status_code == 200 else r.text[:200]))
    time.sleep(1)
for k in ("in_month", "in_date"):
    r = pulse.s.get(pulse.B + f"/api/v1/bi/datasets/{code}/values?dim={k}")
    print(k, r.status_code, r.text[-200:])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": code, "dims": [], "measures": ["stores", "arts", "qty", "value"], "limit": 1,
                 "filters": p["filters"] + [{"dim": "in_date", "op": "in", "values": ["2026-11-18"]}]})
print("18-11", r.status_code, r.text[:300])
print([s["dim"] for s in p["slicers"]][:5])
