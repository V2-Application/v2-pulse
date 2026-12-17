"""03-12-2026: Inventory Summary tab (p_fmt / afmt) - pop-up HU list on all PRD lines with HU data:
FRK-PRD / FRK-PRD-ACT / FRK-PRD-UPC / KOL-PRD / KOL-PRD-ACT / KOL-PRD-UPC (BRONZE.ZWM_PRD_DATE1) and ST_HUB_PRD ACT 1140 / UPC 2140
(PULSE.INV_STORE_SLOC_HU_DAY), view V_BI_INV_LOC_FMT_ROWS16 branches 4/5. Login via env PE/PP."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ROWS = ["0013P", "0013PA", "0013PU", "0016P", "0016PA", "0016PU", "1140", "2140"]
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_prd_popup_all.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_fmt")
v = next(x for x in page["visuals"] if x["id"] == "afmt")
v["drill"]["when"] = [{"dim": "row_no", "in": ROWS}, {"dim": "hu_no", "notNull": True}]
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
f = list(page["filters"]) + [{"dim": "date", "op": "in", "values": ["2026-12-02"]}]
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": f, "limit": 1000})
rws = x.json()["data"]["rows"]
print("main rows", len(rws), "dup row_no:", len(rws) - len({r[0] for r in rws}))
cv = len(v["dims"]) + v["measures"].index("cl_v")
dr = v["drill"]
for r in rws:
    if r[0] in ROWS:
        y = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dr["dims"], "measures": dr["measures"],
                         "filters": f + [{"dim": "row_no", "op": "in", "values": [r[0]]}], "limit": 5000})
        ry = [q for q in y.json()["data"]["rows"] if q[4]]
        print(f"  {r[0]:7} {r[6]:22} line {round(r[cv] or 0, 2):>9} L | pop-up {len({q[4] for q in ry}):>5} HUs {round(sum(q[6] or 0 for q in ry) / 1e5, 2):>9} L  rows {len(ry)}")
