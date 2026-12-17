"""03-12-2026: Store Inventory (p_store / sinv) - row click -> pop-up HU detail (Nikhil's pulse-drill.js, "drill" block).
Only HU lines are clickable (HU Count > 0): Grt Stock (0005), DH24-PRD, DW01-PRD, ST_HUB_PRD, ST_HUB_PRD (GRT).
Detail: HU | created date, Seg/Div/Sub Div/Maj Cat, HU QTY, HU VALUE, HU Aging. Backup next to script. Tests the SLoc 5 query for HA10."""
import os, sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
bk = "backup_dash_05fa_pre_drill_popup.json"
if not os.path.exists(bk):
    json.dump(rep, open(bk, "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = next(x for x in page["visuals"] if x["id"] == "sinv")
v["drill"] = {
    "title": "HU detail - {sloc_desc}",
    "when": [{"measure": "prd_hu", "gt": 0}, {"dim": "hu_no", "notNull": True}],   # HU lines only; drop the line's own blank row
    "dims": ["hu_label", "hier"],
    "measures": ["hu_qty", "hu_val", "prd_age"],
    "passFilters": True,
    "rowDims": ["row_no"],
    "sort": {"by": "hu_val", "dir": "desc"},
    "limit": 5000,
}
t = v["title"].split(" Click a HU line")[0]
v["title"] = t + " Click a HU line (Grt Stock / DH24-PRD / DW01-PRD / ST_HUB_PRD / ST_HUB_PRD (GRT)) for its HU list in a pop-up."
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
chk = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]["definition"]
sv = next(x for p in chk["pages"] if p["id"] == "p_store" for x in p["visuals"] if x["id"] == "sinv")
print("drill saved:", json.dumps(sv.get("drill")))

store = [{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}, {"dim": "date", "op": "in", "values": ["2026-12-02"]}]
# 1) main table: which rows are clickable (prd_hu > 0)
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": page["filters"] + store, "limit": 100})
j = x.json()["data"]; keys = [c if isinstance(c, str) else c["key"] for c in j["columns"]]
ih = keys.index("prd_hu")
print("HA10 clickable lines:", [(r[0], r[5], r[ih]) for r in j["rows"] if (r[ih] or 0) > 0])
# 2) the pop-up query for SLoc 5 (row_no 1040), as pulse-drill.js sends it
dr = v["drill"]
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": dr["dims"] + ["hu_no"], "measures": dr["measures"],
    "filters": page["filters"] + store + [{"dim": "row_no", "op": "in", "values": ["1040"]}], "limit": 5000})
rows = [r for r in (x.json()["data"]["rows"] if x.ok else []) if r[2] is not None]  # hu_no notNull, as the pop-up drops them
print("SLoc 5 pop-up:", x.status_code, len(rows), "rows,", len({r[0] for r in rows}), "HUs, qty", round(sum(r[3] or 0 for r in rows)), "value", round(sum(r[4] or 0 for r in rows)))
for r in sorted(rows, key=lambda r: -(r[4] or 0))[:5]:
    print("   ", r)
if not x.ok: print(x.text[:500])
