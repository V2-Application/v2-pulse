"""STORE PRD-0005 dashboard, tab "0005 stock without HU": reversed 0005 -> 0001 correction flag (user 19-11-2026)."""
import json, os, sys, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = "746b5d32-45a9-4f47-814b-cefd1d633fd7"
DIMS = [("REV_CORR_FLAG", "rev_flag", "Correction 0005->0001 reversed"), ("REV_CORR_REVERSED_ON", "rev_on", "Correction reversed on"),
        ("REV_CORR_LAST_POSTED", "rev_posted_on", "Correction posted on"), ("REV_CORR_REV_DOC", "rev_doc", "Reversal doc (312)"),
        ("REV_CORR_REV_BY", "rev_by", "Reversed by")]
MEAS = [("rev_posted", "Correction posted qty (311)", "REV_CORR_POSTED_QTY"), ("rev_qty", "Correction reversed qty (312)", "REV_CORR_REVERSED_QTY")]
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
code = rep["dataset"]
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == code)
json.dump(ds, open(os.path.join(HERE, f"backup_dataset_{code}_before_revcorr.json"), "w"), indent=1)
hk = {d["key"] for d in ds["dimensions"]}; mk = {m["key"] for m in ds["measures"]}
ds["dimensions"] += [{"col": c, "key": k, "type": "text", "group": "Correction", "label": l} for c, k, l in DIMS if k not in hk]
ds["measures"] += [{"key": k, "label": l, "agg": "sum", "col": c, "format": "num", "time_agg": "sum"} for k, l, c in MEAS if k not in mk]
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{code}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_before_revcorr.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p10")
if "rev_flag" not in [s["dim"] for s in p["slicers"]]:
    p["slicers"].insert(0, {"dim": "rev_flag"})
    p["slicers"].insert(1, {"dim": "rev_on"})
V = {v["id"]: v for v in p["visuals"]}
if "lnrev" not in V:
    y = V["lnseason"]["y"] + V["lnseason"]["h"]
    for v in p["visuals"]:
        if v["y"] >= y:
            v["y"] += 4
    p["visuals"].insert(p["visuals"].index(V["lnseason"]) + 1,
        {"id": "lnrev", "type": "table", "title": "Correction 0005 -> 0001 posted and reversed (312)?", "dims": ["rev_flag"],
         "measures": ["stores", "arts", "qty", "value", "rev_qty"], "x": 0, "y": y, "w": 12, "h": 4, "limit": 10,
         "sort": {"by": "qty", "dir": "desc"}})
for vid, extra in (("lnstore", None), ("lnart", ["rev_flag", "rev_on", "rev_doc"])):
    v = V[vid]
    if extra:
        v["dims"] += [d for d in extra if d not in v["dims"]]
    v["measures"] += [m for m in ("rev_qty",) if m not in v["measures"]]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
for v in p["visuals"]:
    if v["type"] == "kpi":
        continue
    q = {"dataset": code, "dims": v["dims"], "measures": v["measures"], "limit": 3, "filters": p["filters"]}
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
    print(v["id"], r.status_code, (r.json()["data"]["rows"][:2] if r.status_code == 200 else r.text[:200]))
    time.sleep(1)
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": code, "dims": ["store_code", "article", "rev_flag", "rev_on", "rev_doc"],
    "measures": ["qty", "rev_qty"], "limit": 5, "filters": p["filters"] + [{"dim": "store_code", "op": "in", "values": ["HH15"]},
    {"dim": "article", "op": "in", "values": ["1123131999001"]}]})
print("HH15", r.status_code, r.text[:400])
