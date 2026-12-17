"""C-ARTICLE REPORT (user 01-12-2026: "add date also, not TD/7 day/MTD, only date, store and sale qty and value").
Sale(MRDC) tab p4 table tstore -> Sale Date x ST_CD x ST_NM with Sale-Q / Sale-V (view cols L30_QTY/L30_VALUE,
last 30 days). New measures day_sale_q / day_sale_v so the column headers read plain 'Sale-Q' / 'Sale-V'.
Run after add_store_sale_table.py. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_storedate.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
NEW = [{"key": "day_sale_q", "label": "Sale-Q", "agg": "sum", "col": "L30_QTY", "format": "num", "time_agg": "sum"},
       {"key": "day_sale_v", "label": "Sale-V", "agg": "sum", "col": "L30_VALUE", "format": "inr", "time_agg": "sum"}]
ds["measures"] = [m for m in ds["measures"] if m["key"] not in ("day_sale_q", "day_sale_v")] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_storedate.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p4")
v = next(v for v in p["visuals"] if v["id"] == "tstore")
v.update(title="Store wise sale - date wise (last 30 days)", dims=["l30_day", "plant_code", "plant_name"],
         measures=["day_sale_q", "day_sale_v"], limit=5000, sort={"by": "l30_day", "dir": "desc"}, w=7, h=12)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                 "limit": 5000, "sort": v["sort"]})
d = r.json()["data"]
print("query", r.status_code, len(d["rows"]), "truncated", d.get("truncated"), d["rows"][:4])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": ["l30_day", "plant_code"], "measures": ["day_sale_q"], "limit": 100000})
print("total store x date lines", len(r.json()["data"]["rows"]) if r.ok else r.text[:200])
