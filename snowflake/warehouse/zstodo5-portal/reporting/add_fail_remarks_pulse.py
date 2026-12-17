"""User 16-11: actual SAP failure remarks on the GAP dashboard (9e76d0b9) for user review.
View PULSE.V_WM_ZSTODO5_GAP gives SAP_FAIL_CATEGORY / SAP_FAIL_REMARK / SAP_FAIL_FLAG (reporting/fail_remarks.py,
loaded by load_stodo_report.py). Adds 3 dimensions to dataset wm_zstodo5_gap, the remark columns on the existing
gap-lines table(s), and a tab 'SAP failed - remarks'. Env PE / PP. Re-runnable."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DS, DID = "wm_zstodo5_gap", json.load(open(os.path.join(HERE, "pulse_dash_ids.json")))["gap"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_dataset_wm_zstodo5_gap_noremarks.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
dims = {d["key"]: d for d in ds["dimensions"]}
for key, col, label in (("sap_fail_flag", "SAP_FAIL_FLAG", "SAP failed?"),
                        ("sap_fail_category", "SAP_FAIL_CATEGORY", "SAP failure - actual cause"),
                        ("sap_fail_remark", "SAP_FAIL_REMARK", "SAP failure - remark (who / what / action)")):
    if key not in dims:
        ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": "SAP failure", "label": label})
print("dataset", str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:100])

by_col = {d["col"].upper(): d["key"] for d in ds["dimensions"]}
mby_col = {m["col"].upper(): m["key"] for m in ds["measures"] if m.get("col")}


def dk(*cols):
    return [by_col[c] for c in cols if c in by_col]


fail_m = mby_col["GAP_SAP_FAILED"]
alloc_m = mby_col.get("ALLOC_QTY")
print("dims", dk("RUN_DAY", "BATCH", "DC", "STORE", "PORTAL_DOS", "ARTICLE"), "fail measure", fail_m)

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_noremarks.json"), "w"), indent=1)
pages = [p for p in rep["definition"]["pages"] if p["id"] != "pfr"]

# existing gap-line tables: append the category + remark columns
for p in pages:
    for v in p["visuals"]:
        if v.get("type") == "table" and by_col.get("ARTICLE") in v.get("dims", []):
            for k in ("sap_fail_category", "sap_fail_remark"):
                if k not in v["dims"]:
                    v["dims"].append(k)

sl0 = next((p.get("slicers") for p in pages if p.get("slicers")), []) or []
SL = [s for s in sl0 if s.get("dim") != "sap_fail_category"] + [{"dim": "sap_fail_category"}]


def kpi(i, t, m, x, w=4):
    return {"id": i, "type": "kpi", "title": t, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": 3}


def tab(i, t, d, mss, y, h):
    return {"id": i, "type": "table", "title": t, "dims": d, "measures": mss, "limit": 5000,
            "sort": {"by": mss[-1], "dir": "desc"}, "x": 0, "y": y, "w": 12, "h": h}


pages.append({"id": "pfr", "name": "SAP failed - remarks",
              "filters": [{"op": "in", "dim": "sap_fail_flag", "values": ["SAP FAILED"]}], "slicers": SL, "visuals": [
    kpi("f1", "Qty not created - SAP failed", fail_m, 0),
    tab("fc", "Actual cause of SAP failure", ["sap_fail_category"], [fail_m], 3, 4),
    tab("fd", "Portal DO wise - actual remark (who / what emptied the bin, listing, action)",
        dk("RUN_DAY", "BATCH", "DC", "STORE", "PORTAL_DOS") + ["sap_fail_category", "sap_fail_remark"], [fail_m], 7, 10),
    tab("fl", "Article lines not created because the portal DO failed in SAP",
        dk("RUN_DAY", "BATCH", "DC", "STORE", "PORTAL_DOS", "ARTICLE", "MAJ_CAT") + ["sap_fail_category", "sap_fail_remark"],
        ([alloc_m] if alloc_m else []) + [fail_m], 17, 12)]})
rep["definition"]["pages"] = pages
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
print("dashboard", str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:100])
