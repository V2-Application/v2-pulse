"""26-11: tab p_rec (CO-TTL as MIS) - option A + C.
A: 'Lines shown' now lists every line 1.1 .. 2.7 (view V_BI_INV_LOC_FMT_ROWS12 SHOW_LINES = ST_STAT on RECON rows).
C: new filter 'Location type' (dim loc_type, col LOC_TYPE): 1 Store / 2 DC / 3 Hub / 4 Memo.
Login via env PE/PP. Backups written next to this script."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"

ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == "inv_loc_fmt_rows"][0]
json.dump(ds, open("backup_ds_inv_loc_fmt_rows_pre_lines_ac.json", "w"), indent=1, default=str)
dims = ds["dimensions"]
if not any(x["key"] == "loc_type" for x in dims):
    dims.append({"col": "LOC_TYPE", "key": "loc_type", "type": "text", "group": "Location type", "label": "Location type"})
# PUT also clears the Pulse cache for the changed view
print("dataset", pulse.call("PUT", "/api/v1/admin/bi/datasets/inv_loc_fmt_rows",
                            {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}).get("detail"))
try:
    print("mart", pulse.call("PUT", "/api/v1/admin/bi/mart/datasets/inv_loc_fmt_rows", {"serve": False}))
except Exception as e:
    print("mart skip", e)

rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_lines_ac.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
for p in d["pages"]:
    if p["id"] != "p_rec":
        continue
    sl = [s for s in p["slicers"] if s["dim"] != "loc_type"]
    i = [s["dim"] for s in sl].index("show_lines")
    sl.insert(i, {"dim": "loc_type"})
    p["slicers"] = sl
    for v in p["visuals"]:
        if v["id"] == "rtab" and "under Lines shown" in v.get("title", ""):
            v["title"] = v["title"].replace(
                "(untick Not in MIS CO-TTL under Lines shown to hide it)",
                "(Lines shown: tick any of 1.1-2.7, e.g. only 1.x = MIS CO-TTL; Location type: Store = 1.1+2.1+2.2+2.5, "
                "DC = 1.2+2.6, Hub = 1.3+2.3+2.4; 2.7 ST_HUB_PRD is memo - same stock as 1.3, do not tick both)")
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body).get("detail"))

for dim in ("show_lines", "loc_type"):
    v = pulse.s.get(pulse.B + "/api/v1/bi/datasets/inv_loc_fmt_rows/values", params={"dim": dim}).json()
    print(dim, [x if isinstance(x, str) else x.get("value", x) for x in v.get("data", [])])
q = {"dataset": "inv_loc_fmt_rows", "dims": ["loc_type", "show_lines"], "measures": ["cl_v"],
     "filters": [{"dim": "layout", "op": "in", "values": ["RECON"]}], "limit": 50}
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print(r.status_code, json.dumps(r.json(), default=str)[:1500])
