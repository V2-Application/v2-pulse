"""User 13-11: deleted DOs back on DO dashboard 35618bfb, 'Deleted DO qty' separate from SAP DO qty and kept out of the
difference (Diff = Allocation - SAP DO qty - Deleted DO qty). Edits live dataset / dashboard. Run with env PE / PP."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DS, DID = "wm_zstodo5_do", json.load(open(os.path.join(HERE, "pulse_dash_ids.json")))["do"]
DIFF = "Diff: Allocation - SAP DO - Deleted DO"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
have = {m["key"] for m in ds["measures"]}
for key, label, col in (("del_qty", "Deleted DO qty", "DELETED_QTY"), ("art_del", "Deleted DO qty (article)", "ART_DELETED_QTY")):
    if key not in have:
        ds["measures"].append({"key": key, "label": label, "agg": "sum", "col": col, "format": "num", "time_agg": "sum"})
for m in ds["measures"]:
    if m["key"] == "alloc_gap":
        m["label"] = DIFF
    if m["key"] == "deleted":
        m["label"] = "DOs deleted"
print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:100])

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_nodeletedqty.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    vis = p["visuals"]
    for v in vis:
        ms = v["measures"]
        if v["type"] == "kpi":
            if ms == ["alloc_gap"]:
                v["title"] = DIFF
            continue
        for after, new in (("do_qty", "del_qty"), ("art_do", "art_del")):
            if after in ms and new not in ms and len(ms) < 20:
                ms.insert(ms.index(after) + 1, new)
    ids = {v["id"] for v in vis}
    if p["id"] == "p1" and "kdq" not in ids:          # row 2: created, failed, deleted, deleted qty, PGI done, PGI pending
        k = {v["id"]: v for v in vis}
        y2, h = k["k2"]["y"], k["k2"]["h"]
        vis.insert(vis.index(k["k3"]) + 1, {"id": "kdel", "type": "kpi", "title": "DOs deleted", "dims": [],
                                             "measures": ["deleted"], "x": 4, "y": y2, "w": 2, "h": h})
        vis.insert(vis.index(k["k3"]) + 2, {"id": "kdq", "type": "kpi", "title": "Deleted DO qty", "dims": [],
                                             "measures": ["del_qty"], "x": 6, "y": y2, "w": 2, "h": h})
        for vid, x in (("k2", 0), ("k3", 2), ("k5", 8), ("k6", 10)):
            k[vid].update(x=x, w=2)
    if p["id"] == "p8" and "a7" not in ids:            # article tab: deleted qty tile next to the status table
        a = {v["id"]: v for v in vis}
        st = a["as"]
        vis.insert(vis.index(st), {"id": "a7", "type": "kpi", "title": "Deleted DO qty", "dims": [],
                                   "measures": ["art_del"], "x": 0, "y": st["y"], "w": 2, "h": a["a1"]["h"]})
        st.update(x=2, w=10)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:100])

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
            print("FAIL", p["id"], v["id"], r.text[:200] if r is not None else "")
        elif v["type"] == "kpi" and p["id"] in ("p1", "p8"):
            print(p["id"], v["id"], v["title"], r.json()["data"]["rows"])
print("visuals ok", ok, "fail", bad)
