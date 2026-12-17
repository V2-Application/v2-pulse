"""03-12-2026: Store Inventory tab (p_store) on Inventory Summary 05fa15fe - HU drill table 'shu' under 'sinv':
tree  HU line (1 Grt Stock 0005 / 2 DH24-PRD / 3 DW01-PRD / 4 ST_HUB_PRD / 5 ST_HUB_PRD GRT)  >  HU (label: HU | created date)
      >  Seg / Div / Sub Div / Maj Cat ;  measures HU QTY (pcs), HU VALUE (Rs), HU Count, HU Aging.
Dataset dims hu_line / hu_no / hu_label / hier and measures hu_qty / hu_val were added before (same session).
Login via env PE/PP or prompt. Backup next to script."""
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
need = {"hu_line", "hu_no", "hu_label", "hier"} - {d["key"] for d in ds["dimensions"]}
assert not need, f"dataset dims missing: {need}"
# re-save so the BI cache sees the new view text
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))

rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_hu_drill.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
sinv = next(v for v in page["visuals"] if v["id"] == "sinv")
rows = ["hu_line", "hu_no", "hier"]
shu = {
    "id": "shu", "type": "table",
    "title": "HU detail - click > on a line to open its HUs, then > on a HU for its product hierarchy (pick a Store above first). "
             "Lines: 1 Grt Stock (store SLoc 0005 HUs), 2/3 DH24-PRD / DW01-PRD (RDC PRD HUs for the store), 4/5 ST_HUB_PRD fresh / GRT (hub PRD HUs for the store). "
             "HU QTY in pcs, HU VALUE in Rs; HU Aging = days (0005: since packed, RDC PRD: since HU created, hub PRD: since hub GRC).",
    "dims": rows,
    "measures": ["hu_qty", "hu_val", "prd_hu", "prd_age"],
    "x": 0, "y": sinv["y"] + sinv["h"], "w": 12, "h": 14, "limit": 5000,
    "tree": {"rows": rows, "sort": {"by": "hu_line", "dir": "asc"}, "choices": rows, "rowLabels": {"hu_no": "hu_label"}},
}
page["visuals"] = [v for v in page["visuals"] if v["id"] != "shu"] + [shu]
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))

f = page["filters"] + [{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}]
for dims, extra in ((["hu_line"], []),
                    (["hu_no", "hu_label"], [{"dim": "hu_line", "op": "in", "values": ["1 Grt Stock (SLoc 0005)"]}]),
                    (["hier"], [{"dim": "hu_line", "op": "in", "values": ["1 Grt Stock (SLoc 0005)"]}])):
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dims, "measures": shu["measures"], "filters": f + extra, "limit": 5000})
    rws = x.json().get("data", {}).get("rows", []) if x.ok else []
    print(dims, x.status_code, len(rws), "rows")
    for r in rws[:4]:
        print("   ", r)
    if not x.ok:
        print(x.text[:800])
