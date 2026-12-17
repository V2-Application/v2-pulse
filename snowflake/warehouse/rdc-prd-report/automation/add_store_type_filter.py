"""Add STORE TYPE (ST_TYP: STORE/DC/HUB) and STORE CATEGORY (OLD_NEW: OLD/NEW/UPC/CLOSED) slicers
to the RDC PRD dashboard (dataset wm_rdc_prd), next to the existing Store Status slicer.
Run: PE=<emp> PP=<pwd> python add_store_type_filter.py   (re-runnable)"""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse

DS, DASH = "wm_rdc_prd", "31231ff6-59d7-42e9-91e8-1a3dc7a01da3"
NEW_DIMS = [
    {"col": "STORE_TYPE", "key": "store_type", "type": "text", "label": "Store Type"},
    {"col": "STORE_CATEGORY", "key": "store_category", "type": "text", "label": "Store Category (Old/New/UPC)"},
]
S, B = pulse.s, pulse.B

# 1. dataset dims
ds = next(d for d in S.get(B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
have = {d["key"] for d in ds["dimensions"]}
grp = next((d.get("group") for d in ds["dimensions"] if d["key"] == "store_status"), "Store")
for d in NEW_DIMS:
    if d["key"] not in have:
        ds["dimensions"].append({**d, "group": grp})
body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
r = S.put(B + f"/api/v1/admin/bi/datasets/{DS}", json=body)
print("dataset", r.status_code, r.text[:150])
r.raise_for_status()

# 2. slicers on every page, right after store_status
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open(f"backup_dash_{DASH}_storetype.json", "w"), indent=1, default=str)
for p in rep["definition"]["pages"]:
    sl = p.setdefault("slicers", [])
    dims = [s["dim"] for s in sl]
    at = dims.index("store_status") + 1 if "store_status" in dims else len(sl)
    for d in reversed(NEW_DIMS):
        if d["key"] not in dims:
            sl.insert(at, {"dim": d["key"]})
    print(p["name"], [s["dim"] for s in sl])
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
body["definition"] = rep["definition"]
r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body)
print("dashboard", r.status_code, r.text[:150])
r.raise_for_status()

# 3. verify
for k in ("store_type", "store_category", "store_status"):
    q = S.post(B + "/api/v1/bi/query", json={"dataset": DS, "dims": [k], "measures": [ds["measures"][0]["key"]], "limit": 24})
    print(k, q.status_code, q.json()["data"]["rows"] if q.status_code == 200 else q.text[:200])
