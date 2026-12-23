"""C-ARTICLE REPORT (user 23-11-2026): Sale tab (?page=2, id p4) - add TTL stock Qty and Value KPIs.
Places them in the growth KPI row (y=2, x=6/9, w=3) and moves the 'Sale period' table (tper) down next to the
day-wise table (y=5, x=5, w=7). Patches the LIVE definition. Re-runnable. Needs env PE / PP (never stored)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_salestock.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p4")
vs = [v for v in p["visuals"] if v["id"] not in ("tsk0", "tsk1")]
gy = next(v["y"] for v in vs if v["id"] == "tg0")
gh = next(v["h"] for v in vs if v["id"] == "tg0")
for v in vs:
    if v["id"] == "tper":
        v.update(x=5, y=gy + gh + 1, w=7)
vs[next(i for i, v in enumerate(vs) if v["id"] == "tg2") + 1:0] = [
    {"id": "tsk0", "type": "kpi", "title": "TTL Stock Qty (pcs)", "dims": [], "measures": ["stock_qty"], "x": 6, "y": gy, "w": 3, "h": gh},
    {"id": "tsk1", "type": "kpi", "title": "TTL Stock Value (Rs)", "dims": [], "measures": ["stock_value"], "x": 9, "y": gy, "w": 3, "h": gh}]
p["visuals"] = vs
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
chk = next(p for p in pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]["definition"]["pages"] if p["id"] == "p4")
for v in chk["visuals"]:
    print(v["id"], v.get("title"), v["x"], v["y"], v["w"], v["h"])
for m in ("stock_qty", "stock_value"):
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": [], "measures": [m], "limit": 1})
    print(m, r.status_code, r.text[:300])
