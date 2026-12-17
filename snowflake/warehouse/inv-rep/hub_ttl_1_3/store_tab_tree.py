"""03-12-2026: Store Inventory tab (p_store) - make table 'sinv' itself the drill (user: click SLoc 5 inside this table).
sinv becomes a tree table: line (key row_no, label line_label, sorted by row_no = template order) > HU (label hu_label =
'HU | created dd-mm-yyyy') > Seg / Div / Sub Div / Maj Cat. Same measures as before + HU QTY / HU VALUE before HU Count / Aging.
The separate HU detail table 'shu' is removed. Login via env PE/PP or prompt. Backups next to script."""
import os, sys, json, getpass
if not os.environ.get("PE"):
    os.environ["PE"] = input("Pulse emp code: ").strip()
if not os.environ.get("PP"):
    os.environ["PP"] = getpass.getpass("V2 Parivar password (hidden): ")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"

ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
json.dump(ds, open("backup_ds_inv_loc_fmt_rows_pre_tree.json", "w"), indent=1, default=str)
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] != "line_label"] + \
    [{"col": "LINE_LABEL", "key": "line_label", "type": "text", "group": "HU", "label": "Line"}]
print("dataset", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))

rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_tree.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = next(x for x in page["visuals"] if x["id"] == "sinv")
base = [m for m in v["measures"] if m not in ("hu_qty", "hu_val", "prd_hu", "prd_age")]
v["measures"] = base + ["hu_qty", "hu_val", "prd_hu", "prd_age"]
rows = ["row_no", "hu_no", "hier"]
v["dims"] = rows
v["tree"] = {"rows": rows, "sort": {"by": "row_no", "dir": "asc"}, "choices": rows,
             "rowLabels": {"row_no": "line_label", "hu_no": "hu_label"}}
for k in ("sort", "hiddenCols", "totals"):
    v.pop(k, None)
v["h"] = 22
t = v["title"].split(" HU Count / HU Aging")[0]
v["title"] = (t + " Click > on Grt Stock / DH24-PRD / DW01-PRD / ST_HUB_PRD / ST_HUB_PRD (GRT) to open its HUs (HU | created date), "
              "then > on a HU for its Seg / Div / Sub Div / Maj Cat. HU QTY in pcs, HU VALUE in Rs. HU Count / HU Aging (days, average per HU): "
              "Grt Stock = days since packed, RDC PRD = days since HU created, hub PRD = days since hub GRC.")
page["visuals"] = [x for x in page["visuals"] if x["id"] != "shu"]
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))

f = page["filters"] + [{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}]
for dims, extra in ((["row_no", "line_label"], []),
                    (["hu_no", "hu_label"], [{"dim": "row_no", "op": "in", "values": ["1040"]}]),
                    (["hier"], [{"dim": "row_no", "op": "in", "values": ["1040"]}, {"dim": "hu_no", "op": "in", "values": ["1008523447"]}])):
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dims, "measures": v["measures"], "filters": f + extra, "limit": 5000})
    rws = x.json().get("data", {}).get("rows", []) if x.ok else []
    print(dims, x.status_code, len(rws), "rows")
    for r in rws[:3]:
        print("   ", r[:len(dims)], "cl_q:", r[len(dims) + 2], "| hu_qty/val/cnt/age:", r[-4:])
    if not x.ok:
        print(x.text[:800])
