"""PTL picking dashboard (user 01-12-2026): Bin wise (not started) table cbin - storage type as CODE only (E01, not
'E01 - Apparels & GM Area'). Dataset dim stype_cd on view col STORAGE_TYPE. Run after bin_tab_crate_aging.py. Needs PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
DID, DS = "f38db886-971a-48ad-8b92-a70f37aee8ad", "wm_ptl_wave_status"
ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] != "stype_cd"] + [
    {"col": "STORAGE_TYPE", "key": "stype_cd", "type": "text", "group": "Bin", "label": "Storage type"}]
print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))
rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
p = next(p for p in rep["definition"]["pages"] if p["id"] == "p3")
v = next(v for v in p["visuals"] if v["id"] == "cbin")
v["dims"] = ["stype_cd" if d == "stype" else d for d in v["dims"]]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
d = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"],
                 "filters": p.get("filters") or [], "limit": 3, "sort": v["sort"]}).json()["data"]
print([c["label"] for c in d["columns"]]); [print(r) for r in d["rows"]]
