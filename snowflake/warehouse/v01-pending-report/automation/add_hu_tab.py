"""V01 PENDING dashboard: new tab 'HU x Article wise' (user 16-11-2026). Dataset co_v01_pending moves to
PULSE.V_CO_V01_PENDING_BI = quant rows (ROW_TYPE QUANT, existing tabs get a page filter) + HU x article rows (ROW_TYPE HU).
Also master co-v01-pending-hu-art (all rows / CSV) + link report in the folder. Re-runnable. Run with env PE / PP."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = "503dd411-e366-4c33-8190-5b4502eb216b"
DS = "co_v01_pending"
FOLDER_TREE, FOLDER = "central", "V01 Pending Report"
MCODE = "co-v01-pending-hu-art"
NOTE = ("V01 stock per HU x article: V01 qty of plant x delivery x article spread over the HUs of that delivery holding the "
        "article (live SAP VEKP/VEPO, HU number order). Qty without an HU shows a reason in HU status.")


def master():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    body = {"code": MCODE, "name": "V01 PENDING - HU x Article", "description": NOTE,
            "source_object": "V2RETAIL.PULSE.V_CO_V01_PENDING_HU_ART", "layer": "central", "owner_dept": None,
            "steward_name": "Anupam Singh", "sensitivity": "internal", "status": "live",
            "tags": ["central", "v01", "putaway", "hu", "aging"], "refresh_note": NOTE, "scope_column": None,
            "audience_roles": [], "cache_seconds": 900, "default_sort": None}
    if MCODE not in existing:
        print(pulse.call("POST", "/api/v1/admin/masters", body))
    print(str(pulse.call("POST", f"/api/v1/admin/masters/{MCODE}/profile"))[:120])
    body["columns"] = pulse.call("GET", f"/api/v1/masters/{MCODE}")["data"]["columns"]
    body["default_sort"] = "AGING_DAYS"
    print(str(pulse.call("PUT", f"/api/v1/admin/masters/{MCODE}", body))[:120])


def dataset():
    ds = next(d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
    json.dump(ds, open(os.path.join(HERE, "backup_dataset_co_v01_pending_nohu.json"), "w"), indent=1)
    ds["source_object"] = "V2RETAIL.PULSE.V_CO_V01_PENDING_BI"
    dk = {d["key"] for d in ds["dimensions"]}
    for col, key, label in (("ROW_TYPE", "row_type", "Row type"), ("HU", "hu", "HU"), ("HU_STATUS", "hu_status", "HU status")):
        if key not in dk:
            ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": "Stock", "label": label})
    mk = {m["key"] for m in ds["measures"]}
    for m in ({"key": "hus", "label": "HUs", "agg": "count_distinct", "col": "HU", "format": "num", "time_agg": "sum"},
              {"key": "hu_art_qty", "label": "HU packed qty (article)", "agg": "sum", "col": "HU_ART_QTY", "format": "num",
               "time_agg": "sum"},
              {"key": "dl_hu", "label": "HU x Article - all rows (CSV)", "agg": "max", "col": "DL_HU_URL", "format": "link",
               "time_agg": "last"}):
        if m["key"] not in mk:
            ds["measures"].append(m)
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body))[:120])


def dashboard():
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    json.dump(rep, open(os.path.join(HERE, "backup_dash_503dd411_before_hu_tab.json"), "w"), indent=1)
    body = {k: rep[k] for k in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
    pages = [p for p in rep["definition"]["pages"] if p["id"] != "p4"]
    for p in pages:   # existing tabs: quant rows only
        p["filters"] = [f for f in p.get("filters", []) if f.get("dim") != "row_type"] + \
                       [{"op": "in", "dim": "row_type", "values": ["QUANT"]}]
    p3 = next(p for p in pages if p["id"] == "p3")
    lr = next(v for v in p3["visuals"] if v["id"].startswith("lastref"))
    top, h = lr["y"], lr["h"]

    def T(i, title, dims, meas, x, y, w, hh, limit=5000, sort=("qty", "desc"), typ="table"):
        v = {"id": i, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": hh,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    ks = [("V01 qty", "qty"), ("V01 value", "value"), ("HUs", "hus"), ("Qty > 1 day", "qty_over1")]
    vis = [{"id": f"hk{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": top, "w": 2, "h": h}
           for i, (t, m) in enumerate(ks)]
    vis += [{"id": "dl_p4", "type": "table", "title": "Bulk download", "dims": [], "measures": ["dl_hu"], "totals": False,
             "x": 8, "y": top, "w": 2, "h": h},
            dict(lr, id="lastref_p4", x=10, y=top, w=2)]
    y = top + h
    vis += [T("h1", "HU status (qty)", ["hu_status"], ["qty"], 0, y, 4, 6, 20, None, "donut"),
            T("h2", "HU status", ["hu_status"], ["hus", "arts", "qty", "value", "qty_over1"], 4, y, 8, 6, 20),
            T("h3", "Plant x HU (oldest first)", ["plant_code", "delivery", "hu", "gr_date", "aging"],
              ["arts", "qty", "value", "max_age"], 0, y + 6, 12, 10, 5000, ("max_age", "desc")),
            T("h4", "Plant x HU x Article", ["plant_code", "hu", "delivery", "article", "article_desc", "maj_cat", "gr_date"],
              ["hu_art_qty", "qty", "value", "max_age"], 0, y + 16, 12, 12, 5000, ("max_age", "desc"))]
    SL = [{"dim": d} for d in ("plant_type", "zone", "plant_code", "hu_status", "aging", "seg", "div", "sub_div", "maj_cat",
                               "mc_desc")]
    pages.append({"id": "p4", "name": "HU x Article wise", "filters": [{"op": "in", "dim": "row_type", "values": ["HU"]}],
                  "slicers": SL, "visuals": vis})
    body["definition"] = dict(rep["definition"], pages=pages)
    print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))[:120])


def folder():
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={FOLDER_TREE}")["data"]
    fid = next(f["id"] for f in tree["folders"] if f["name"] == FOLDER)
    code = MCODE.upper().replace("-", "_")
    print(str(pulse.call("POST", "/api/v1/admin/reports",
                         {"code": code, "name": "V01 PENDING - HU x Article", "description": NOTE, "layer": "central",
                          "owner_dept": None, "kind": "link", "status": "live", "audience_roles": [],
                          "url": f"{pulse.B}/masters/view/{MCODE}?sort=AGING_DAYS&dir=desc",
                          "tags": ["central", "v01", "hu"]}))[:120])
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    if code not in have:
        print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))


def test():
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    ok = bad = 0
    for p in rep["definition"]["pages"]:
        for v in p["visuals"]:
            b = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100),
                 "filters": p.get("filters", [])}
            if v.get("sort"):
                b["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    for rt in ("QUANT", "HU"):
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": [], "measures": ["qty", "hus"],
                                                              "filters": [{"op": "in", "dim": "row_type", "values": [rt]}]})
        print(rt, r.text[:300])
    print("visuals ok", ok, "fail", bad)
    print("master rows", pulse.s.get(pulse.B + f"/api/v1/masters/{MCODE}/rows?limit=2").text[:300])


if __name__ == "__main__":
    master()
    dataset()
    dashboard()
    folder()
    test()
