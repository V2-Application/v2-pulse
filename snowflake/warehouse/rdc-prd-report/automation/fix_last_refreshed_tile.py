"""RDC PRD dashboard: 'Last refreshed' tiles were KPI cards (cannot render text) -> one-row table tiles. Re-runnable. Env PE/PP."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
S, B = pulse.s, pulse.B
DASH = "31231ff6-59d7-42e9-91e8-1a3dc7a01da3"
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open(f"backup_dash_{DASH}_lastref_20261110.json", "w"), indent=1, default=str)
n = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        if v["measures"] == ["refreshed_at"] and not v["dims"]:
            v.update({"type": "table", "limit": 1, "totals": False}); n += 1
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
body["definition"] = rep["definition"]
r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body)
print("tiles changed", n, "dashboard", r.status_code, r.text[:100])
q = S.post(B + "/api/v1/bi/query", json={"dataset": "wm_rdc_prd", "dims": [], "measures": ["refreshed_at"], "limit": 1})
print(q.status_code, q.json()["data"]["rows"] if q.ok else q.text[:300])
