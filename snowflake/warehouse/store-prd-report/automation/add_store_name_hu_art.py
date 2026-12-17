"""Add dim store_name to dataset wm_store_prd_0005 and put it after store_code in HU x Article (p4/a1). Run with env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__))
DS, DID = "wm_store_prd_0005", "746b5d32-45a9-4f47-814b-cefd1d633fd7"
lst = pulse.call("GET", "/api/v1/admin/bi/datasets")
ds = next(d for d in (lst.get("data") or lst) if d["code"] == DS)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
if not any(d["key"] == "store_name" for d in ds["dimensions"]):
    i = next(i for i, d in enumerate(ds["dimensions"]) if d["key"] == "store")
    ds["dimensions"].insert(i + 1, {"col": "STORE_NAME", "key": "store_name", "type": "text", "group": "Store",
                                    "label": "Store name"})
    print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:300])
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_before_store_name.json"), "w"), indent=1)
v = next(v for p in rep["definition"]["pages"] if p["id"] == "p4" for v in p["visuals"] if v["id"] == "a1")
if "store_name" not in v["dims"]:
    v["dims"].insert(v["dims"].index("store_code") + 1, "store_name")
q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": 3}
if v.get("sort"):
    q["sort"] = v["sort"]
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print("query", r.status_code, r.text[:400])
if r.status_code != 200:
    sys.exit("query failed; dashboard NOT changed")
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body)
print("a1 dims:", v["dims"])
