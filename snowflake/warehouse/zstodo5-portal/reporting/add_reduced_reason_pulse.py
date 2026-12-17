"""User 13-11 ("diff allocation vs SAP DO not correct"): new reason 'SAP DO reduced at picking' (RSN_DO_REDUCED =
portal DO qty - current SAP DO qty of DOs still in SAP; SAP cuts the delivery to the picked qty). Adds measure rsn_rd to
dataset wm_zstodo5_do, puts it in every reasons visual (p9) + a KPI tile, and tests all visuals. Run with env PE / PP."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DS, DID = "wm_zstodo5_do", json.load(open(os.path.join(HERE, "pulse_dash_ids.json")))["do"]

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
if not any(m["key"] == "rsn_rd" for m in ds["measures"]):
    ds["measures"].append({"key": "rsn_rd", "label": "Less: SAP DO reduced after creation (lines removed / short pick)", "agg": "sum",
                           "col": "RSN_DO_REDUCED", "format": "num", "time_agg": "sum"})
print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:120])

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_noreduced.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    if p["id"] != "p9":
        continue
    vis = p["visuals"]
    for v in vis:
        ms = v["measures"]
        if "rsn_dl" in ms and "rsn_rd" not in ms and len(ms) < 20:
            ms.insert(ms.index("rsn_dl") + 1, "rsn_rd")
    if not any(v["id"] == "r8" for v in vis):
        r7 = next(v for v in vis if v["id"] == "r7")
        rr = next(v for v in vis if v["id"] == "rr")
        vis.insert(vis.index(r7), {"id": "r8", "type": "kpi", "title": "Less: SAP DO reduced after creation (lines removed / short pick)", "dims": [],
                                   "measures": ["rsn_rd"], "x": 2, "y": r7["y"], "w": 2, "h": r7["h"]})
        r7["x"] = 4
        rr.update(x=6, w=6)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:120])

ok = bad = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        b = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100),
             "filters": p.get("filters", [])}
        if v.get("sort"):
            b["sort"] = v["sort"]
        r = None
        for _ in range(3):
            try:
                r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b, timeout=180)
                break
            except Exception as e:  # noqa: BLE001
                print("retry", p["id"], v["id"], type(e).__name__)
        good = r is not None and r.status_code == 200
        ok += good
        bad += not good
        if not good:
            print("FAIL", p["id"], v["id"], r.status_code if r is not None else "ERR", r.text[:200] if r is not None else "")
        elif v["type"] == "kpi" and p["id"] in ("p1", "p9"):
            print(p["id"], v["id"], v.get("title"), r.json()["data"]["rows"])
print("visuals ok", ok, "fail", bad)
