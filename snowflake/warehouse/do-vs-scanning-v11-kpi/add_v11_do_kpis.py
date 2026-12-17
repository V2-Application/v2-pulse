"""DO vs Scanning - picking dashboard d2e1c63e (dataset msa_do_pick): DO-count KPIs (11-Nov-2026, user request).
  - DOs partially picked (any status other than FULLY PICKED)
  - Partial DOs moved to V11 (FULLY PICKED - V11 (DO CLOSED))
  - DOs pending to move to V11 (OPEN - WAITING FOR V11 + PARTIAL (DO CLOSED, NOT IN V11)) + their qty
Dataset source -> PULSE.V_BI_MSA_DO_PICK_V11 (= MSA_DO_PICK + PART_PICK_DO / V11_PEND_DO / V11_PEND_QTY).
Env PE / PP.
"""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

S, B = pulse.s, pulse.B
DS, DASH = "msa_do_pick", "d2e1c63e-9cae-55c2-83ef-2df56bed86f1"
HERE = os.path.dirname(os.path.abspath(__file__))
NEW_M = [
    {"agg": "count_distinct", "col": "PART_PICK_DO", "key": "part_dos", "label": "DOs partially picked", "format": "num", "time_agg": "sum"},
    {"agg": "count_distinct", "col": "V11_PEND_DO", "key": "v11_pend_dos", "label": "DOs pending to move to V11", "format": "num", "time_agg": "sum"},
    {"agg": "sum", "col": "V11_PEND_QTY", "key": "v11_pend_qty", "label": "Qty pending to move to V11", "format": "num", "time_agg": "sum"},
]


def dataset():
    ds = next(d for d in S.get(B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
    json.dump(ds, open(os.path.join(HERE, "backup_dataset_msa_do_pick.json"), "w"), indent=1, default=str)
    ds["source_object"] = "V2RETAIL.PULSE.V_BI_MSA_DO_PICK_V11"
    keys = {m["key"] for m in NEW_M}
    ds["measures"] = [m for m in ds["measures"] if m["key"] not in keys] + NEW_M
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    r = S.put(B + f"/api/v1/admin/bi/datasets/{DS}", json=body)
    print("dataset", r.status_code, r.text[:150])
    r.raise_for_status()


def K(vid, x, title, m):
    return {"id": vid, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": 3, "h": 3}


def add(lst, after, new):
    for n in new:
        if n not in lst:
            i = lst.index(after) + 1 if after in lst else len(lst)
            lst.insert(i, n)
            after = n


def dashboard():
    rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    json.dump(rep, open(os.path.join(HERE, "backup_dash_d2e1c63e.json"), "w"), indent=1, default=str)
    for p in rep["definition"]["pages"]:
        if p["id"] == "p1":
            vis = [v for v in p["visuals"] if not v["id"].startswith("p1_dk")]
            if not any(v["id"].startswith("p1_dk") for v in p["visuals"]):
                for v in vis:
                    v["y"] = v.get("y", 0) + 3
            p["visuals"] = [K("p1_dk1", 0, "DOs partially picked (not fully scanned)", "part_dos"),
                            K("p1_dk2", 3, "Partial DOs moved to V11 (DO closed)", "v11_dos"),
                            K("p1_dk3", 6, "DOs pending to move to V11", "v11_pend_dos"),
                            K("p1_dk4", 9, "Qty pending to move to V11", "v11_pend_qty")] + vis
        for v in p["visuals"]:
            if v["type"] == "table" and "v11_dos" in v["measures"]:
                add(v["measures"], "full_dos", ["part_dos"])
                add(v["measures"], "v11_dos", ["v11_pend_dos"])
            if v["type"] == "table" and "partial" in v["measures"] and "v11_pend_qty" not in v["measures"]:
                add(v["measures"], "partial", ["v11_pend_qty"])
    body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles")}
    body["definition"] = rep["definition"]
    r = S.put(B + f"/api/v1/bi/reports/{DASH}", json=body)
    print("dashboard", r.status_code, r.text[:150])
    r.raise_for_status()


def test():
    rep = S.get(B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    ok = bad = 0
    for p in rep["definition"]["pages"]:
        for v in p["visuals"]:
            q = S.post(B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": 5}, timeout=180)
            ok += q.ok
            bad += not q.ok
            if not q.ok:
                print(p["id"], v["id"], q.status_code, q.text[:200])
    print("visuals ok", ok, "fail", bad)
    q = S.post(B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["dc"], "measures": ["dos", "full_dos", "part_dos", "v11_dos", "v11_pend_dos", "open_dos", "partial_dos", "v11_pend_qty"]}, timeout=180)
    print(q.text[:1500])


if __name__ == "__main__":
    dataset()
    dashboard()
    test()
