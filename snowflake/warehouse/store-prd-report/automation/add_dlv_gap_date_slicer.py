"""STORE PRD-0005 dashboard p11 (Delivery gap): add delivery creation date slicer (user 10-12-2026).
Dim g_dlv_date = EVENT_DATE_TXT (LIKP.ERDAT, YYYY-MM-DD) - already in dataset wm_store_prd_0005. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = "746b5d32-45a9-4f47-814b-cefd1d633fd7"
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_before_dlvgap_date.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p11")
dims = [s["dim"] for s in p["slicers"]]
if "g_dlv_date" not in dims:
    i = dims.index("g_dlv_month") + 1 if "g_dlv_month" in dims else len(dims)
    p["slicers"].insert(i, {"dim": "g_dlv_date"})
print("p11 slicers:", [s["dim"] for s in p["slicers"]])
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.get(pulse.B + f"/api/v1/bi/datasets/{rep['dataset']}/values?dim=g_dlv_date")
print("values", r.status_code, r.text[:300])
q = {"dataset": rep["dataset"], "dims": ["g_dlv_date"], "measures": ["g_dlv", "g_qty"], "limit": 5,
     "filters": p["filters"], "sort": {"by": "g_dlv_date", "dir": "desc"}}
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q, timeout=300)
print("query", r.status_code, (r.json().get("data") or {}).get("rows"))
