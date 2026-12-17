"""C-ARTICLE REPORT (user 01-12-2026: "store wise sale qty and value, along with filter").
Sale(MRDC) tab (?page=2, id p4): new table 'Store wise sale' (id tstore, ST_CD / ST_NM x TD / L-7D / L-30D / MTD
Sale-Q + Sale-V + MTD-DISC-V), placed right after the period table; + slicer 'Sale Date(L30D)' (l30_day) on p4.
Patches the LIVE dashboard. Re-runnable. Needs env PE / PP (Pulse login, never stored)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
MEAS = ["td_qty", "td_value", "l7_qty", "l7_value", "l30_qty", "l30_value", "mtd_qty", "mtd_value", "mtd_disc"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_storesale.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p4")
p["visuals"] = [v for v in p["visuals"] if v["id"] != "tstore"]
i = next(n for n, v in enumerate(p["visuals"]) if v["id"] == "tper")
y = p["visuals"][i]["y"] + 1
for o in p["visuals"]:
    if o["y"] >= y:
        o["y"] += 1
p["visuals"].insert(i + 1, {"id": "tstore", "type": "table", "title": "Store wise sale", "x": 0, "y": y, "w": 12,
                            "h": 10, "dims": ["plant_code", "plant_name"], "measures": MEAS, "limit": 1000,
                            "sort": {"by": "mtd_qty", "dir": "desc"}})
if not any(s["dim"] == "l30_day" for s in p["slicers"]):
    p["slicers"].insert(0, {"dim": "l30_day"})
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": ["plant_code", "plant_name"],
                 "measures": MEAS, "limit": 5, "sort": {"by": "mtd_qty", "dir": "desc"}})
print("query", r.status_code, r.text[:1500])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": [], "measures": MEAS})
print("total", r.status_code, r.text[:800])
