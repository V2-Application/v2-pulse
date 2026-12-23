"""User 14-11: add PORTAL DO QTY vs SAP DO QTY on DO dashboard 35618bfb.
SAP DO qty = live LIPS of the portal DO + its split deliveries (SAP_DO_QTY); diff = portal DO qty - SAP DO qty.
View PULSE.V_WM_ZSTODO5_DO_BI gives PORTAL_SAP_DIFF / ART_PORTAL_SAP_DIFF / PORTAL_SAP_STATUS.
Adds Summary tile + tabs p11 (DO level) and p12 (article lines with a difference). Env PE / PP."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DS, DID = "wm_zstodo5_do", json.load(open(os.path.join(HERE, "pulse_dash_ids.json")))["do"]
DIFF = "Diff: Portal DO - SAP DO"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_dataset_wm_zstodo5_do_noportalsap.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
ms = {m["key"]: m for m in ds["measures"]}
for key, label, col in (("do_qty", "SAP DO qty (live, incl. split deliveries)", "SAP_DO_QTY"),
                        ("art_do", "SAP DO qty (article, live)", "ART_DO_QTY"),
                        ("ps_diff", DIFF, "PORTAL_SAP_DIFF"),
                        ("art_ps_diff", DIFF + " (article)", "ART_PORTAL_SAP_DIFF")):
    if key in ms:
        ms[key].update(label=label, col=col)
    else:
        ds["measures"].append({"key": key, "label": label, "agg": "sum", "col": col, "format": "num", "time_agg": "sum"})
if not any(d["key"] == "portal_sap_status" for d in ds["dimensions"]):
    ds["dimensions"].append({"col": "PORTAL_SAP_STATUS", "key": "portal_sap_status", "type": "text", "group": "DO",
                             "label": "Portal DO vs SAP DO"})
print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:100])

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_noportalsap.json"), "w"), indent=1)
pages = [p for p in rep["definition"]["pages"] if p["id"] not in ("p11", "p12")]

p1 = next(p for p in pages if p["id"] == "p1")
p1["visuals"] = [v for v in p1["visuals"] if v["id"] != "ksap"]
p1["visuals"].append({"id": "ksap", "type": "kpi", "title": "SAP DO qty (live)", "dims": [], "measures": ["do_qty"],
                      "x": 10, "y": 0, "w": 2, "h": 3})

SL = [{"dim": d} for d in ("post_month", "post_day", "batch", "day_flag", "dc", "hub", "store", "portal_sap_status")]


def kpi(i, t, m, x, y=0, w=3):
    return {"id": i, "type": "kpi", "title": t, "dims": [], "measures": [m], "x": x, "y": y, "w": w, "h": 3}


def tab(i, t, dims, mss, y, h, sort=None):
    return {"id": i, "type": "table", "title": t, "dims": dims, "measures": mss, "limit": 5000,
            "sort": {"by": sort or mss[-1], "dir": "desc"}, "x": 0, "y": y, "w": 12, "h": h}


M = ["dos", "plan_qty", "do_qty", "ps_diff"]
pages.append({"id": "p11", "name": "Portal DO vs SAP DO", "filters": [{"op": "in", "dim": "row_type", "values": ["DO"]}],
              "slicers": SL, "visuals": [
    kpi("q1", "Portal DO qty", "plan_qty", 0), kpi("q2", "SAP DO qty (live, incl. split deliveries)", "do_qty", 3),
    kpi("q3", DIFF, "ps_diff", 6), kpi("q4", "Portal DOs", "dos", 9),
    tab("qs", "Portal DO vs SAP DO - status", ["portal_sap_status"], M, 3, 4),
    tab("qb", "Batch-wise portal DO qty vs SAP DO qty", ["post_day", "batch", "dc"], M, 7, 6),
    tab("qt", "Store-wise portal DO qty vs SAP DO qty", ["dc", "hub", "store"], M, 13, 8),
    tab("ql", "DO list - portal DO qty vs SAP DO qty (largest difference first)",
        ["post_day", "batch", "dc", "store", "portal_do", "sap_do", "portal_sap_status", "sap_message"],
        ["plan_qty", "do_qty", "ps_diff"], 21, 12)]})
pages.append({"id": "p12", "name": "Portal DO vs SAP DO (article)",
              "filters": [{"op": "in", "dim": "row_type", "values": ["ARTICLE"]},
                          {"op": "in", "dim": "portal_sap_status",
                           "values": ["SAP DO NOT CREATED (FAILED)", "SAP DO DELETED", "SAP DO LESS", "SAP DO MORE"]}],
              "slicers": SL, "visuals": [
    kpi("w1", "Portal DO qty (article)", "art_plan", 0, w=4), kpi("w2", "SAP DO qty (article)", "art_do", 4, w=4),
    kpi("w3", DIFF, "art_ps_diff", 8, w=4),
    tab("wl", "Article lines where SAP DO qty differs from portal DO qty",
        ["post_day", "batch", "dc", "store", "portal_do", "sap_do", "portal_sap_status", "article", "article_desc",
         "maj_cat"], ["art_plan", "art_do", "art_ps_diff"], 3, 14)]})
rep["definition"]["pages"] = pages
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:100])
