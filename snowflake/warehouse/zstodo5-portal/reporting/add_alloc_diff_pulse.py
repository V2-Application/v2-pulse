"""User 12-11: 'allocation qty (Excel) vs SAP DO qty - difference qty' on DO dashboard 35618bfb.
Measure alloc_gap (ALLOC_GAP_QTY) relabelled, KPI tile on Summary + article / reasons tabs, column after SAP DO qty in
every table. Edits the live dataset / dashboard in place. Run with env PE / PP. Re-runnable."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DS, DID = "wm_zstodo5_do", json.load(open(os.path.join(HERE, "pulse_dash_ids.json")))["do"]
LABEL = "Diff: Allocation (Excel) - SAP DO qty"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
for m in ds["measures"]:
    if m["key"] == "alloc_gap":
        m["label"] = LABEL
print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:200])

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_noallocdiff.json"), "w"), indent=1)


def kpi(id_, x, y, w, h, title, m):
    return {"id": id_, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": y, "w": w, "h": h}


for p in rep["definition"]["pages"]:
    vis = p["visuals"]
    for v in vis:                                    # column right after the SAP DO qty column
        ms = v["measures"]
        if v["type"] == "kpi" or "alloc_qty" not in ms:
            continue
        if "alloc_gap" in ms:
            ms.remove("alloc_gap")
        after = next((m for m in ("do_qty", "art_do") if m in ms), None)
        if after and len(ms) < 20:
            ms.insert(ms.index(after) + 1, "alloc_gap")
    ids = {v["id"] for v in vis}
    if p["id"] == "p1" and "kd" not in ids:          # free slot x=8 in KPI row 1 (k1 ka kq k4 | kd | lastref)
        k4 = next(v for v in vis if v["id"] == "k4")
        vis.insert(vis.index(k4) + 1, kpi("kd", 8, k4["y"], 2, k4["h"], "Diff: Allocation - SAP DO", "alloc_gap"))
    if p["id"] == "p8" and "a6" not in ids:          # article tab: Articles tile -> diff tile
        a2 = next(v for v in vis if v["id"] == "a2")
        a2.update(id="a6", title="Diff: Allocation - SAP DO", measures=["alloc_gap"])
        # keep the order: DOs, Allocation, Portal DO, SAP DO, Diff
        a = {v["id"]: v for v in vis}
        for vid, x in (("a1", 0), ("a3", 2), ("a4", 4), ("a5", 6), ("a6", 8)):
            a[vid]["x"] = x
    if p["id"] == "p9":
        r6 = next(v for v in vis if v["id"] == "r6")
        if not any(v["id"] == "r7" for v in vis):
            for v in vis:                            # 7 tiles: shrink none, put diff on row 2 next to Last refreshed
                if v["id"].startswith("lastref"):
                    v.update(x=0, w=2)
            rr = next(v for v in vis if v["id"] == "rr")
            vis.insert(vis.index(r6) + 1, kpi("r7", 2, rr["y"], 2, r6["h"], "Diff: Allocation - SAP DO", "alloc_gap"))
            rr.update(x=4, w=8)
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:200])

ok = bad = 0
for p in rep["definition"]["pages"]:
    for v in p["visuals"]:
        if not any(m in v["measures"] for m in ("alloc_gap",)):
            continue
        b = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100),
             "filters": p.get("filters", [])}
        if v.get("sort"):
            b["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b, timeout=180)
        ok += r.status_code == 200
        bad += r.status_code != 200
        if r.status_code != 200:
            print(p["id"], v["id"], r.status_code, r.text[:200])
        elif v["type"] == "kpi":
            print(p["id"], v["id"], r.json().get("data", {}).get("rows"))
print("diff visuals ok", ok, "fail", bad)
