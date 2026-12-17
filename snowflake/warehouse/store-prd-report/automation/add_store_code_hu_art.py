"""Add Store code as first column of the HU x Article table (page p4, visual a1) on the live STORE PRD-0005 dashboard.
Patches the live definition (keeps lastref tiles etc.); backup written first. Run with env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__))
DID = "746b5d32-45a9-4f47-814b-cefd1d633fd7"
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_before_store_code.json"), "w"), indent=1)
v = next(v for p in rep["definition"]["pages"] if p["id"] == "p4" for v in p["visuals"] if v["id"] == "a1")
if "store_code" not in v["dims"]:
    v["dims"].insert(0, "store_code")
print("a1 dims:", v["dims"])
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body)
q = {"dataset": rep["dataset"], "dims": v["dims"], "measures": v["measures"], "limit": 3}
if v.get("sort"):
    q["sort"] = v["sort"]
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print("query", r.status_code, r.text[:600])
