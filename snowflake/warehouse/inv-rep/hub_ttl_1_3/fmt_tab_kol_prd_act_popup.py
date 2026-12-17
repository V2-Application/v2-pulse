"""03-12-2026: Inventory Summary tab (p_fmt / afmt) - row click on KOL-PRD-ACT (row 0016PA) opens pop-up HU list
(DW01 RDC PRD HUs for active stores, from BRONZE.ZWM_PRD_DATE1 via V_BI_INV_LOC_FMT_ROWS16 branch 4). Login via env PE/PP."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
print("reports on dataset:", ds.get("reports"))
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_kol_prd_act_popup.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_fmt")
v = next(x for x in page["visuals"] if x["id"] == "afmt")
v["drill"] = {
    "title": "HU detail - {sloc_desc}",
    "when": [{"dim": "row_no", "in": ["0016PA"]}, {"dim": "hu_no", "notNull": True}],
    "dims": ["st_name", "src_name", "major_category", "hu_date", "hu_no"],
    "measures": ["hu_qty", "hu_val", "hu_aging"],
    "passFilters": True, "rowDims": ["row_no"],
    "sort": {"by": "hu_val", "dir": "desc"}, "limit": 5000,
}
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
f = list(page["filters"]) + [{"dim": "date", "op": "in", "values": ["2026-12-02"]}]
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": f, "limit": 1000})
rws = x.json().get("data", {}).get("rows", []) if x.ok else []
print("main", x.status_code, len(rws), "rows; dup row_no:", len(rws) - len({r[0] for r in rws}), x.text[:300] if not x.ok else "")
cv = len(v["dims"]) + v["measures"].index("cl_v")
for r in rws:
    if str(r[0]).startswith("0016"):
        print("   ", r[:7], "cl_v", r[cv])
dr = v["drill"]
y = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dr["dims"], "measures": dr["measures"],
                 "filters": f + [{"dim": "row_no", "op": "in", "values": ["0016PA"]}], "limit": 5000})
ry = [r for r in (y.json().get("data", {}).get("rows", []) if y.ok else []) if r[4]]
print("popup", y.status_code, len(ry), "rows, HUs", len({r[4] for r in ry}), "val Rs", sum(r[6] or 0 for r in ry), y.text[:400] if not y.ok else "")
for r in ry[:4]:
    print("   ", r)
