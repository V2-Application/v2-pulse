"""PTL picking dashboard (user 01-12-2026: "PTL BIN TO BIN - in dashboard we need no of bin done and pending").
Dataset wm_ptl_wave_status: measures bins_done / bins_pend = count distinct DC|BIN with QTY_DONE > 0 / QTY_PENDING > 0
(view cols BIN_DONE_KEY / BIN_PEND_KEY, setup_ptl_status.py). Dashboard: KPI tiles 'No. of bins DONE' /
'No. of bins PENDING' as a 2nd KPI row on every page + both columns in the summary tables.
A bin partly done counts in both. BIN TO BIN pending sits in V06 under the picklist no, so its pending 'bin' = picklist.
Run after register_ptl_status_pulse.py. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID, DS = "f38db886-971a-48ad-8b92-a70f37aee8ad", "wm_ptl_wave_status"
NEW = [{"key": "bins_done", "label": "Bins DONE", "agg": "count_distinct", "col": "BIN_DONE_KEY", "format": "num", "time_agg": "sum"},
       {"key": "bins_pend", "label": "Bins PENDING", "agg": "count_distinct", "col": "BIN_PEND_KEY", "format": "num", "time_agg": "sum"}]
TABLES = {"atype", "aloc", "azone", "aday", "bloc", "dwave"}

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_ds_ptl_bins.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ds["measures"] = [m for m in ds["measures"] if m["key"] not in ("bins_done", "bins_pend")] + NEW
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, "backup_dash_f38db886_bins.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    pre = p["visuals"][0]["id"][0]          # a / b / c / d
    vs = [v for v in p["visuals"] if not v["id"].endswith(("kbd", "kbp"))]
    top = [v for v in vs if v["type"] == "kpi" or v["id"].startswith("lastref")]
    rest = [v for v in vs if v not in top]
    y1 = max(v["y"] for v in top) + 1
    h = top[0]["h"]
    tiles = [{"id": f"{pre}kbd", "type": "kpi", "title": "No. of bins DONE", "dims": [], "measures": ["bins_done"], "x": 0, "y": y1, "w": 3, "h": h},
             {"id": f"{pre}kbp", "type": "kpi", "title": "No. of bins PENDING", "dims": [], "measures": ["bins_pend"], "x": 3, "y": y1, "w": 3, "h": h}]
    for v in rest:
        v["y"] += 1
        if v["id"] in TABLES:
            m = [x for x in v["measures"] if x not in ("bins_done", "bins_pend")]
            i = m.index("pend") + 1 if "pend" in m else len(m)
            v["measures"] = m[:i] + ["bins_done", "bins_pend"] + m[i:]
    p["visuals"] = top + tiles + rest
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

for f in ([], [{"dim": "ptl_type", "op": "in", "values": ["PTL-BIN TO BIN"]}]):
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["ptl_type", "dc"], "measures": ["bins_done", "bins_pend", "done", "pend"], "filters": f, "limit": 50})
    print(r.status_code, r.json()["data"]["rows"] if r.ok else r.text[:300])
