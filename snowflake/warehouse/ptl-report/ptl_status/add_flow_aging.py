"""PTL process-flow tabs p5/p6/p7 (user 01-12-2026): aging days as per LQUA last movement date, storage type wise.
View FLOW rows carry FLOW_AGE_DAYS / FLOW_AGE_BUCKET / FLOW_QTY_AGE (last movement = latest BRONZE.LTAP QDATU into/out of
the quant, setup_ptl_status.py). Adds measures (max aging, qty-weighted avg aging) to the step / RDC / bin tables and a
'process step x aging bucket' table. Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID, DS = "f38db886-971a-48ad-8b92-a70f37aee8ad", "wm_ptl_wave_status"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_ds_ptl_flowage.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ND = [{"col": "FLOW_AGE_BUCKET", "key": "flow_age_bucket", "type": "text", "group": "Process", "label": "Aging bucket (last movement)"}]
NM = [{"key": "flow_age_max", "label": "Max aging (days)", "agg": "max", "col": "FLOW_AGE_DAYS", "format": "num"},
      {"key": "flow_qty_age", "label": "Qty x aging days", "agg": "sum", "col": "FLOW_QTY_AGE", "format": "num", "time_agg": "sum"},
      {"key": "flow_age_avg", "label": "Avg aging (days, qty wtd)", "agg": "ratio", "num": "flow_qty_age", "den": "flow_qty", "format": "num"}]
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] not in {x["key"] for x in ND}] + ND
ds["measures"] = [m for m in ds["measures"] if m["key"] not in {x["key"] for x in NM}] + NM
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, "backup_dash_f38db886_flowage.json"), "w"), indent=1)
AGE = ["flow_age_avg", "flow_age_max"]
for pid, sfx in (("p5", ""), ("p6", "g"), ("p7", "b")):
    p = next(x for x in rep["definition"]["pages"] if x["id"] == pid)
    vis = [v for v in p["visuals"] if v["id"] != "fage" + sfx]
    for v in vis:
        base = v["id"][:-len(sfx)] if sfx and v["id"].endswith(sfx) else v["id"]
        if base in ("fseq", "fdc", "fbin"):
            v["measures"] = [m for m in v["measures"] if m not in AGE] + AGE
        if base in ("fdc", "fbin"):
            v["y"] = v["y"] + 1 if v["y"] in (2, 3) else v["y"]
    fseq = next(v for v in vis if v["id"] == "fseq" + sfx)
    i = vis.index(fseq) + 1
    vis.insert(i, {"id": "fage" + sfx, "type": "table", "title": "Aging - process step x aging bucket (days since LQUA last movement)",
                   "dims": ["flow_step", "flow_age_bucket"], "measures": ["flow_qty", "flow_bins"], "x": 0, "y": 2, "w": 12, "h": 9,
                   "limit": 200, "sort": {"by": "flow_step", "dir": "asc"}})
    if "flow_age_bucket" not in [s["dim"] for s in p.get("slicers", [])]:
        p["slicers"] = p.get("slicers", []) + [{"dim": "flow_age_bucket"}]
    p["visuals"] = vis
ids = [v["id"] for p in rep["definition"]["pages"] for v in p["visuals"]]
assert len(ids) == len(set(ids)), "duplicate visual ids"
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

for pid in ("p5", "p6", "p7"):
    p = next(x for x in rep["definition"]["pages"] if x["id"] == pid)
    print("==", p["name"])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["flow_step"], "measures": ["flow_qty"] + AGE,
                     "filters": p["filters"], "limit": 30, "sort": {"by": "flow_step", "dir": "asc"}})
    for row in r.json()["data"]["rows"] if r.ok else [r.text[:300]]:
        print("  ", row)
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["flow_age_bucket"], "measures": ["flow_qty"],
                     "filters": p["filters"], "limit": 30, "sort": {"by": "flow_age_bucket", "dir": "asc"}})
    print("   buckets", r.json()["data"]["rows"] if r.ok else r.text[:300])
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["dc"], "measures": ["pend"], "filters": [{"dim": "row_src", "op": "in", "values": ["STATUS"]}]})
print("status tabs", r.json()["data"]["rows"])
