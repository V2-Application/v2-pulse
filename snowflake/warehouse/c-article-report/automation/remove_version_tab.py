"""C-ARTICLE REPORT: remove the 'Version wise' tab (p2) - user 19-11-2026."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_versiontab.json"), "w"), indent=1)
rep["definition"]["pages"] = [p for p in rep["definition"]["pages"] if p["id"] != "p2"]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
print([p["name"] for p in pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]["definition"]["pages"]])
