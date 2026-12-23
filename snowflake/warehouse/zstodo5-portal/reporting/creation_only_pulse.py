"""User 13-11: "do not check the PGI logic, I want only against allocation what STO, DO, TO created".
DO dashboard 35618bfb: qty = created at posting (STO + DO + TO), no PGI / split / deleted / live SAP DO qty.
Removes the PGI pending page and PGI / split / deleted columns, tiles and slicers. Edits live objects. Env PE / PP."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

DS, DID = "wm_zstodo5_do", json.load(open(os.path.join(HERE, "pulse_dash_ids.json")))["do"]
DIFF = "Diff: Allocation - Created qty"

ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
json.dump(ds, open(os.path.join(HERE, "backup_dataset_wm_zstodo5_do_pgi.json"), "w"), indent=1)
for k in ("reports", "updated_at"):
    ds.pop(k, None)
have = {m["key"] for m in ds["measures"]}
for key, label, agg, col in (("cre_qty", "STO / DO created qty", "sum", "CREATED_DO_QTY"),
                             ("to_cre_qty", "TO created qty", "sum", "TO_CREATED_QTY"),
                             ("sto_n", "STOs created", "sum", "STO_CREATED_CNT"),
                             ("to_n", "TOs created", "sum", "TO_CREATED_CNT"),
                             ("art_cre", "STO / DO created qty (article)", "sum", "ART_CREATED_QTY"),
                             ("art_to", "TO created qty (article)", "sum", "ART_TO_QTY"),
                             ("rsn_nt", "Less: not sent to SAP", "sum", "RSN_NOT_SENT")):
    if key not in have:
        ds["measures"].append({"key": key, "label": label, "agg": agg, "col": col, "format": "num", "time_agg": "sum"})
for m in ds["measures"]:
    if m["key"] == "alloc_gap":
        m["label"] = DIFF
    if m["key"] == "plan_qty":
        m["label"] = "Portal DO qty (planned)"
print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:100])

MREP = {"do_qty": "cre_qty", "art_do": "art_cre", "rsn_dl": "rsn_nt"}
MDROP = {"split_qty", "pgi_qty", "del_qty", "pgi_done", "pgi_pend", "pgi_pend_qty", "pgi_part", "deleted", "pend_days",
         "art_del", "rsn_rd", "orig_qty"}
DDROP = {"pgi_status", "pgi_day", "pgi_ageing", "split_dos", "split_by"}
TILES = {  # id -> (title, measure)
    "k4": ("STO / DO created qty", "cre_qty"), "kd": (DIFF, "alloc_gap"),
    "kdel": ("STOs created", "sto_n"), "kdq": ("TOs created", "to_n"), "k5": ("TO created qty", "to_cre_qty"),
    "k6": ("DO without TO", "noto_n"),
    "a5": ("STO / DO created qty", "art_cre"), "a6": (DIFF, "alloc_gap"), "a7": ("TO created qty", "art_to"),
    "r5": ("Less: not sent to SAP", "rsn_nt"), "r6": ("= STO / DO created qty", "art_cre"),
    "r8": ("TO created qty", "art_to"), "r7": (DIFF, "alloc_gap")}

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
rep = rep.get("data") or rep
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_pgi.json"), "w"), indent=1)
pages = [p for p in rep["definition"]["pages"] if p["id"] != "p5"]          # p5 = PGI pending
for p in pages:
    p["slicers"] = [s for s in p["slicers"] if s["dim"] not in DDROP]
    p["filters"] = [f for f in p.get("filters", []) if f["dim"] not in DDROP]
    for v in p["visuals"]:
        if v["id"] in TILES:
            v["title"], v["measures"] = TILES[v["id"]][0], [TILES[v["id"]][1]]
            continue
        if v["type"] == "kpi" or v["id"].startswith("lastref"):
            continue
        ms = []
        for m in v["measures"]:
            m = MREP.get(m, m)
            if m not in MDROP and m not in ms:
                ms.append(m)
        if "cre_qty" in ms and "to_cre_qty" not in ms:
            ms.insert(ms.index("cre_qty") + 1, "to_cre_qty")
        if "art_cre" in ms and "art_to" not in ms:
            ms.insert(ms.index("art_cre") + 1, "art_to")
        if "cre_qty" in ms and "sto_n" not in ms and v["id"] in ("day", "bat", "st", "res"):
            i = ms.index("dos") + 1 if "dos" in ms else 0
            ms[i:i] = ["sto_n", "to_n"]
        v["measures"] = ms[:20] or ["dos"]
        v["dims"] = [d for d in v["dims"] if d not in DDROP] or ["status"]
        if v.get("sort", {}).get("by") in MDROP:
            v["sort"]["by"] = v["measures"][0]
rep["definition"]["pages"] = pages
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                            "definition") if k in rep}
print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:100])

ok = bad = 0
for p in pages:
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
        elif v["type"] == "kpi" and p["id"] in ("p1", "p9"):
            print(p["id"], v["id"], v["title"], r.json()["data"]["rows"])
print("pages", [p["name"] for p in pages])
print("visuals ok", ok, "fail", bad)
