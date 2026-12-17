"""User 26-11-2026: BLANK BIN TYPE tab (p6) of dashboard 52bab60b - add BIN QTY (total stock in the bin, all articles)
to the BIN WISE and bin x article tables. Measure bb_bin_qty = max(BB_BIN_STK_QTY) (bin-level value, so max per bin).
Also checks DK04 (added 26-11 to GOLD.V_RDC_BIN_ART_MVMT + SP_RDC_BLANK_BINTYPE) answers on every page. Env PE / PP."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = "52bab60b-6c3a-4ebb-8fc1-b52b9aea15ce"
DS = "wm_rdc_bin_mvmt"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
if "bb_bin_qty" not in {m["key"] for m in ds["measures"]}:
    ds["measures"].append({"key": "bb_bin_qty", "label": "Bin qty (all articles in bin)", "agg": "max",
                           "col": "BB_BIN_STK_QTY", "format": "num", "time_agg": "last"})
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DASH}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DASH[:8]}_before_bin_qty.json"), "w"), indent=1)
pg = next(p for p in rep["definition"]["pages"] if p["id"] == "p6")
for v in pg["visuals"]:
    if v["id"] in ("x4", "x5") and "bb_bin_qty" not in v["measures"]:
        i = v["measures"].index("bb_qty")
        v["measures"].insert(i + 1, "bb_bin_qty")
    if v["id"] == "x4":
        v["title"] = "BIN WISE - stock, bin qty, last movement, last putaway, reason"
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition")
        if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))

bad = 0
rdc_dim = next(d["key"] for d in ds["dimensions"] if d["col"] == "RDC_CODE")
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": 3, "filters": p.get("filters", [])}
        if v.get("sort"):
            q["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        bad += r.status_code != 200
        if p["id"] == "p6" and v["id"] in ("x4", "x5") or r.status_code != 200:
            print(p["id"], v["id"], r.status_code, r.text[:400])
    q = {"dataset": DS, "dims": [rdc_dim], "measures": [], "limit": 10, "filters": p.get("filters", [])}
    kpi = next((v for v in p["visuals"] if v["type"] == "kpi"), None)
    if kpi:
        q["measures"] = kpi["measures"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        print("RDC split", p["id"], p["name"], r.status_code, r.json()["data"]["rows"] if r.ok else r.text[:200])
print("BAD", bad)
