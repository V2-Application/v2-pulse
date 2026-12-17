"""03-12-2026: Store Inventory tab (page p_store, table sinv) on Inventory Summary 05fa15fe - append HU Count (prd_hu)
and HU Aging (prd_age) columns. Values only on HU lines: Grt Stock (0005), DH24-PRD, DW01-PRD, ST_HUB_PRD, ST_HUB_PRD (GRT)
(rows from PULSE.INV_STORE_SLOC_HU_DAY in V_BI_INV_LOC_FMT_ROWS16). Login via env PE/PP or prompt. Backup next to script."""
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
keys = {m["key"]: m for m in ds["measures"]}
print("dataset measures:", {k: (keys[k]["label"], keys[k]["col"], keys[k]["agg"]) for k in ("prd_hu", "prd_age") if k in keys})
assert "prd_hu" in keys and "prd_age" in keys, "prd_hu / prd_age measures missing in dataset"
# re-save dataset (same body) so the BI cache picks up the new view rows
print("dataset resave", pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}))

rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_store_hu_cols.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = next(x for x in page["visuals"] if x["id"] == "sinv")
v["measures"] = [m for m in v["measures"] if m not in ("prd_hu", "prd_age")] + ["prd_hu", "prd_age"]
if "HU Count" not in v["title"]:
    v["title"] += (" HU Count / HU Aging (days, average per HU) only on HU lines: Grt Stock (store 0005 HUs, aging = days since packed), "
                   "DH24-PRD / DW01-PRD (RDC PRD HUs for the store, days since HU created), ST_HUB_PRD / ST_HUB_PRD (GRT) (hub PRD HUs for the store, days since hub GRC).")
body["definition"] = d
print("dashboard", pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))

q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": page["filters"] + [{"dim": "row_no", "op": "in", "values": ["1040", "1110", "1120", "1140", "1145", "1010"]}], "limit": 20}
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print("query", x.status_code)
try:
    for row in x.json().get("data", x.json()).get("rows", []):
        print("  ", row[:6], "HU:", row[-2:])
except Exception:
    print(x.text[:1500])
