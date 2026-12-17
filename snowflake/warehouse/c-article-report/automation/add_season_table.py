"""C-ARTICLE REPORT dashboard: season wise TTL qty + value table on the Plant wise tab, season slicer on all tabs (user 19-11-2026)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
H = 5
VIS = {"id": "sseason", "type": "table", "title": "Season wise TTL Qty & Value", "dims": ["season"],
       "measures": ["lines", "active", "stock_qty", "stock_value", "stock_mrp"], "x": 0, "y": 3, "w": 12, "h": H,
       "limit": 50, "sort": {"by": "stock_qty", "dir": "desc"}}
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_season.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    sl = p.setdefault("slicers", [])
    if "season" not in [s["dim"] for s in sl]:
        sl.append({"dim": "season"})
    if p["id"] == "p1" and not any(v["id"] == VIS["id"] for v in p["visuals"]):
        top = max(v["y"] + v["h"] for v in p["visuals"] if v["type"] == "kpi" or v["id"].startswith("lastref"))
        VIS["y"] = top
        for v in p["visuals"]:
            if v["y"] >= top:
                v["y"] += H
        p["visuals"].insert(next(i for i, v in enumerate(p["visuals"]) if v["type"] != "kpi"), VIS)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": ["season"], "measures": VIS["measures"],
                 "limit": 50, "sort": VIS["sort"]})
print(r.status_code, r.text[:900])
