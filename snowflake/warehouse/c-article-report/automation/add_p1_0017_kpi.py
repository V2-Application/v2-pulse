"""C-ARTICLE REPORT (user 23-11-2026): Plant wise tab (p1) KPI tile 'TTL-0017-STK-Q' (measure stk_0017).
Top row re-flowed: Plants w2, TTL qty w3, TTL value w3, 0017 w2, Last refreshed w2. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_p1_0017kpi.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p1")
p["visuals"] = [v for v in p["visuals"] if v["id"] != "sk5"]
i = next(i for i, v in enumerate(p["visuals"]) if v["id"] == "sk4") + 1
p["visuals"].insert(i, {"id": "sk5", "type": "kpi", "title": "TTL-0017-STK-Q", "dims": [], "measures": ["stk_0017"],
                        "x": 8, "y": 0, "w": 2, "h": 3})
X = {"sk2": (0, 2), "sk3": (2, 3), "sk4": (5, 3), "sk5": (8, 2), "lastref_p1": (10, 2)}
for v in p["visuals"]:
    if v["id"] in X:
        v["x"], v["w"] = X[v["id"]]
        print(v["id"], v.get("title"), v["x"], v["w"])
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": ["stk_0017", "stock_qty"], "limit": 1},
                 timeout=180).json()["data"]
print([c["label"] for c in d["columns"]], d["rows"])
