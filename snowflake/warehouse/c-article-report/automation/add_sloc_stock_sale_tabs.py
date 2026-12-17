"""C-ARTICLE REPORT (user 23-11-2026): Sale tab - SEA / DIV / MAJ_CAT / MRP wise sale tables get stock of SLOC
0001, 0006, 0017 qty + value (user wrote 0007; no such SLOC in the data -> 0017). Value cols STK_V_0001/0006/0017
from GOLD.C_ARTICLE (c_article_pulse_views.sql 23-11). Qty measure labels renamed to 0001-STK-Q etc. (all tabs).
Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
SL = ("0001", "0006", "0017")
STK = [k for s in SL for k in (f"stk_{s}", f"stk_{s}_v")]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_c_article")
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_c_article_slocv.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
for m in ds["measures"]:
    if m["key"] in {f"stk_{s}" for s in SL}:
        m["label"] = m["key"][4:] + "-STK-Q"
NEW = [{"key": f"stk_{s}_v", "label": f"{s}-STK-V", "agg": "sum", "col": f"STK_V_{s}", "format": "inr", "time_agg": "sum"} for s in SL]
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {n["key"] for n in NEW}] + NEW
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_c_article", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_slocv.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p4")
hit = []
for v in p["visuals"]:
    if v["id"] in ("tssn", "tdiv", "tmaj", "tmrp"):
        v["measures"] = [m for m in v["measures"] if m not in STK] + STK
        hit.append(v)
        print(v["id"], v["title"], len(v["measures"]))
assert len(hit) == 4
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
for v in hit:
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"],
                                                         "limit": 2, "sort": v.get("sort")}, timeout=120)
    d = r.json()["data"] if r.ok else None
    print(v["id"], r.status_code, [c["label"] for c in d["columns"]][-6:] if d else r.text[:200], d["rows"][:1] if d else "")
t = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": "co_c_article", "dims": [], "measures": STK + ["stock_qty", "stock_value"], "limit": 1})
print("totals", t.json()["data"]["rows"])
