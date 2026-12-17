"""C-ARTICLE REPORT (user 20-11-2026): Sale tab (?page=2) 'Day wise sale - last 7 days' - minimize column width.
The table was full width (w=12) with only 4 columns, so each column stretched. Make the card narrow (w=5).
Re-runnable. Needs env PE / PP (Pulse login, never stored)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
W = 5
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_dayw.json"), "w"), indent=1)
hit = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        if v.get("title", "").lower().startswith("day wise sale"):
            print(p["id"], p["name"], v["id"], "x/w", v["x"], v["w"], "->", 0, W)
            v["x"], v["w"] = 0, W
            hit += 1
assert hit, "day wise visual not found"
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
chk = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
print([(v["id"], v["x"], v["w"]) for p in chk["definition"]["pages"] for v in p["visuals"] if v.get("title", "").lower().startswith("day wise sale")])
