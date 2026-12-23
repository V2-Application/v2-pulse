"""C-ARTICLE REPORT (user 23-11-2026): Article wise tab (p3) same as Plant wise:
Plant x Article (a2) dims ST_CD, ST_NM, MAJ_CAT, article, desc, disc; columns STR (STR_ART_*, plant x article, agg max)
-> sale qty -> sale value -> stock qty -> stock value -> others; KPI tile 'TTL-0017-STK-Q'. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
LBL = {"td": "TD-STR", "l7": "L-7D-STR", "l30": "L-30D-STR"}

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
NEW = [{"key": f"str_art_{p}", "label": l, "agg": "max", "col": f"STR_ART_{p.upper()}", "format": "num", "time_agg": "sum"} for p, l in LBL.items()]
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_p3_likeplant.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p3")
v = next(v for v in p["visuals"] if v["id"] == "a2")
v["dims"] = ["plant_code", "plant_name", "maj_cat", "article", "article_desc", "disc_pct"]
v["measures"] = ["str_art_td", "str_art_l7", "str_art_l30",
                 "td_qty", "l7_qty", "mtd_qty", "td_value", "l7_value", "mtd_value",
                 "stk_0001", "stk_0006", "stk_0017", "stock_qty", "stock_value", "mrp"]
p["visuals"] = [x for x in p["visuals"] if x["id"] != "ak5"]
i = next(i for i, x in enumerate(p["visuals"]) if x["id"] == "ak4") + 1
p["visuals"].insert(i, {"id": "ak5", "type": "kpi", "title": "TTL-0017-STK-Q", "dims": [], "measures": ["stk_0017"], "x": 8, "y": 0, "w": 2, "h": 3})
X = {"ak2": (0, 2), "ak3": (2, 3), "ak4": (5, 3), "ak5": (8, 2), "lastref_p3": (10, 2)}
for x in p["visuals"]:
    if x["id"] in X:
        x["x"], x["w"] = X[x["id"]]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                                                     "limit": 5, "sort": v.get("sort")}, timeout=300)
d = r.json()["data"]
print(r.status_code, [c["label"] for c in d["columns"]])
for row in d["rows"]:
    print("  ", row)
