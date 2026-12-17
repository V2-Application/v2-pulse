"""C-ARTICLE REPORT (user 19-11-2026): tab 'Transfer 0001 -> 0017' = date wise C-article stock qty moved from SLOC 0001 to 0017
(GOLD.C_ARTICLE_TRF_0017 via PULSE.V_CO_C_ARTICLE_BI rows ROW_KIND 'TRF 0001-0017'). Re-runnable; run after add_sale_tab.py."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
KIND = "TRF 0001-0017"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
dk = {d["key"] for d in ds["dimensions"]}
for col, key, label in (("ROW_KIND", "row_kind", "Row type"), ("TRF_DAY", "trf_day", "Transfer date"),
                        ("HAS_IN", "has_in", "Has 0001->0017"), ("HAS_REV", "has_rev", "Has 0017->0006")):
    if key not in dk:
        ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": "Transfer 0001-0017", "label": label})
mk = {m["key"] for m in ds["measures"]}
for key, label, agg, col, fmt in (("trf_qty", "Transferred Qty 0001->0017 (pcs)", "sum", "TRF_QTY", "num"),
                                  ("trf_mrp", "Transferred MRP Value (Rs)", "sum", "TRF_MRP_VALUE", "inr"),
                                  ("trf_plants", "Plants", "count_distinct", "TRF_PLANT", "num"),
                                  ("trf_per", "Transfer period", "max", "TRF_PERIOD", "num"),
                                  ("rev_qty", "Reverse Qty 0017->0006 (pcs)", "sum", "REV_QTY", "num"),   # 19-11 reverse
                                  ("rev_mrp", "Reverse MRP Value (Rs)", "sum", "REV_MRP_VALUE", "inr"),
                                  ("net_qty", "Net added to 0017 (pcs)", "sum", "NET_0017_QTY", "num")):
    if key not in mk:
        ds["measures"].append({"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"})
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_trftab.json"), "w"), indent=1)
M = ["trf_plants", "trf_qty", "trf_mrp"]
R = ["trf_plants", "rev_qty", "rev_mrp"]


def T(id, title, dims, meas, y, h, limit=100, sort=None, x=0, w=12):
    v = {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    if not dims:
        v["totals"] = False
    return v


lastref = next(v for v in rep["definition"]["pages"][0]["visuals"] if v["id"].startswith("lastref"))
SL = [{"dim": d} for d in ("trf_day", "plant_type", "zone", "plant_code", "status", "campaign", "disc_pct", "version",
                           "seg", "div", "sub_div", "maj_cat", "season", "range")]


def page(pid, name, p, meas, frm_to, flag):
    q, v = meas[1], meas[2]
    vis = [{"id": f"{p}k0", "type": "kpi", "title": f"{frm_to} Qty (pcs)", "dims": [], "measures": [q], "x": 0, "y": 0, "w": 3, "h": 3},
           {"id": f"{p}k1", "type": "kpi", "title": f"{frm_to} MRP Value (Rs)", "dims": [], "measures": [v], "x": 3, "y": 0, "w": 3, "h": 3},
           {"id": f"{p}k2", "type": "kpi", "title": "Plants", "dims": [], "measures": ["trf_plants"], "x": 6, "y": 0, "w": 2, "h": 3},
           T(f"{p}per", f"Period (SAP MATDOC 311, {frm_to})", [], ["trf_per"], 0, 3, 1, None, 8, 2),
           lastref | {"id": f"lastref_{pid}"},
           T(f"{p}day", f"Date wise {frm_to}", ["trf_day"], meas, 3, 7, 60, ("trf_day", "desc")),
           T(f"{p}plt", "Plant wise", ["plant", "plant_type", "zone"], meas[1:], 10, 10, 1000, (q, "desc")),
           T(f"{p}pd", "Plant x date", ["plant_code", "trf_day"], meas[1:], 20, 10, 5000, ("trf_day", "desc")),
           T(f"{p}maj", "Major category wise", ["seg", "div", "maj_cat"], meas, 30, 10, 500, (q, "desc")),
           T(f"{p}ssn", "Season wise", ["season"], meas, 40, 5, 50, (q, "desc"))]
    return {"id": pid, "name": name, "slicers": SL, "visuals": vis,
            "filters": [{"dim": "row_kind", "op": "in", "values": [KIND]}, {"dim": flag, "op": "in", "values": ["Y"]}]}


new_pages = [page("p5", "Transfer 0001 -> 0017", "x", M, "0001 -> 0017", "has_in"),
             page("p6", "Transfer 0017 -> 0006", "r", R, "0017 -> 0006", "has_rev")]   # 19-11 user: separate tab
pages = [p for p in rep["definition"]["pages"] if p["id"] not in ("p5", "p6")] + new_pages
rep["definition"]["pages"] = pages
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

bad = 0
for pg in new_pages:
    for v in pg["visuals"]:
        q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 50),
             "filters": pg["filters"]}
        if v.get("sort"):
            q["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        bad += r.status_code != 200
        print(pg["id"], v["id"], r.status_code, json.dumps(r.json()["data"]["rows"][:4], default=str)[:260] if r.ok else r.text[:300])
print("BAD", bad, [p["name"] for p in pages])
