# SUPERSEDED 19-11-2026 by add_sale_tab.py (user: remove sale from tabs 1-3, one separate Sale tab). Do NOT re-run.
"""C-ARTICLE REPORT: day-wise C-article sale on every tab (user 19-11-2026). Dataset -> PULSE.V_CO_C_ARTICLE_BI
(C-list rows + sale rows), new sale dims/measures, a 'Day wise C-article sale' table on each page and sale qty/value in
the existing tables."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
SALE_MEAS = ["sale_qty", "sale_value"]
DAY_MEAS = ["sold_arts", "sale_qty", "sale_value", "sale_disc"]
H = 6

# ---- dataset
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_saleday.json"), "w"), indent=1)
ds["source_object"] = "V2RETAIL.PULSE.V_CO_C_ARTICLE_BI"
dk = {d["key"] for d in ds["dimensions"]}
for d in ({"col": "SALE_DAY", "key": "sale_day", "type": "text", "group": "Sale", "label": "Sale date"},
          {"col": "SALE_TAG", "key": "sale_tag", "type": "text", "group": "Sale", "label": "Sale before/after C-tag"}):
    if d["key"] not in dk:
        ds["dimensions"].append(d)
mk = {m["key"] for m in ds["measures"]}
for key, label, agg, col, fmt in (("sale_qty", "Sale qty (30D)", "sum", "SALE_QTY", "num"),
                                  ("sale_value", "Sale value (30D)", "sum", "SALE_VALUE", "inr"),
                                  ("sale_disc", "Sale discount", "sum", "SALE_DISC_V", "inr"),
                                  ("sold_arts", "Articles sold", "count_distinct", "SOLD_KEY", "num")):
    if key not in mk:
        ds["measures"].append({"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"})
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

# ---- dashboard
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_saleday.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        if v["type"] == "table" and not v["id"].startswith("lastref") and v["dims"]:
            for m in SALE_MEAS:
                if m not in v["measures"] and len(v["measures"]) < 20:
                    v["measures"].append(m)
    vid = f"{p['id']}sday"
    if any(v["id"] == vid for v in p["visuals"]):
        continue
    top = max(v["y"] + v["h"] for v in p["visuals"] if v["type"] == "kpi" or v["id"].startswith("lastref"))
    for v in p["visuals"]:
        if v["y"] >= top:
            v["y"] += H
    VIS = {"id": vid, "type": "table", "title": "Day wise C-article sale (last 30 days)", "dims": ["sale_day"],
           "measures": DAY_MEAS, "x": 0, "y": top, "w": 12, "h": H, "limit": 100, "sort": {"by": "sale_day", "dir": "desc"}}
    p["visuals"].insert(next(i for i, v in enumerate(p["visuals"]) if v["type"] != "kpi" and not v["id"].startswith("lastref")), VIS)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

# ---- test every visual
bad = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 50)}
        if v.get("sort"):
            q["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        ok = r.status_code == 200
        bad += not ok
        print(p["id"], v["id"], r.status_code, "" if ok else r.text[:300])
        if v["id"].endswith("sday") and ok:
            print(json.dumps(r.json(), default=str)[:700])
print("BAD", bad)
