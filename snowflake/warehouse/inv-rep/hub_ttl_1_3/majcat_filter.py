"""26-11: tab CO-TTL as MIS (p_rec) - MAJ CAT filter right after Date; dim label 'MAJ CAT'. Login via env PE/PP."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == "inv_loc_fmt_rows"][0]
for x in ds["dimensions"]:
    if x["key"] == "major_category":
        x["label"] = "MAJ CAT"
pulse.call("PUT", "/api/v1/admin/bi/datasets/inv_loc_fmt_rows", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")})
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
open("backup_dash_05fa_pre_majcat.json", "w").write(json.dumps(rep, indent=1))
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
for p in d["pages"]:
    if p["id"] == "p_rec":
        sl = [s for s in p["slicers"] if s["dim"] != "major_category"]
        p["slicers"] = sl[:1] + [{"dim": "major_category"}] + sl[1:]
        print(p["slicers"])
body["definition"] = d
pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body)
v = pulse.s.get(pulse.B + "/api/v1/bi/datasets/inv_loc_fmt_rows/values", params={"dim": "major_category"}).json()["data"]
print(len(v), v[:5])
