"""C-ARTICLE REPORT (user 23-11-2026): TTL stock Qty + Value KPI on every tab.
- p1 / p3: already have stock_qty / stock_value KPIs -> titles only.
- p4 Sale: done by add_sale_stock_kpis.py.
- p5 / p6 Transfer: page filter row_kind=TRF, so they read TRF_STK_QTY / TRF_STK_VALUE (stock carrier rows in
  V_CO_C_ARTICLE_BI, c_article_sale_day.sql 23-11) via new measures trf_stk_qty / trf_stk_value.
- p7 / p8 MRST: own stock measures mr_ttl_q / mr_ttl_v.
Patches the LIVE definition, re-runnable. Needs env PE / PP (never stored)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
TQ, TV = "TTL Stock Qty (pcs)", "TTL Stock Value (Rs)"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_allstk.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
NEW = [{"key": "trf_stk_qty", "label": TQ, "agg": "sum", "col": "TRF_STK_QTY", "format": "num", "time_agg": "sum"},
       {"key": "trf_stk_value", "label": TV, "agg": "sum", "col": "TRF_STK_VALUE", "format": "inr", "time_agg": "sum"}]
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_allstk.json"), "w"), indent=1)
P = {p["id"]: p for p in rep["definition"]["pages"]}


def K(id, title, m, x, y, w, h):
    return {"id": id, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": y, "w": w, "h": h}


for pid in ("p1", "p3"):
    for v in P[pid]["visuals"]:
        if v["type"] == "kpi" and v["measures"] == ["stock_qty"]:
            v["title"] = TQ
        if v["type"] == "kpi" and v["measures"] == ["stock_value"]:
            v["title"] = TV

for pid, pre in (("p5", "x"), ("p6", "r")):
    vs = [v for v in P[pid]["visuals"] if v["id"] not in (f"{pre}sk0", f"{pre}sk1")]
    V = {v["id"]: v for v in vs}
    h = V[f"{pre}k0"]["h"]
    V[f"{pre}k0"].update(x=0, w=2); V[f"{pre}k1"].update(x=2, w=2); V[f"{pre}k2"].update(x=4, w=2)
    V[f"{pre}day"].update(x=0, w=9)
    V[f"{pre}per"].update(x=9, y=V[f"{pre}day"]["y"], w=3, h=3)
    i = vs.index(V[f"{pre}k2"]) + 1
    vs[i:i] = [K(f"{pre}sk0", TQ, "trf_stk_qty", 6, 0, 2, h), K(f"{pre}sk1", TV, "trf_stk_value", 8, 0, 2, h)]
    P[pid]["visuals"] = vs

for pid, pre in (("p7", "m2"), ("p8", "m9")):
    vs = [v for v in P[pid]["visuals"] if v["id"] != f"{pre}k5"]
    V = {v["id"]: v for v in vs}
    h = V[f"{pre}k0"]["h"]
    V[f"{pre}k1"]["title"] = TQ
    V[f"{pre}k2"].update(x=6); V[f"{pre}k3"].update(x=8)
    V[f"{pre}asof"].update(w=9)
    V[f"{pre}k4"].update(x=9, y=V[f"{pre}asof"]["y"], w=3, h=V[f"{pre}asof"]["h"])
    vs.insert(vs.index(V[f"{pre}k1"]) + 1, K(f"{pre}k5", TV, "mr_ttl_v", 4, 0, 2, h))
    P[pid]["visuals"] = vs

body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

chk = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
bad = 0
for p in chk["definition"]["pages"]:
    for v in p["visuals"]:
        if v["type"] != "kpi" or "Stock" not in v.get("title", ""):
            continue
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": v["measures"],
                                                             "filters": p.get("filters", []), "limit": 1})
        bad += r.status_code != 200
        print(p["id"], p["name"], v["id"], v["title"], r.status_code, r.json()["data"]["rows"] if r.ok else r.text[:200])
for p in chk["definition"]["pages"][3:]:
    print(p["id"], [(v["id"], v["x"], v["y"], v["w"], v["h"]) for v in p["visuals"] if v["y"] < 6])
print("BAD", bad)
