"""C-ARTICLE REPORT (user 23-11-2026): Plant wise C-articles (p1/s4) -> dims Plant code + Plant name in separate
columns; Plant type & Zone removed. Adds dataset dim plant_name (col PLANT_NAME). Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
if not any(d["key"] == "plant_name" for d in ds["dimensions"]):
    i = next(i for i, d in enumerate(ds["dimensions"]) if d["key"] == "plant_code") + 1
    ds["dimensions"].insert(i, {"col": "PLANT_NAME", "key": "plant_name", "type": "text", "group": "Plant", "label": "Plant name"})
    print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_plantcdnm.json"), "w"), indent=1)
v = next(v for p in rep["definition"]["pages"] if p["id"] == "p1" for v in p["visuals"] if v["id"] == "s4")
v["dims"] = ["plant_code", "plant_name"]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                                                     "limit": 6, "sort": v.get("sort")}, timeout=180)
d = r.json()["data"]
print(r.status_code, [c["label"] for c in d["columns"]][:5])
for row in d["rows"]:
    print("  ", row[:5])
