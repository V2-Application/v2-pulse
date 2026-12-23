"""CO PARAMETER dashboard: month filter (user 19-11-2026). Dataset co_parameter reads PULSE.V_BI_CO_PARAMETER over
GOLD.CO_PARAM_BI_HIST (one snapshot per built day). snapshot_dim = as_of + additive measures time_agg 'last', so with no
month picked the latest day shows; picking a month shows that month's last built day (month-end)."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_co_parameter_dash.json")))["id"]
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == "co_parameter")
for k in ("reports", "updated_at"):
    ds.pop(k, None)
json.dump(ds, open(os.path.join(HERE, "backup_ds_co_parameter_month.json"), "w"), indent=1)
dk = {d["key"] for d in ds["dimensions"]}
if "as_of" not in dk:
    ds["dimensions"].append({"col": "AS_OF", "key": "as_of", "type": "date", "group": "Time", "label": "Month (month-end / latest date)"})
for d in ds["dimensions"]:
    if d["key"] == "as_of":
        d["label"] = "Month (month-end / latest date)"
if "report_month" not in dk:
    ds["dimensions"].append({"col": "REPORT_MONTH", "key": "report_month", "type": "text", "group": "Time", "label": "Month"})
ds["snapshot_dim"] = "as_of"
for m in ds["measures"]:
    if m.get("agg") in ("sum", "max", "min", "avg", "count_distinct", "count"):
        m["time_agg"] = "last"
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/co_parameter", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_month.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    sl = p.setdefault("slicers", [])
    sl[:] = [s for s in sl if s["dim"] not in ("report_month", "as_of")]
    sl.insert(0, {"dim": "as_of", "single": True})   # Pulse snapshot pattern (as mis_nav_st_var_art month_end)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition", "colors") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))

M = ["c_td_sale", "c_mtd_sale"]
for f in (None, ["2026-10-31"], ["2026-09-30"], ["2026-08-31"]):
    q = {"dataset": "co_parameter", "dims": [], "measures": M, "limit": 1}
    if f:
        q["filters"] = [{"dim": "as_of", "op": "in", "values": f}]
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
    print(f, r.status_code, r.json()["data"]["rows"] if r.ok else r.text[:300], r.json()["data"].get("snapshot") if r.ok else "")
bad = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        q = {"dataset": "co_parameter", "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 20),
             "filters": [{"dim": "as_of", "op": "in", "values": ["2026-10-31"]}]}
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
        bad += r.status_code != 200
        if not r.ok:
            print(p["id"], v["id"], r.text[:200])
print("BAD", bad, [(p["name"], [s["dim"] for s in p["slicers"]][:2]) for p in rep["definition"]["pages"]])
print(pulse.call("GET", "/api/v1/bi/datasets/co_parameter/values?dim=as_of"))
