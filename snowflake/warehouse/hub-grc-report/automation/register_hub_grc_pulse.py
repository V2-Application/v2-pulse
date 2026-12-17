"""Register HUB GRC on V2Pulse (Reports > dept:WAREHOUSE > HUB OPS > HUB GRC): masters, BI dataset, dashboard, folder +
link reports. Same pattern as HUB INTRANSIT REPORT. Run with env PE (emp code) / PP (V2 Parivar password, never stored)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed KPI tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
PARENT = "ca56a21d-83df-4424-abb5-45f9e1f0906b"   # HUB OPS
FOLDER = "HUB GRC"
DS = "wm_hub_grc"
NOTE = ("HUs scanned and GRC'd at the hub, same logic as SAP report ZGRC_REPORT_HUB_ART_WISE (RFC ZWM_GRC_HUB): "
        "ZWM_VIA_HUB + HU contents, MAP at supplying plant, GRC doc / user / time, store, hub DO, RDC-to-hub invoice, "
        "gate exit LR / transporter / driver / journey, external HU. Last 30 scan days, live SAP + Snowflake, "
        "refreshed every 2 hours.")
TAGS = ["warehouse", "hub", "grc"]
MASTERS = [
    ("wm-hub-grc-summary", "HUB GRC - Summary", "V2RETAIL.PULSE.V_WM_HUB_GRC_SUMMARY", "SCAN_DATE",
     "Hub x scan date x supplying plant: HUs, GRC docs, invoices, stores, qty, value."),
    ("wm-hub-grc-hu", "HUB GRC - HU wise", "V2RETAIL.PULSE.V_WM_HUB_GRC_HU", "SCAN_DATE",
     "One row per HU (SAP summary mode): store, delivery, GRC no / date / time / by, hub DO, invoice, LR, "
     "transporter, driver, journey, scan date / time, qty, value."),
    ("wm-hub-grc-hu-art", "HUB GRC - HU x Article", "V2RETAIL.PULSE.V_WM_HUB_GRC_HU_ART", "SCAN_DATE",
     "HU x article detail (SAP detail mode) with MAP, value and article hierarchy."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": (desc + " " + NOTE)[:1000], "source_object": src,
                "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": TAGS,
                "refresh_note": NOTE, "scope_column": None, "audience_roles": [], "cache_seconds": 900,
                "default_sort": None}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        full = pulse.call("GET", f"/api/v1/masters/{code}")
        body["columns"] = full["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def D(col, key, label, group, typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


def dataset():
    dims = [D("HUB_CODE", "hub_code", "Hub code", "Hub"), D("HUB_NAME", "hub", "Hub", "Hub"),
            D("SUPPLYING_PLANT", "sup", "Supplying plant", "Hub"),
            D("SUPPLYING_PLANT_NAME", "sup_name", "Supplying plant name", "Hub"),
            D("STORE_CODE", "store", "Store", "Store"), D("STORE_NAME", "store_name", "Store name", "Store"),
            D("SCAN_DATE", "scan_date", "Scan date", "Dates"), D("SCAN_TIME", "scan_time", "Scan time", "Dates"),
            D("GRC_DATE", "grc_date", "GRC date", "Dates"), D("GRC_TIME", "grc_time", "GRC time", "Dates"),
            D("INVOICE_DATE", "inv_date", "Invoice date", "Dates"),
            D("HU", "hu", "HU", "HU"), D("EXTERNAL_HU", "ext_hu", "External HU", "HU"),
            D("DC_DELIVERY", "delivery", "DC delivery", "HU"), D("STO", "sto", "STO", "HU"),
            D("GRC_NO", "grc_no", "GRC no", "HU"), D("GRC_BY", "grc_by", "GRC by", "HU"),
            D("HUB_DO", "hub_do", "Hub DO", "HU"),
            D("DC_TO_HUB_INVOICE", "invoice", "DC to hub invoice", "Invoice & vehicle"),
            D("LR_NO", "lr", "LR no", "Invoice & vehicle"), D("TRANSPORTER", "transporter", "Transporter", "Invoice & vehicle"),
            D("DRIVER", "driver", "Driver", "Invoice & vehicle"), D("JOURNEY_NO", "journey", "Journey no", "Invoice & vehicle"),
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("MAJ_CAT", "maj_cat", "Major category", "Article"), D("ARTICLE", "article", "Article", "Article"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Hub"),
            {"col": "SCAN_DATE_D", "key": "scan_month", "type": "date", "grain": "month", "group": "Dates",
             "label": "Scan month"}]
    meas = [M("hus", "HUs", "count_distinct", "HU"), M("qty", "Qty", "sum", "QTY"),
            M("value", "Value", "sum", "VALUE", "inr"), M("grc", "GRC docs", "count_distinct", "GRC_NO"),
            M("inv", "Invoices", "count_distinct", "DC_TO_HUB_INVOICE"), M("stores", "Stores", "count_distinct", "STORE_CODE"),
            M("arts", "Articles", "count_distinct", "ARTICLE"), M("map", "MAP", "max", "MAP", "inr"),
            M("hubs", "Hubs", "count_distinct", "HUB_CODE")]
    meas.append(dict(REFRESHED_MEAS))
    ds = {"code": DS, "name": "HUB GRC (HU x article)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_HUB_GRC_HU_ART", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("hub_code", "scan_date", "sup", "store")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("hus", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("HUs GRC'd", "hus"), ("Qty", "qty"), ("Value", "value"), ("Invoices", "inv")]
        return ([T(f"lastref_{p}", "Last refreshed", ["last_refreshed"], ["hus"], 0, 0, 12, 2, 5, None)] +
                [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 2,
                  "w": 3, "h": 2} for i, (t, m) in enumerate(ks)])

    std = ["hus", "grc", "inv", "stores", "qty", "value"]
    p1 = top("s") + [
        T("s1", "HUs by hub", ["hub_code"], ["hus"], 0, 4, 6, 6, 30, None, "donut"),
        T("s2", "HUs by supplying plant", ["sup"], ["hus"], 6, 4, 6, 6, 20, None, "donut"),
        T("s3", "Hub x scan date", ["hub_code", "hub", "scan_date"], std, 0, 10, 12, 9, 2000, ("scan_date", "desc")),
        T("s4", "Hub x supplying plant x store", ["hub_code", "sup", "store", "store_name"], std, 0, 19, 12, 9, 5000)]
    p2 = top("h") + [
        T("h1", "HU wise - GRC", ["hu", "grc_no", "grc_date", "grc_time"], ["qty", "value", "arts"], 0, 4, 12, 9, 5000,
          ("qty", "desc")),
        T("h2", "HU wise - store & documents", ["hu", "store", "hub_do", "delivery"], ["qty", "value"], 0, 13, 12, 9, 5000,
          ("qty", "desc")),
        T("h3", "HU wise - scan & external HU", ["hu", "ext_hu", "scan_date", "grc_by"], ["qty", "value"], 0, 22, 12, 9,
          5000, ("qty", "desc"))]
    p3 = top("v") + [
        T("v1", "Invoice wise", ["invoice", "inv_date", "sup", "hub_code"], std, 0, 4, 12, 9, 5000),
        T("v2", "Invoice - vehicle / transporter", ["invoice", "lr", "transporter", "driver"], ["hus", "qty", "value"],
          0, 13, 12, 9, 5000),
        T("v3", "Journey wise", ["journey", "transporter", "hub_code"], ["hus", "inv", "qty", "value"], 0, 22, 12, 8, 2000)]
    p4 = top("a") + [
        T("a1", "HU x Article", ["hu", "article", "maj_cat", "grc_no"], ["qty", "map", "value"], 0, 4, 12, 12, 5000,
          ("qty", "desc")),
        T("a2", "Major category", ["seg", "div", "maj_cat"], ["hus", "arts", "qty", "value"], 0, 16, 12, 8, 1000,
          ("qty", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": [{"dim": "scan_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "HU wise", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Invoice & vehicle", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "HU x Article", "slicers": SL, "visuals": p4}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "HUB GRC Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("Hub GRC by hub / scan date / supplying plant / store. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_hub_grc_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        r = pulse.s.put(f"{pulse.B}/api/v1/bi/reports/{did}", json=rep)
        print("PUT dashboard", r.status_code, r.text[:300])
        r.raise_for_status()
        return did
    r = pulse.s.post(f"{pulse.B}/api/v1/bi/reports", json=rep)
    print("POST dashboard", r.status_code, r.text[:300])
    r.raise_for_status()
    did = r.json()["data"]["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER and f.get("parent_id") == PARENT), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": PARENT, "name": FOLDER, "sort_order": 30, "audience_roles": [],
                        "description": "Hub GRC: HUs scanned and GRC'd at each hub - summary, HU wise, invoice & "
                                       "vehicle wise, HU x article (SAP ZWM_GRC_HUB logic)."})
        fid = (r.get("data") or r)["id"]
    links = [("WM_HUB_GRC_DASHBOARD", "HUB GRC Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))
    return fid


def test(dash_id):
    rep = pulse.s.get(f"{pulse.B}/api/v1/bi/reports/{dash_id}").json()["data"]
    ok = bad = 0
    for p in rep["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["hub_code"],
                                                          "measures": ["hus", "value"], "limit": 50,
                                                          "sort": {"by": "hus", "dir": "desc"}})
    print("hub values:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    print("folder", folder(d))
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
