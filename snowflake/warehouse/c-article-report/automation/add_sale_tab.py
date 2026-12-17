"""C-ARTICLE REPORT (user 19-11-2026): remove the earlier sale additions from tabs 1-3 and add ONE separate Sale tab
with TD / last 7 days / MTD, season wise, division wise, range wise + day wise last 7 days. Source PULSE.V_CO_C_ARTICLE_BI.
Re-runnable; run after register_c_article_pulse.py."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
OLD_SALE_MEAS = {"sale_qty", "sale_value", "sale_disc", "sold_arts"}
OLD_SALE_SL = {"sale_day", "sale_tag"}
PER = ["td_qty", "td_value", "l7_qty", "l7_value", "mtd_qty", "mtd_value", "mtd_disc"]   # 19-11: articles-sold removed
LABELS = {"td_qty": "TD-Sale-Q", "td_value": "TD-Sale-V", "td_disc": "TD Discount (Rs)",
          "l7_qty": "L-7D-SALE-Q", "l7_value": "L-7D-SALE-V", "l7_disc": "Last 7 days Discount (Rs)",
          "mtd_qty": "MTD-Sale-Q", "mtd_value": "MTD-Sale-V", "mtd_disc": "MTD-DISC-V",
          "td_date": "TD date", "l7_per": "Last 7 days period"}
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
for m in ds["measures"]:
    m["label"] = LABELS.get(m["key"], m["label"])
# 20-11-2026 growth %: TD vs previous day, L7D vs previous 7 days, MTD vs LMTD (same days last month), on sale value
mk = {m["key"] for m in ds["measures"]}
NEW = [{"key": k, "label": l, "agg": "sum", "col": c, "format": f, "time_agg": "sum"} for k, l, c, f in (
    ("pd_qty", "Prev day Sale Qty (pcs)", "PD_QTY", "num"), ("pd_value", "Prev day Sale Value (Rs, net)", "PD_VALUE", "inr"),
    ("p7_qty", "Prev 7 days Sale Qty (pcs)", "P7_QTY", "num"), ("p7_value", "Prev 7 days Sale Value (Rs, net)", "P7_VALUE", "inr"),
    ("lmtd_qty", "LMTD Sale Qty (pcs)", "LMTD_QTY", "num"), ("lmtd_value", "LMTD Sale Value (Rs, net)", "LMTD_VALUE", "inr"))]
NEW += [{"key": k, "label": l, "agg": "growth", "col": None, "format": "pct", "time_agg": "sum", "num": n, "den": d} for k, l, n, d in (
    ("td_gr", "TD-G%(P-day)", "td_value", "pd_value"), ("l7_gr", "L7D-G% (P-7D)", "l7_value", "p7_value"),
    ("mtd_gr", "MTD-G%(L-MTD)", "mtd_value", "lmtd_value"))]
NEW.append({"key": "gr_basis", "label": "Growth % compared with", "agg": "max", "col": "GROWTH_BASIS", "format": "num", "time_agg": "sum"})
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
if "mrp_pt" not in {d["key"] for d in ds["dimensions"]}:
    ds["dimensions"].append({"col": "MRP_TXT", "key": "mrp_pt", "type": "text", "group": "Sale", "label": "MRP"})
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_saletab.json"), "w"), indent=1)
pages = [p for p in rep["definition"]["pages"] if p["id"] != "p4"]
for p in pages:
    if p["id"] == "p5": continue   # transfer tab (add_trf_tab.py)
    p["slicers"] = [s for s in p.get("slicers", []) if s["dim"] not in OLD_SALE_SL]
    for v in [v for v in p["visuals"] if v["id"].endswith("sday")]:
        for o in p["visuals"]:
            if o["y"] > v["y"]:
                o["y"] -= v["h"]
        p["visuals"].remove(v)
    for v in p["visuals"]:
        v["measures"] = [m for m in v["measures"] if m not in OLD_SALE_MEAS] or v["measures"]


def T(id, title, dims, meas, y, h, limit=100, sort=None, x=0, w=12, typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    if typ == "table" and not dims:
        v["totals"] = False
    return v


kp = [("TD-Sale-Q", "td_qty"), ("TD-Sale-V", "td_value"), ("L-7D-SALE-Q", "l7_qty"),
      ("MTD-Sale-Q", "mtd_qty"), ("MTD-Sale-V", "mtd_value")]
vis = [{"id": f"tk{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
       for i, (t, m) in enumerate(kp)]
vis += [{"id": f"tg{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 2, "w": 2, "h": 2}
        for i, (t, m) in enumerate([("TD-G%(P-day)", "td_gr"), ("L7D-G% (P-7D)", "l7_gr"),
                                    ("MTD-G%(L-MTD)", "mtd_gr")])]   # 20-11
GR = ["td_gr", "l7_gr", "mtd_gr"]
vis.append(next(v for v in pages[0]["visuals"] if v["id"].startswith("lastref")) | {"id": "lastref_p4", "x": 10, "y": 0, "w": 2, "h": 2})
vis += [
    T("tper", "Sale period  |  Qty = pieces sold, Value = net billed Rs after discount  |  Growth % on sale value", [], ["td_date", "l7_per", "gr_basis"], 2, 3, x=6, w=6),
    # 30-11-2026 user: last 30 days instead of 7 (dataset dim/measures added by day_wise_l30.py; run it after this script)
    T("tday", "Day wise sale - last 30 days", ["l30_day"], ["l30_qty", "l30_value", "l30_disc"], 5, 14, 30, ("l30_day", "desc"), w=5),
    T("tssn", "Season wise sale", ["season"], PER + GR, 10, 5, 50, ("mtd_qty", "desc")),
    T("tdiv", "Division wise sale", ["seg", "div"], PER + GR, 15, 7, 100, ("mtd_qty", "desc")),
    T("trng", "Range wise sale", ["range"], PER, 22, 4, 20, ("mtd_qty", "desc")),
    T("tmrp", "Slab wise Sale", ["mrp_pt"], PER, 36, 8, 500, ("mtd_qty", "desc")),   # 19-11
    T("tmaj", "Major category wise sale", ["seg", "div", "maj_cat"], PER, 26, 10, 500, ("mtd_qty", "desc")),   # 19-11
]
SL = [{"dim": d} for d in ("plant_type", "zone", "plant_code", "status", "campaign", "disc_pct", "version",
                           "seg", "div", "sub_div", "maj_cat", "season", "range")]
pages.insert(next(i for i, p in enumerate(pages) if p["id"] == "p3") + 1, {"id": "p4", "name": "Sale (TD / L7D / MTD)", "slicers": SL, "visuals": vis})
rep["definition"]["pages"] = pages
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

bad = 0
for p in pages:
    for v in p["visuals"]:
        q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 50)}
        if v.get("sort"):
            q["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        bad += r.status_code != 200
        extra = json.dumps(r.json()["data"]["rows"][:8], default=str)[:400] if (p["id"] == "p4" and r.ok) else ("" if r.ok else r.text[:300])
        print(p["id"], v["id"], r.status_code, extra)
print("BAD", bad)




