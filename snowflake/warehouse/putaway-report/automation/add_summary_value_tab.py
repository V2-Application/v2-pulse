"""GRC vs Putaway dashboard 2d5dcb88 (user 18-11-2026: 'add a new tab of summary, remove the article number' + 'add the value also').
1. dataset wm_grc_vs_putaway: value measures from PULSE.V_WM_GRC_VS_PUTAWAY_LINES (*_VALUE = qty x RATE;
   vendor = PO net price, store GRT = RDC MAP; GOLD.GRC_PUTAWAY_RATE)
2. tab p2 (?page=1, crate pending lines): + Pending value column
3. new tab 'sm' 'Summary - crate pending (no article)' right after p2 (?page=2): same page filter as p2,
   KPIs incl. pending value, RDC x ageing summary, crate-level table without article.
Re-runnable. Env PE / PP (Pulse login, never stored)."""
import sys, json, copy
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
S, B = pulse.s, pulse.B
DASH = "2d5dcb88-68b7-4289-9d78-394909d54944"
DS = "wm_grc_vs_putaway"

# ---- 1 dataset measures
ds = next(d for d in S.get(B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
json.dump(ds, open("backup_dataset_wm_grc_vs_putaway_20261118.json", "w"), indent=1, default=str)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
NEW = [dict(key="grc_val", label="GRC value", agg="sum", col="GRC_VALUE", format="inr", time_agg="sum"),
       dict(key="scan_val", label="Scan value", agg="sum", col="SCAN_VALUE", format="inr", time_agg="sum"),
       dict(key="put_val", label="Putaway value", agg="sum", col="PUTAWAY_VALUE", format="inr", time_agg="sum"),
       dict(key="pend_val", label="Pending value", agg="sum", col="PENDING_VALUE", format="inr", time_agg="sum")]
have = {m["key"] for m in ds["measures"]}
ds["measures"] += [m for m in NEW if m["key"] not in have]
r = S.put(B + f"/api/v1/admin/bi/datasets/{DS}", json=ds)
print("dataset", r.status_code, r.text[:150]); r.raise_for_status()
meas = {m["key"] for m in ds["measures"]}

# ---- 2 + 3 dashboard
rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
json.dump(rep, open("backup_dash_2d5dcb88_summary_20261118.json", "w"), indent=1, default=str)
pages = rep["definition"]["pages"]
p2 = next(p for p in pages if p["id"] == "p2")
for v in p2["visuals"]:
    if v["id"] == "po1" and "pend_val" not in v["measures"]:
        v["measures"].insert(v["measures"].index("pend_qty") + 1, "pend_val")

pages[:] = [p for p in pages if p["id"] != "sm"]
kpi = lambda i, x, w, title, m: dict(id=i, type="kpi", title=title, dims=[], measures=[m], x=x, y=0, w=w, h=3)
vis = [kpi("smk0", 0, 3, "Crates pending", "crates_pend"),
       kpi("smk1", 3, 3, "POs with pending crates", "po_count"),
       kpi("smk2", 6, 2, "Pending qty", "pend_qty"),
       kpi("smk3", 8, 2, "Pending value", "pend_val")]
if "refreshed_at" in meas:
    vis.append(dict(id="lastref_sm", type="table", title="Last refreshed", dims=[], measures=["refreshed_at"],
                    totals=False, x=10, y=0, w=2, h=3))
vis += [dict(id="sm1", type="table", title="RDC x ageing - pending crates, qty and value",
             dims=["rdc", "ageing_bucket"], measures=["crates_pend", "po_count", "pend_qty", "pend_val", "max_age"],
             sort={"by": "rdc", "dir": "asc"}, limit=200, x=0, y=3, w=12, h=6),
        dict(id="sm2", type="table", title="Crate pending summary (no article) - latest 5,000 in the filter",
             dims=["grc_date", "rdc", "po", "ge_doc", "grc_no", "crate", "scanned_by", "ageing_bucket"],
             measures=["grc_qty", "scan_qty", "pend_qty", "pend_val", "max_age"],
             sort={"by": "grc_date", "dir": "desc"}, limit=5000, x=0, y=9, w=12, h=14)]
sm = dict(id="sm", name="Summary - crate pending (no article)",
          slicers=[copy.deepcopy(s) for s in p2.get("slicers", []) if s["dim"] != "article"],
          filters=copy.deepcopy(p2.get("filters", [])), visuals=vis)
pages.insert(pages.index(p2) + 1, sm)
print("pages:", [(i, p["id"], p["name"]) for i, p in enumerate(pages)])

body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
body["definition"] = rep["definition"]
r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body)
print("dashboard", r.status_code, r.text[:150]); r.raise_for_status()

# ---- check every visual of the touched tabs
ok = 0
for p in (p2, sm):
    for v in p["visuals"]:
        q = S.post(B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"],
                   "filters": p.get("filters", []), "limit": 3, **({"sort": v["sort"]} if v.get("sort") else {})},
                   timeout=240)
        ok += q.ok
        print(p["id"], v["id"], q.status_code, (q.json()["data"]["rows"][:2] if q.ok else q.text[:200]))
print(f"{ok}/{len(p2['visuals']) + len(sm['visuals'])} visuals OK")
