"""03-12-2026: pop-up on all HU lines (Grt Stock, INT 99 lines, PRD lines) - title {sloc_desc}; resave dataset; test every clickable line for HA10."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_drill_all.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = next(x for x in page["visuals"] if x["id"] == "sinv")
v["drill"]["title"] = "HU detail - {sloc_desc}"
t = v["title"].split(" Click a HU line")[0]
v["title"] = t + " Click a line marked 🔍 (Grt Stock, INT lines, PRD lines) for its HU list in a pop-up. INT HU lists are from the morning CO-Intransit snapshot, so they can differ a little from the SLoc 99 closing."
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
f = page["filters"] + [{"dim": "st_label", "op": "in", "values": [sys.argv[1] if len(sys.argv) > 1 else "HA10 - ITNGR"]}, {"dim": "date", "op": "in", "values": ["2026-12-02"]}]
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": f, "limit": 100})
j = x.json()["data"]; keys = [c if isinstance(c, str) else c["key"] for c in j["columns"]]
ih, iq = keys.index("prd_hu"), keys.index("cl_q")
dr = v["drill"]
print("rows per row_no > 1:", [k for k in {r[0] for r in j["rows"]} if sum(1 for r in j["rows"] if r[0] == k) > 1])
for r in j["rows"]:
    if (r[ih] or 0) > 0:
        y = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dr["dims"] + ["hu_no"], "measures": dr["measures"],
            "filters": f + [{"dim": "row_no", "op": "in", "values": [r[0]]}], "limit": 5000})
        rows = [z for z in y.json()["data"]["rows"] if z[2] is not None]
        print(f"   {r[0]} {r[5]:<24} line cl_q {round((r[iq] or 0) * 1000):>6} | HU count {r[ih]:>4} | pop-up {y.status_code}: {len({z[2] for z in rows}):>4} HUs, {round(sum(z[3] or 0 for z in rows)):>6} pcs, Rs {round(sum(z[4] or 0 for z in rows)):>9}")
