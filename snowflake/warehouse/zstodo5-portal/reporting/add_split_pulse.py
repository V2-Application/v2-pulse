"""User 13-11: split deliveries (VLSPS at DW01 loading) on DO dashboard 35618bfb. SAP DO qty = portal DO + its split
deliveries; new measures split qty / PGI qty / DOs partly PGI, dims split deliveries / split by; PGI pending page also
shows PARTLY PGI. Edits live dataset / dashboard. Run with env PE / PP."""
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
hm, hd = {m["key"] for m in ds["measures"]}, {d["key"] for d in ds["dimensions"]}
for key, label, agg, col in (("split_qty", "Split delivery qty (moved at loading)", "sum", "SPLIT_QTY"),
                             ("orig_qty", "Qty left on portal DO", "sum", "ORIG_DO_QTY"),
                             ("pgi_qty", "PGI qty", "sum", "PGI_QTY"),
                             ("pgi_part", "DOs partly PGI", "sum", "PGI_PARTLY_CNT")):
    if key not in hm:
        ds["measures"].append({"key": key, "label": label, "agg": agg, "col": col, "format": "num", "time_agg": "sum"})
for col, key, label in (("SPLIT_DOS", "split_dos", "Split deliveries"), ("SPLIT_BY", "split_by", "Split by (user)")):
    if key not in hd:
        ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": "DO", "label": label})
for m in ds["measures"]:
    if m["key"] == "do_qty":
        m["label"] = "SAP DO qty (incl. split deliveries)"
    if m["key"] == "pgi_pend":
        m["label"] = "PGI pending (incl. partly)"
print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:100])

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_nosplit.json"), "w"), indent=1)
for p in rep["definition"]["pages"]:
    for f in p.get("filters", []):
        if f["dim"] == "pgi_status" and f["values"] == ["PGI PENDING"]:
            f["values"] = ["PGI PENDING", "PARTLY PGI"]
    for v in p["visuals"]:
        if v["type"] == "kpi":
            continue
        ms, ds_ = v["measures"], v["dims"]
        if "do_qty" in ms and "split_qty" not in ms and len(ms) <= 17:
            i = ms.index("do_qty") + 1
            ms[i:i] = ["split_qty", "pgi_qty"]
        if v["id"] in ("det", "gl") and "split_dos" not in ds_:
            i = ds_.index("sap_do") + 1
            ds_[i:i] = ["split_dos", "split_by"]
        if v["id"] in ("day", "bat", "st", "res") and "pgi_part" not in ms and "pgi_pend" in ms and len(ms) < 20:
            ms.insert(ms.index("pgi_pend") + 1, "pgi_part")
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
        elif v["type"] == "kpi" and p["id"] in ("p1", "p5"):
            print(p["id"], v["id"], v["title"], r.json()["data"]["rows"])
print("visuals ok", ok, "fail", bad)
