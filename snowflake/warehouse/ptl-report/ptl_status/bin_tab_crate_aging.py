"""PTL picking dashboard (user 01-12-2026): Bin wise (not started) table cbin -> add CRATE after BIN, remove LOCATION /
ZONE / 'Waves / picklists' columns, add bin aging (days since wave / picklist date, oldest pending line = max).
Dataset: dim crate (CRATE), measure pend_age (max PEND_AGE_DAYS). Run after bin_tab_not_started.py. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID, DS = "f38db886-971a-48ad-8b92-a70f37aee8ad", "wm_ptl_wave_status"
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_ds_ptl_crate.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] != "crate"] + [
    {"col": "CRATE", "key": "crate", "type": "text", "group": "Bin", "label": "Crate"}]
ds["measures"] = [m for m in ds["measures"] if m["key"] != "pend_age"] + [
    {"key": "pend_age", "label": "Bin aging (days)", "agg": "max", "col": "PEND_AGE_DAYS", "format": "num", "time_agg": "last"}]
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, "backup_dash_f38db886_crate.json"), "w"), indent=1)
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p3")
v = next(v for v in p["visuals"] if v["id"] == "cbin")
v["dims"] = ["ptl_type", "dc", "stype", "bin", "crate", "status"]
v["measures"] = ["pend_age", "bgt", "pend", "sht", "arts"]
v["sort"] = {"by": "pend_age", "dir": "desc"}
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
f = (p.get("filters") or []) + [{"dim": "ptl_type", "op": "in", "values": ["PTL-BIN TO BIN"]}, {"dim": "dc", "op": "in", "values": ["DH24"]}]
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": f,
                 "limit": 5000, "sort": v["sort"]}).json()["data"]
print(d["as_of"], len(d["rows"]), [c["label"] for c in d["columns"]])
for r in d["rows"][:5]:
    print(r)
