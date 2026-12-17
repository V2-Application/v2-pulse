"""C-ARTICLE REPORT (user 23-11-2026): Slab wise Sale (Sale tab, tmrp, dim mrp_pt) + TD-GM%.
MRST has no MRP grain, so GM comes from the C-article sale rows: TD_GM = C_ARTICLE_SALE_DAY.SALE_GM_V on TD
(V_CO_C_ARTICLE_BI SALE branch, c_article_sale_day.sql). Measure td_gmp = ratio(td_gm, td_value), pct.
Overall matches the MRST TD GM% (-25.1 vs -25.2 on 23-11). Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_slabgm.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
NEW = [{"key": "td_gm", "label": "TD-GM-V", "agg": "sum", "col": "TD_GM", "format": "inr", "time_agg": "sum"},
       {"key": "td_gmp", "label": "TD-GM%", "agg": "ratio", "col": None, "num": "td_gm", "den": "td_value", "format": "pct", "time_agg": "sum"}]
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_slabgm.json"), "w"), indent=1)
v = next(v for p in rep["definition"]["pages"] if p["id"] == "p4" for v in p["visuals"] if v["id"] == "tmrp")
ms = [x for x in v["measures"] if x != "td_gmp"]
i = ms.index("td_value") + 1
v["measures"] = ms[:i] + ["td_gmp"] + ms[i:]
assert len(v["measures"]) <= 20
print(v["title"], v["measures"], len(v["measures"]))
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                                                     "limit": 8, "sort": v.get("sort")}, timeout=120)
d = r.json()["data"]
j = v["measures"].index("td_gmp") + len(v["dims"])
print(r.status_code, [c["label"] for c in d["columns"]][j - 1:j + 1])
for row in d["rows"]:
    print("  ", row[0], row[j - 1:j + 1])
print("total", pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": ["td_gmp"], "limit": 1}).json()["data"]["rows"])
