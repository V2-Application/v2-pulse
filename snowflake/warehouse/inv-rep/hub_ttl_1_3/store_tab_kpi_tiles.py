"""07-12-2026: Store Inventory tab (page 2) - KPI tiles like the Inventory Summary tab, and RDC + hub in the table title.
Tiles read the STORE-layout TILE_* columns of V_BI_INV_LOC_FMT_ROWS16:
  t_cl  = TTL-STORE (0022), t_all = TTL-RDC (0025), t_po = TTL-HUB (0026), t_neg = negative closing of the three.
Login via env PE/PP (never stored). Re-runnable."""
import os, sys, json, copy
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"

rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_store_kpi_tiles.json", "w", encoding="utf-8"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
pages = d["pages"]
p0 = pages[0]
page = next(p for p in pages if p["name"].strip().lower().startswith("store inventory"))
tmpl = next(v for v in p0["visuals"] if v["type"] == "kpi")

TILES = [
    ("sk1", "t_cl", "TTL-STORE - store stock in CO-TTL (Rs Cr)"),
    ("sk2", "t_all", "TTL-RDC - all RDC lines (Rs Cr)"),
    ("sk3", "t_po", "TTL-HUB - all hub lines (Rs Cr)"),
    ("sk4", "t_neg", "Negative closing - stores + RDC + hub (Rs Cr)"),
]
if not any(v["id"] == "sk1" for v in page["visuals"]):
    for v in page["visuals"]:
        v["y"] = (v.get("y") or 0) + tmpl.get("h", 2)
    new = []
    for i, (vid, meas, title) in enumerate(TILES):
        t = copy.deepcopy(tmpl)
        t.update({"id": vid, "title": title, "measures": [meas], "x": i * 3, "y": 0, "w": 3})
        t.pop("filters", None)
        new.append(t)
    page["visuals"] = new + page["visuals"]

tab = next(v for v in page["visuals"] if v["type"] == "table" and v["id"] == "sinv")
tab["title"] = tab["title"].replace("store SLoc stock only", "stores, RDC (TTL-RDC) and hubs (TTL-HUB); Zone filter RDC / HUB")

body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))

f = list(page.get("filters") or []) + [{"dim": "date", "op": "in", "values": ["2026-12-06"]}]
for vid, meas, title in TILES:
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": [], "measures": [meas], "filters": f, "limit": 10})
    print(vid, title, "->", x.json().get("data", {}).get("rows"))
