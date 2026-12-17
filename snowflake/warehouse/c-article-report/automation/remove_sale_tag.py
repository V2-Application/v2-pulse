# SUPERSEDED 19-11-2026 by add_sale_tab.py (user: remove sale from tabs 1-3, one separate Sale tab). Do NOT re-run.
"""C-ARTICLE REPORT: drop the before/after C-tag field from slicers and day-wise tables (user 19-11-2026)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_saletag.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    p["slicers"] = [s for s in p.get("slicers", []) if s["dim"] != "sale_tag"]
    for v in p["visuals"]:
        v["dims"] = [d for d in v["dims"] if d != "sale_tag"]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": ["sale_day"], "measures": ["sold_arts", "sale_qty", "sale_value", "sale_disc"],
                 "limit": 3, "sort": {"by": "sale_day", "dir": "desc"}})
print(r.status_code, json.dumps(r.json()["data"]["rows"]))
print([ (p["id"], [s["dim"] for s in p["slicers"]][:3]) for p in rep["definition"]["pages"]])
