"""03-12-2026: Inventory Summary (Pulse 05fa15fe) - new tab "Store Inventory" = store SLoc lines only, same template
(lines 0021 STORE-0001, 0022 TTL-STORE, 0023/0024 TTL-STORE-ACT/UPC, 1xxx ACT / 2xxx UPC SLoc lines, same SLoc names),
with Store filter (Plant hierarchy: Zone > Store) and Product hierarchy (Segment > Division > Sub Division > Maj Cat).

Snowflake side (already done): PULSE.INV_STORE_SLOC_DAY (SP_REFRESH_INV_STORE_SLOC, task TASK_REFRESH_INV_STORE_SLOC
after TASK_REFRESH_INV_LOC_FMT_ROWS) + view V_BI_INV_LOC_FMT_ROWS16 = ROWS15 + LAYOUT 'STORE' rows + ST_LABEL / ST_ZONE.

This script: dataset inv_loc_fmt_rows -> source ROWS16 + dims st_label / st_zone; dashboard gets page p_store.
Run:  python add_store_inventory_tab.py      (asks for emp code + V2 Parivar password; nothing is saved)
Backups are written next to this script. Re-runnable (replaces the page / dims if they already exist).
"""
import os, sys, json, getpass

if not os.environ.get("PE"):
    os.environ["PE"] = input("Pulse emp code (e.g. V23375): ").strip()
if not os.environ.get("PP"):
    os.environ["PP"] = getpass.getpass("V2 Parivar password (hidden): ")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402  (logs in on import)

os.chdir(os.path.dirname(os.path.abspath(__file__)))
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
DS = "inv_loc_fmt_rows"
OLD_SRC = "V2RETAIL.PULSE.V_BI_INV_LOC_FMT_ROWS15"
NEW_SRC = "V2RETAIL.PULSE.V_BI_INV_LOC_FMT_ROWS16"
NEW_DIMS = [
    {"col": "ST_ZONE", "key": "st_zone", "type": "text", "group": "Plant", "label": "Zone"},
    {"col": "ST_LABEL", "key": "st_label", "type": "text", "group": "Plant", "label": "Store"},
]

# ---- dataset ------------------------------------------------------------------------------------------
ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS][0]
json.dump(ds, open("backup_ds_inv_loc_fmt_rows_pre_store_tab.json", "w"), indent=1, default=str)
if ds["source_object"] not in (OLD_SRC, NEW_SRC):
    sys.exit(f"STOP: dataset source is {ds['source_object']}, expected {OLD_SRC} - someone changed it; check before switching.")
ds["source_object"] = NEW_SRC
ds["dimensions"] = [d for d in ds["dimensions"] if d["key"] not in ("st_zone", "st_label")] + NEW_DIMS
ds["description"] = (ds.get("description") or "").split(" | Store Inventory tab")[0] + \
    " | Store Inventory tab (03-12-2026): LAYOUT STORE rows = store SLoc lines per store (Store / Zone filter), 7 days, not by vendor."
r = pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")})
print("dataset", json.dumps(r, default=str)[:300])
try:
    print("mart", pulse.call("PUT", f"/api/v1/admin/bi/mart/datasets/{DS}", {"serve": False}))
except Exception as e:  # mart endpoint optional
    print("mart skip", e)

# ---- dashboard ----------------------------------------------------------------------------------------
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_store_tab.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
afmt = next(v for p in d["pages"] for v in p["visuals"] if v["id"] == "afmt")
# same columns / order as the Inventory Summary table; drop the ones that have no store-level source (always blank here)
NO_STORE_SRC = {"auto_mbq", "sale_mtd", "excess_a", "short_a", "int_pr", "auto_pr", "otb_4w", "otb_ssn", "prd_hu", "prd_age", "hu_q", "veh", "crf_q"}
meas = [m for m in afmt["measures"] if m not in NO_STORE_SRC]
page = {
    "id": "p_store",
    "name": "Store Inventory",
    "filters": [{"op": "in", "dim": "layout", "values": ["STORE"]}],
    "slicers": [{"dim": k} for k in ("date", "st_zone", "st_label", "segment", "division", "sub_division", "major_category", "row_level")],
    "visuals": [{
        "id": "sinv", "type": "table",
        "title": "Store Inventory - store SLoc stock only (Q in '000, values in Rs lakh). Same lines and SLoc names as Inventory Summary: "
                 "STORE-0001 / TTL-STORE (ACT + UPC) / TTL-STORE-ACT / TTL-STORE-UPC, then each store SLoc. CL_STK = SLocs MIS counts in COM, "
                 "OP_STK = all SLocs (as Inventory Summary). Pick a Store / Zone and the product hierarchy above; no store picked = all stores "
                 "(= Inventory Summary store lines). BGT-Q/BGT-V = MIS display plan of the store; EXCESS/SHORT = closing vs BGT-Q per line x Maj Cat. Last 7 days.",
        "dims": ["row_no", "row_level", "status", "st_stat", "loc", "sloc_desc"],
        "measures": meas,
        "x": 0, "y": 0, "w": 12, "h": 20, "limit": 1000,
        "sort": {"by": "row_no", "dir": "asc"}, "totals": False, "hiddenCols": ["row_no"],
    }],
}
d["pages"] = [p for p in d["pages"] if p["id"] != "p_store"] + [page]
body["definition"] = d
r = pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body)
print("dashboard", json.dumps(r, default=str)[:300])
idx = [p["id"] for p in d["pages"]].index("p_store")

# ---- check --------------------------------------------------------------------------------------------
v = page["visuals"][0]
for label, extra in (("all stores", []), ("one store", None)):
    if extra is None:
        vals = pulse.s.get(pulse.B + f"/api/v1/bi/datasets/{DS}/values", params={"dim": "st_label"}).json()
        vals = vals.get("data", vals)
        vals = vals.get("values", vals) if isinstance(vals, dict) else vals
        first = next((x if isinstance(x, str) else x.get("value") for x in vals if x), None)
        print("store slicer values:", len(vals), "first:", first)
        extra = [{"dim": "st_label", "op": "in", "values": [first]}]
    q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": page["filters"] + extra, "limit": 50}
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
    print("query", label, x.status_code)
    try:
        for row in (x.json().get("data", x.json()).get("rows", []))[:6]:
            print("  ", row)
    except Exception:
        print(x.text[:1500])
print(f"\nOpen: {pulse.B}/reports/dynamic/{DASH}?page={idx}")
