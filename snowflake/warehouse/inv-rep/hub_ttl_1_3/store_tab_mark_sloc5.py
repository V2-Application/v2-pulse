"""03-12-2026: SLoc 5 line now reads 'Grt Stock 🔍 click for HUs' (Snowflake label). Pop-up title -> 'HU detail - SLoc / line {loc}'.
Resave dataset (BI cache) and check HA10 rows + the SLoc 5 pop-up query on the portal."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_mark_sloc5.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = next(x for x in page["visuals"] if x["id"] == "sinv")
v["drill"]["title"] = "HU detail - SLoc / line {loc}"
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
f = page["filters"] + [{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}, {"dim": "date", "op": "in", "values": ["2026-12-02"]}]
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": f, "limit": 100})
j = x.json()["data"]; keys = [c if isinstance(c, str) else c["key"] for c in j["columns"]]
ih, iq = keys.index("prd_hu"), keys.index("cl_q")
for r in j["rows"]:
    if r[0] in ("1030", "1040", "1050", "1110", "1140"):
        print("  ", r[0], r[5], "| cl_q", r[iq], "| HU", r[ih])
print("rows for 1040:", sum(1 for r in j["rows"] if r[0] == "1040"))
dr = v["drill"]
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dr["dims"] + ["hu_no"], "measures": dr["measures"],
    "filters": f + [{"dim": "row_no", "op": "in", "values": ["1040"]}], "limit": 5000})
rows = [r for r in x.json()["data"]["rows"] if r[2] is not None]
print("SLoc 5 pop-up:", x.status_code, len({r[2] for r in rows}), "HUs, qty", round(sum(r[3] or 0 for r in rows)), "value", round(sum(r[4] or 0 for r in rows)))
