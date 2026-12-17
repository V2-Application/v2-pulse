"""08-12-2026 user: STORE GRC (store receiving) status against HU and invoice on HUB DISPATCH dashboard 545296f1 ?page=3.
Columns from PULSE.V_WM_HUB_DISPATCH_HU (hub_dispatch_store_grc.sql). Env PE / PP."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DID, DS = "545296f1-2496-46a4-8b66-13360b0983c3", "wm_hub_dispatch"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ms = {m["key"]: m for m in ds["measures"]}
for key, label, col, agg in (("grc_hus", "HUs store GRC done", "GRC_DONE_HU", "count_distinct"),
                             ("pend_hus", "HUs store GRC pending", "GRC_PEND_HU", "count_distinct"),
                             ("grc_qty", "Store GRC qty", "STORE_GRC_QTY", "sum"),
                             ("grc_pend_qty", "Store GRC pending qty", "STORE_GRC_PEND_QTY", "sum"),
                             ("grc_val", "Store GRC value", "STORE_GRC_VALUE", "sum"),
                             ("grc_pend_val", "Store GRC pending value", "STORE_GRC_PEND_VALUE", "sum"),
                             ("grc_days", "Days gate exit to store GRC", "DAYS_EXIT_TO_GRC", "avg"),
                             ("grc_pend_days", "Days pending (since gate exit)", "GRC_PEND_DAYS", "max")):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": "num", "time_agg": "sum"}
    if key in ms:
        ms[key].update(m)
    else:
        ds["measures"].append(m)
dk = {d["key"] for d in ds["dimensions"]}
for key, col, label in (("grc_status", "STORE_GRC_STATUS", "Store GRC status (HU)"),
                        ("inv_grc_status", "INV_GRC_STATUS", "Store GRC status (invoice)"),
                        ("grc_date", "STORE_GRC_DT", "Store GRC date"),
                        ("grc_time", "STORE_GRC_TIME", "Store GRC time"),
                        ("grc_doc", "STORE_GRC_DOC", "Store GRC doc"),
                        ("grc_ageing", "GRC_PEND_AGEING", "Store GRC pending ageing")):
    if key not in dk:
        ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": "Store GRC", "label": label})
print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:100])

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, "backup_dash_545296f1_nostoregrc.json"), "w"), indent=1)
p3 = next(p for p in rep["definition"]["pages"] if p["id"] == "p3")
keep = {v["id"]: v for v in p3["visuals"]}
NEW = ("hk4", "hk5", "hg1", "hg2", "hg3")
for v in list(keep):
    if v in NEW:
        keep.pop(v)


def kpi(i, t, m, x, y, w=2):
    return {"id": i, "type": "kpi", "title": t, "dims": [], "measures": [m], "x": x, "y": y, "w": w, "h": 3}


# row 0: 4 KPIs + last refreshed (existing, w=2 each => x 0..8 + lastref 10); add a 2nd KPI row for store GRC
vis = [keep[i] for i in ("hk0", "hk1", "hk2", "hk3", "lastref_p3") if i in keep]
vis += [kpi("hk4", "HUs store GRC done", "grc_hus", 0, 3, 3), kpi("hk5", "HUs store GRC pending", "pend_hus", 3, 3, 3),
        kpi("hk6", "Store GRC pending qty", "grc_pend_qty", 6, 3, 3), kpi("hk7", "Store GRC pending value", "grc_pend_val", 9, 3, 3)]
vis.append({"id": "hg1", "type": "table", "title": "Store GRC status - invoice wise (hub -> store invoice)",
            "dims": ["exit_date", "hub_code", "store_code", "st_inv", "inv_grc_status"],
            "measures": ["hus", "grc_hus", "pend_hus", "qty", "grc_qty", "grc_pend_qty", "value"],
            "limit": 5000, "sort": {"by": "pend_hus", "dir": "desc"}, "x": 0, "y": 6, "w": 12, "h": 9})
h1 = keep["h1"]
h1.update(title="HU wise - invoices + store GRC", dims=["hu", "ext_hu", "store_code", "dc_inv", "st_inv", "grc_status",
                                                         "grc_date", "grc_time", "grc_doc", "grc_ageing"],
          measures=["qty", "grc_qty", "grc_pend_qty", "value"], y=15, h=10, limit=5000)
h2 = keep["h2"]
h2.update(y=25)
vis += [h1, h2]
vis.append({"id": "hg2", "type": "table", "title": "Store GRC pending - store wise (ageing since gate exit)",
            "dims": ["hub_code", "store_code", "store", "grc_ageing"],
            "measures": ["pend_hus", "grc_pend_qty", "grc_pend_val", "grc_pend_days"],
            "limit": 5000, "sort": {"by": "pend_hus", "dir": "desc"}, "x": 0, "y": 34, "w": 12, "h": 8})
p3["visuals"] = vis
sl = [s["dim"] for s in p3.get("slicers", [])]
for d in ("grc_status", "inv_grc_status", "grc_ageing"):
    if d not in sl:
        p3.setdefault("slicers", []).append({"dim": d})
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:100])

ok = bad = 0
for v in p3["visuals"]:
    b = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 50)}
    if v.get("sort"):
        b["sort"] = v["sort"]
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b, timeout=180)
    good = r.status_code == 200 and r.json().get("ok", True)
    ok += good
    bad += not good
    print(v["id"], "OK" if good else "FAIL " + r.text[:200], r.json()["data"]["rows"][:2] if good else "")
print("visuals ok", ok, "fail", bad)
