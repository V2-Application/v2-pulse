"""26-11: tab p_rec - keep Maj Cat in the product hierarchy (Division > Sub Division > Maj Cat) AND a separate MAJ CAT filter
(dim maj_cat_sep on the same column, own group, not part of the hierarchy). Login via env PE/PP."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == "inv_loc_fmt_rows"][0]
dims = ds["dimensions"]
for x in dims:
    if x["key"] == "major_category":
        x["label"] = "Maj Cat"
if not any(x["key"] == "maj_cat_sep" for x in dims):
    dims.append({"col": "MAJ_CAT", "key": "maj_cat_sep", "type": "text", "group": "Filters", "label": "MAJ CAT"})
print(pulse.call("PUT", "/api/v1/admin/bi/datasets/inv_loc_fmt_rows", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}).get("detail"))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
for p in d["pages"]:
    if p["id"] == "p_rec":
        p["slicers"] = [{"dim": "date", "single": True}, {"dim": "maj_cat_sep"}, {"dim": "division"}, {"dim": "sub_division"},
                        {"dim": "major_category"}, {"dim": "article"}, {"dim": "vendor"}, {"dim": "segment"}, {"dim": "show_lines"}]
body["definition"] = d
print(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body).get("detail"))
v = pulse.s.get(pulse.B + "/api/v1/bi/datasets/inv_loc_fmt_rows/values", params={"dim": "maj_cat_sep"}).json()
print(len(v.get("data", [])), str(v)[:200])
q = {"dataset": "inv_loc_fmt_rows", "dims": ["st_stat"], "measures": ["cl_v"],
     "filters": [{"dim": "layout", "op": "in", "values": ["RECON"]}, {"dim": "maj_cat_sep", "op": "in", "values": ["FW_M_SLIPPER"]}], "limit": 20}
r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print(r.status_code, str(r.json())[:600])
