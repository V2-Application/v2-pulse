"""03-12-2026: Store Inventory pop-up in Excel layout: HU No | HU Created | Segment | Division | Sub Division | Maj Cat | HU QTY | HU VALUE | HU Aging.
Dataset: + dim hu_date (HU_DATE), + measure hu_aging (max HU_AGE_ALL = aging on every row of the HU). Backups next to script."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
json.dump(ds, open("backup_ds_inv_loc_fmt_rows_pre_drill_excel.json", "w"), indent=1, default=str)
ds["dimensions"] = [x for x in ds["dimensions"] if x["key"] != "hu_date"] + [{"col": "HU_DATE", "key": "hu_date", "type": "date", "group": "HU", "label": "HU Created"}]
for x in ds["dimensions"]:
    if x["key"] == "hu_no": x["label"] = "HU No"
ds["measures"] = [x for x in ds["measures"] if x["key"] != "hu_aging"] + [{"agg": "max", "col": "HU_AGE_ALL", "key": "hu_aging", "label": "HU Aging (days)", "format": "count", "time_agg": "last"}]
print("dataset", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_drill_excel.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = next(x for x in page["visuals"] if x["id"] == "sinv")
dr = v["drill"]
dr["dims"] = ["hu_no", "hu_date", "segment", "division", "sub_division", "major_category"]
dr["measures"] = ["hu_qty", "hu_val", "hu_aging"]
dr["sort"] = {"by": "hu_val", "dir": "desc"}
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
print("drill:", json.dumps(dr))
f = page["filters"] + [{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}, {"dim": "date", "op": "in", "values": ["2026-12-02"]}]
for rn in ("1040", "1100", "1110"):
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dr["dims"], "measures": dr["measures"],
        "filters": f + [{"dim": "row_no", "op": "in", "values": [rn]}], "limit": 5000})
    rows = [z for z in (x.json()["data"]["rows"] if x.ok else []) if z[0] is not None]
    print(rn, x.status_code, len(rows), "rows,", len({z[0] for z in rows}), "HUs, qty", round(sum(z[6] or 0 for z in rows)), "value", round(sum(z[7] or 0 for z in rows)))
    for z in sorted(rows, key=lambda z: -(z[7] or 0))[:3]: print("     ", z)
    if not x.ok: print(x.text[:500])
