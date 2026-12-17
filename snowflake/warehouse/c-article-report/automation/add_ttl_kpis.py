"""C-ARTICLE REPORT dashboard: KPI row = C-articles, Active, Plants, TTL Qty, TTL Value (user 19-11-2026).
Patches the LIVE definition (keeps UI edits). Run with env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse

HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
KS = [("C-articles", "lines"), ("Active", "active"), ("Plants", "plants"), ("TTL Qty", "stock_qty"), ("TTL Value", "stock_value")]

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_20261119.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    vs = p["visuals"]
    kp = [v for v in vs if v["type"] == "kpi"]
    lr = next((v for v in vs if v["id"].startswith("lastref")), None)
    y = min(v["y"] for v in kp) if kp else 0
    h = max([v["h"] for v in kp] + ([lr["h"]] if lr else [2]))
    pre = kp[0]["id"][0] if kp else p["id"]
    for v in kp:
        vs.remove(v)
    span = 12 - (lr["w"] if lr else 0)
    base, extra = divmod(span, len(KS))
    x = 0
    for i, (t, m) in enumerate(KS):
        w = base + (1 if i < extra else 0)
        vs.insert(i, {"id": f"{pre}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": x, "y": y, "w": w, "h": h})
        x += w
    if lr:
        lr.update(x=span, y=y, h=h)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
for m in ("stock_qty", "stock_value"):
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": rep["dataset"], "dims": [], "measures": [m], "limit": 1})
    print(m, r.status_code, r.text[:200])
