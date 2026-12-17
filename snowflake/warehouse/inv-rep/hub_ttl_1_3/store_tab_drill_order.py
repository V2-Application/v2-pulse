"""03-12-2026: pop-up column order: Store Name | Segment | Division | Sub Division | Maj Cat | HU Created | HU No | HU QTY | HU VALUE | HU Aging.
Dataset: + dim st_name (ST_LABEL, label 'Store Name'; the Store slicer dim st_label is left as it is)."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
ds["dimensions"] = [x for x in ds["dimensions"] if x["key"] != "st_name"] + [{"col": "ST_LABEL", "key": "st_name", "type": "text", "group": "HU", "label": "Store Name"}]
print("dataset", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_drill_order.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
dr = next(x for x in page["visuals"] if x["id"] == "sinv")["drill"]
dr["dims"] = ["st_name", "segment", "division", "sub_division", "major_category", "hu_date", "hu_no"]
dr["measures"] = ["hu_qty", "hu_val", "hu_aging"]
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
f = page["filters"] + [{"dim": "date", "op": "in", "values": ["2026-12-02"]}]
for extra in ([{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}], []):
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dr["dims"], "measures": dr["measures"],
        "filters": f + extra + [{"dim": "row_no", "op": "in", "values": ["1040"]}], "limit": 5000})
    j = x.json()["data"]
    rows = [z for z in j["rows"] if z[6] is not None]
    print("HA10" if extra else "all stores", x.status_code, [c["label"] if isinstance(c, dict) else c for c in j["columns"]])
    print("   ", len(rows), "rows,", len({(z[0], z[6]) for z in rows}), "HUs, qty", round(sum(z[7] or 0 for z in rows)), "| truncated:", j.get("truncated"))
    for z in rows[:2]: print("     ", z)
