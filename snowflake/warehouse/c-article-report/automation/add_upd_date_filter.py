"""C-ARTICLE REPORT: discount update date / month slicers on every dashboard page (user 19-11-2026).
Patches the LIVE dataset + dashboard. Run with env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse

HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
NEW = [{"col": "UPDATED_ON_SORT", "key": "upd_date", "type": "text", "group": "C-article", "label": "Discount update date"},
       {"col": "UPDATED_MONTH", "key": "upd_month", "type": "text", "group": "C-article", "label": "Discount update month"}]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
code = rep["dataset"]
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == code)
have = {d["key"] for d in ds["dimensions"]}
ds["dimensions"] += [d for d in NEW if d["key"] not in have]
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{code}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_updfilter.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    sl = p.setdefault("slicers", [])
    keys = [s["dim"] for s in sl]
    pos = keys.index("stock_status") + 1 if "stock_status" in keys else len(sl)
    for k in ("upd_date", "upd_month"):
        if k not in keys:
            sl.insert(pos, {"dim": k})
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
for k in ("upd_date", "upd_month"):
    r = pulse.s.get(pulse.B + f"/api/v1/bi/datasets/{code}/values?dim={k}")
    print(k, r.status_code, r.text[:300])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": code, "dims": [], "measures": ["stock_qty", "stock_value"],
                 "filters": [{"dim": "upd_date", "op": "in", "values": ["2026-11-18"]}], "limit": 1})
print("filter test 18-11", r.status_code, r.text[:300])
print(pulse.call("GET", "/api/v1/admin/bi/mart").get("data") if False else "")
mart = pulse.s.get(pulse.B + "/api/v1/admin/bi/mart").json()
print("mart", json.dumps([m for m in (mart.get("data") or {}).get("datasets", mart.get("data") or []) if isinstance(m, dict) and m.get("code") == code], default=str)[:400])
