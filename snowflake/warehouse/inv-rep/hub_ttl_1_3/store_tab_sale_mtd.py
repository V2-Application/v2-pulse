"""03-12-2026: Store Inventory tab (p_store) - add SALE VAL (MTD) (measure sale_mtd) after CL VAL, as in the Inventory Summary tab.
Sale rows come from PULSE.INV_STORE_SLOC_SALE_DAY via V_BI_INV_LOC_FMT_ROWS16 branch 2. Login via env PE/PP."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_sale_mtd.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = next(x for x in page["visuals"] if x["id"] == "sinv")
m = [x for x in v["measures"] if x != "sale_mtd"]
m.insert(m.index("cl_v") + 1, "sale_mtd")
v["measures"] = m
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
print("measures", v["measures"])
for st in (["HA10 - ITNGR"], None):
    f = list(page["filters"]) + ([{"dim": "st_label", "op": "in", "values": st}] if st else [])
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": m, "filters": f, "limit": 5000})
    rws = x.json().get("data", {}).get("rows", []) if x.ok else []
    i = len(v["dims"]) + m.index("sale_mtd")
    print(st, x.status_code, len(rws), "rows; dup lines:", len(rws) - len({r[0] for r in rws}))
    for r in rws:
        if r[i]:
            print("   ", r[0], r[5], "cl_v", r[len(v["dims"]) + m.index("cl_v")], "sale", r[i])
    if not x.ok:
        print(x.text[:800])
