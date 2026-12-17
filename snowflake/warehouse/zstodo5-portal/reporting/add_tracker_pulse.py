"""User 08-12: page 8 (p11) of DO dashboard 35618bfb becomes the full tracker
Uploaded Excel qty -> Portal DO qty -> SAP DO qty (live), with stage-wise gap reasons; p12 = same at article level.
Columns TRK_* / TRK_STAGE come from PULSE.V_WM_ZSTODO5_DO_BI (stodo_pulse_views.sql). Env PE / PP."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DS, DID = "wm_zstodo5_do", json.load(open(os.path.join(HERE, "pulse_dash_ids.json")))["do"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_dataset_wm_zstodo5_do_notracker.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ms = {m["key"]: m for m in ds["measures"]}
NEW_M = (("alloc_qty", "Uploaded Excel qty", "ALLOC_QTY"),
         ("trk_xp", "Diff: Excel - Portal DO", "TRK_XL_PORTAL_DIFF"),
         ("trk_ps", "Diff: Portal DO - SAP DO", "TRK_PORTAL_SAP_DIFF"),
         ("trk_xs", "Diff: Excel - SAP DO", "TRK_XL_SAP_DIFF"),
         ("trk_sf", "Portal DO > SAP: failed (DO not created)", "TRK_SAP_FAILED_QTY"),
         ("trk_del", "Portal DO > SAP: DO deleted in SAP", "TRK_SAP_DELETED_QTY"),
         ("trk_less", "Portal DO > SAP: SAP DO qty less", "TRK_SAP_LESS_QTY"),
         ("rsn_ns", "Excel > Portal: no stock in pick bins", "RSN_NO_STOCK"),
         ("rsn_np", "Excel > Portal: below min DO size / pack", "RSN_BELOW_MIN"),
         ("rsn_nt", "Excel > Portal: not sent to SAP", "RSN_NOT_SENT"))
for key, label, col in NEW_M:
    if key in ms:
        ms[key].update(label=label, col=col)
    else:
        ds["measures"].append({"key": key, "label": label, "agg": "sum", "col": col, "format": "num", "time_agg": "sum"})
if not any(d["key"] == "trk_stage" for d in ds["dimensions"]):
    ds["dimensions"].append({"col": "TRK_STAGE", "key": "trk_stage", "type": "text", "group": "DO",
                             "label": "Tracker stage (Excel > Portal DO > SAP DO)"})
print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:100])

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_notracker.json"), "w"), indent=1)
pages = rep["definition"]["pages"]
idx = {p["id"]: i for i, p in enumerate(pages)}

SL = [{"dim": d} for d in ("post_month", "post_day", "batch", "day_flag", "dc", "hub", "store", "trk_stage")]


def kpi(i, t, m, x, w=2):
    return {"id": i, "type": "kpi", "title": t, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": 3}


def tab(i, t, dims, mss, y, h, sort=None, totals=True):
    v = {"id": i, "type": "table", "title": t, "dims": dims, "measures": mss, "limit": 5000,
         "sort": {"by": sort or mss[-1], "dir": "desc"}, "x": 0, "y": y, "w": 12, "h": h}
    if not totals:
        v["totals"] = False
    return v


FLOW = ["alloc_qty", "rsn_ns", "rsn_np", "rsn_nt", "trk_xp", "plan_qty", "trk_sf", "trk_del", "trk_less", "trk_ps",
        "do_qty", "trk_xs"]
p11 = {"id": "p11", "name": "Tracker: Excel > Portal DO > SAP DO",
       "filters": [{"op": "in", "dim": "row_type", "values": ["DO"]}], "slicers": SL, "visuals": [
    kpi("tk1", "Uploaded Excel qty", "alloc_qty", 0), kpi("tk2", "Portal DO qty", "plan_qty", 2),
    kpi("tk3", "SAP DO qty (live)", "do_qty", 4), kpi("tk4", "Diff: Excel - Portal DO", "trk_xp", 6),
    kpi("tk5", "Diff: Portal DO - SAP DO", "trk_ps", 8), kpi("tk6", "Diff: Excel - SAP DO", "trk_xs", 10),
    tab("twf", "Qty flow: Excel uploaded > (less reasons) > Portal DO > (less reasons) > SAP DO",
        [], FLOW, 3, 3, totals=False),
    tab("tst", "Stage-wise", ["trk_stage"], ["dos", "stores", "alloc_qty", "plan_qty", "do_qty", "trk_xp", "trk_ps",
                                            "trk_xs"], 6, 5, sort="alloc_qty"),
    tab("tbt", "Batch-wise tracker (Excel upload file)", ["post_day", "batch", "dc"], ["dos"] + FLOW, 11, 7,
        sort="alloc_qty"),
    tab("tsr", "Store-wise tracker", ["dc", "hub", "store"], ["dos"] + FLOW, 18, 8),
    tab("tdl", "DO-wise tracker (largest Excel - SAP DO diff first)",
        ["post_day", "batch", "dc", "store", "portal_do", "sap_do", "trk_stage", "sap_message"],
        ["alloc_qty", "plan_qty", "do_qty", "trk_xp", "trk_ps", "trk_xs"], 26, 12)]}
p12 = {"id": "p12", "name": "Tracker (article)",
       "filters": [{"op": "in", "dim": "row_type", "values": ["ARTICLE"]}], "slicers": SL + [{"dim": "maj_cat"}],
       "visuals": [
    kpi("ta1", "Uploaded Excel qty", "alloc_qty", 0), kpi("ta2", "Portal DO qty", "art_plan", 2),
    kpi("ta3", "SAP DO qty (live)", "art_do", 4), kpi("ta4", "Diff: Excel - Portal DO", "trk_xp", 6),
    kpi("ta5", "Diff: Portal DO - SAP DO", "trk_ps", 8), kpi("ta6", "Diff: Excel - SAP DO", "trk_xs", 10),
    tab("tas", "Stage-wise (article lines)", ["trk_stage"], ["art_n", "alloc_qty", "art_plan", "art_do", "trk_xp",
                                                          "trk_ps", "trk_xs"], 3, 5, sort="alloc_qty"),
    tab("tam", "Major category-wise", ["maj_cat"], ["alloc_qty", "art_plan", "art_do", "trk_xp", "trk_ps", "trk_xs"],
        8, 7, sort="alloc_qty"),
    tab("tal", "Article lines (gaps first; 5,000-row cap - filter batch/store or export master wm-zstodo5-do-art)",
        ["post_day", "batch", "dc", "store", "article", "article_desc", "maj_cat", "portal_do", "sap_do", "trk_stage",
         "reduction_reason"], ["alloc_qty", "art_plan", "art_do", "trk_xp", "trk_ps", "trk_xs"], 15, 14)]}
pages[idx["p11"]] = p11
pages[idx["p12"]] = p12
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:100])

# verify every tracker visual
ok = bad = 0
for p in (p11, p12):
    for v in p["visuals"]:
        b = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100),
             "filters": p["filters"]}
        if v.get("sort"):
            b["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b, timeout=180)
        good = r.status_code == 200 and r.json().get("ok", True)
        ok += good
        bad += not good
        if not good:
            print("FAIL", p["id"], v["id"], r.text[:200])
        elif v["type"] == "kpi" or v["id"] in ("twf", "tst"):
            print(p["id"], v["id"], r.json()["data"]["rows"][:8])
print("tracker visuals ok", ok, "fail", bad)
