"""02-12: Inventory Summary (05fa15fe) tab 1 table afmt - PRD lines (FRK/KOL/BNGLR-PRD, ROW_NO 005xP) now carry
qty/value from BRONZE.ZWM_PRD_DATE1 (view V_BI_INV_LOC_FMT_ROWS12). Add 2 measures at the END of the table:
  prd_hu  = count distinct PRD_HU        (HU count)
  prd_age = avg PRD_HU_AGE_D              (average HU aging, days)
afmt is at the Pulse max of 20 measures, so the two always-empty measures hu_q (HU_Q_K) and age_q (OVER_AGE_K)
are taken off this table (they stay in the dataset). Login via env PE/PP. Backups written next to this script."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
NEW = [{"agg": "count_distinct", "col": "PRD_HU", "key": "prd_hu", "label": "PRD HU CNT", "format": "count", "time_agg": "last"},
       {"agg": "avg", "col": "PRD_HU_AGE_D", "key": "prd_age", "label": "PRD HU AVG AGING (DAYS)", "format": "num", "time_agg": "last"}]

ds = [d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == "inv_loc_fmt_rows"][0]
json.dump(ds, open("backup_ds_inv_loc_fmt_rows_pre_prd_hu.json", "w"), indent=1, default=str)
ds["measures"] = [m for m in ds["measures"] if m["key"] not in ("prd_hu", "prd_age")] + NEW
r = pulse.call("PUT", "/api/v1/admin/bi/datasets/inv_loc_fmt_rows", {k: v for k, v in ds.items() if k not in ("reports", "updated_at")})
print("dataset", json.dumps(r, default=str)[:400])
try:
    print("mart", pulse.call("PUT", "/api/v1/admin/bi/mart/datasets/inv_loc_fmt_rows", {"serve": False}))
except Exception as e:
    print("mart skip", e)

rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_05fa_pre_prd_hu.json", "w"), indent=1, default=str)
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
afmt = None
for p in d["pages"]:
    for v in p["visuals"]:
        if v["id"] == "afmt":
            v["measures"] = [m for m in v["measures"] if m not in ("hu_q", "age_q", "prd_hu", "prd_age")] + ["prd_hu", "prd_age"]
            afmt = (p, v)
            print("afmt measures", len(v["measures"]), v["measures"])
body["definition"] = d
r = pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body)
print("dashboard", json.dumps(r, default=str)[:400])

p, v = afmt
q = {"dataset": "inv_loc_fmt_rows", "dims": v["dims"], "measures": v["measures"],
     "filters": p.get("filters", []) + [{"dim": "row_no", "op": "in", "values": ["0051", "0051P", "0053", "0053P", "0055", "0055P"]}],
     "limit": 50}
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
print("query", x.status_code)
try:
    for row in x.json().get("data", x.json()).get("rows", [])[:10]:
        print(row)
except Exception:
    print(x.text[:2000])
