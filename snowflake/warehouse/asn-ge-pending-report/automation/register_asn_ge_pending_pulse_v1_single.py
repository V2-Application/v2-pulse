"""Register ASN DONE GATE ENTRY PENDING on V2Pulse (Reports > dept:WAREHOUSE > RDC-OPS > ASN DONE GE PEND): folder,
masters, BI dataset, dashboard, link reports in the folder. Same pattern as GATE ENTRY GRC PENDING. Run with env PE / PP
(password never stored)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
PARENT_ID = "64ca299b-132b-49ff-8313-a332121f2583"   # RDC-OPS
FOLDER_NAME = "ASN DONE GE PEND"
DS = "wm_asn_ge_pending"
NOTE = ("Vendor PO lines for the RDCs (DH24 / DW01 / DK04) whose ASN is applied / approved on the SRM portal but the "
        "truck has no gate entry at the RDC yet (no SAP ZGENHD gate entry for the PO at that RDC on or after the ASN "
        "date); once the gate entry is made the line drops out and moves to GATE ENTRY DONE GRC PEND. PO x generic "
        "article: pending PO qty / value, ASN applied / approved date, dispatch date, LR, transporter, vehicle, vendor, "
        "hierarchy. ASN data from the SRM T&A feed (once a day ~07:45), gate entries live SAP + Snowflake, refreshed "
        "every 2 hours.")
TAGS = ["warehouse", "rdc", "asn", "gate entry"]
MASTERS = [
    ("wm-asn-ge-pending-date", "ASN DONE GE PENDING - Day wise", "V2RETAIL.PULSE.V_WM_ASN_GE_PENDING_DATE", "ASN_DATE",
     "RDC x ASN date: POs (ASN approved / dispatched), vendors, vehicles, articles, pending qty / value."),
    ("wm-asn-ge-pending-po", "ASN DONE GE PENDING - PO wise", "V2RETAIL.PULSE.V_WM_ASN_GE_PENDING_PO", "DAYS_SINCE_ASN",
     "One row per RDC x PO: vendor, ASN applied / approved date, dispatch, LR / vehicle, articles, qty, value."),
    ("wm-asn-ge-pending-detail", "ASN DONE GE PENDING - Article details", "V2RETAIL.PULSE.V_WM_ASN_GE_PENDING_DETAIL",
     "DAYS_SINCE_ASN", "PO x generic article x RDC with hierarchy, design, colour, ASN / dispatch dates, pending qty / value."),
]


def folder_id():
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    f = next((f for f in tree["folders"] if f.get("parent_id") == PARENT_ID and f["name"] == FOLDER_NAME), None)
    if f:
        return f["id"]
    r = pulse.call("POST", "/api/v1/reports/folders", {"tree": TREE, "parent_id": PARENT_ID, "name": FOLDER_NAME,
                                                       "description": NOTE[:500], "sort_order": 0, "audience_roles": []})
    return r["data"]["id"]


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
    dims = [D("RDC_CODE", "rdc_code", "RDC", "ASN"), D("RDC", "rdc", "RDC name", "ASN"),
            D("ASN_STATUS", "asn_status", "ASN status", "ASN"),
            D("ASN_DATE", "asn_date", "ASN date", "ASN"),
            {"col": "ASN_DATE_D", "key": "asn_month", "type": "date", "grain": "month", "group": "ASN",
             "label": "ASN month"},
            D("ASN_APPLIED_DATE", "asn_applied", "ASN applied", "ASN"),
            D("ASN_APPROVED_DATE", "asn_approved", "ASN approved", "ASN"),
            D("ASN_AGE_BUCKET", "asn_age", "ASN since", "ASN"),
            D("QC_DONE_DATE", "qc_date", "QC done", "ASN"),
            D("DISPATCH_STATUS", "disp_status", "Dispatch status", "Dispatch"),
            D("DISPATCH_DATE", "disp_date", "Dispatch date", "Dispatch"),
            D("TRANSIT_BUCKET", "transit", "In transit since", "Dispatch"),
            D("LR_NO", "lr", "LR no", "Dispatch"), D("TRANSPORTER", "transporter", "Transporter", "Dispatch"),
            D("VEHICLE_NO", "vehicle", "Vehicle no", "Dispatch"),
            D("PORTAL_STAGE", "portal_stage", "Portal stage", "Dispatch"),
            D("PORTAL_GE_MARKED", "portal_ge", "Portal GE marked", "Dispatch"),
            D("VENDOR_CODE", "vendor", "Vendor code", "Vendor & PO"), D("VENDOR_NAME", "vendor_name", "Vendor name", "Vendor & PO"),
            D("VENDOR_CITY", "vendor_city", "Vendor city", "Vendor & PO"), D("PO_NO", "po", "PO no", "Vendor & PO"),
            D("PO_DATE", "po_date", "PO date", "Vendor & PO"), D("PO_TYPE", "po_type", "PO type", "Vendor & PO"),
            D("PURCH_GROUP", "purch_group", "Purchase group", "Vendor & PO"),
            D("DELIVERY_DATE", "del_date", "Delivery date", "Vendor & PO"),
            D("ARTICLE", "article", "Gen article", "Article"), D("ARTICLE_DESC", "article_desc", "Article desc", "Article"),
            D("DESIGN_NO", "design", "Design no", "Article"), D("COLOR", "color", "Color", "Article"),
            D("DIVISION", "division", "Division", "Article"), D("SUB_DIVISION", "sub_division", "Sub division", "Article"),
            D("MAJ_CATEGORY", "maj_cat", "Major category", "Article"),
            D("ASN_DATA_AS_OF", "asn_asof", "ASN data as of", "ASN"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "ASN")]
    meas = [M("pos", "POs GE pending", "count_distinct", "PO_NO"),
            M("vendors", "Vendors", "count_distinct", "VENDOR_CODE"),
            M("vehicles", "Vehicles", "count_distinct", "VEHICLE_NO"),
            M("lrs", "LRs", "count_distinct", "LR_NO"),
            M("articles", "Articles", "count_distinct", "ARTICLE"),
            M("pend_qty", "Pending qty", "sum", "PENDING_QTY"),
            M("pend_value", "Pending value", "sum", "PENDING_VALUE", "inr"),
            M("max_days", "Max days since ASN", "max", "DAYS_SINCE_ASN"),
            M("avg_days", "Avg days since ASN", "avg", "DAYS_SINCE_ASN"),
            M("max_transit", "Max days in transit", "max", "DAYS_IN_TRANSIT"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "ASN DONE GATE ENTRY PENDING (PO x article)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_ASN_GE_PENDING_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("asn_date", "rdc_code", "asn_status", "disp_status", "asn_age", "vendor_name", "po",
                               "transporter", "division", "maj_cat")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("pend_value", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("POs GE pending", "pos"), ("Vendors", "vendors"), ("Vehicles", "vehicles"), ("Pending qty", "pend_qty"),
              ("Pending value", "pend_value")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(ks)]

    std = ["pos", "vendors", "vehicles", "articles", "pend_qty", "pend_value"]
    p1 = top("s") + [
        T("s1", "POs by RDC", ["rdc_code"], ["pos"], 0, 2, 4, 6, 10, None, "donut"),
        T("s2", "ASN status", ["asn_status"], ["pos"], 4, 2, 4, 6, 5, None, "donut"),
        T("s3", "Dispatch status", ["disp_status"], ["pos"], 8, 2, 4, 6, 5, None, "donut"),
        T("s4", "RDC x ASN since", ["rdc_code", "asn_age"], std + ["max_days"], 0, 8, 12, 7, 100, ("max_days", "desc")),
        T("s5", "RDC x in transit since", ["rdc_code", "transit"], std + ["max_transit"], 0, 15, 12, 6, 100,
          ("max_transit", "desc")),
        T("s6", "Division wise", ["rdc_code", "division"], std, 0, 21, 12, 8, 200)]
    p2 = top("d") + [
        T("d1", "Day wise - ASN date", ["asn_date", "rdc_code"], std + ["max_transit"], 0, 2, 12, 10, 1000,
          ("asn_date", "desc")),
        T("d2", "Day wise - dispatch date", ["disp_date", "rdc_code"], std, 0, 12, 12, 9, 1000, ("disp_date", "desc"))]
    p3 = top("p") + [
        T("p1", "PO wise", ["po", "vendor_name", "rdc_code", "asn_status"],
          ["articles", "pend_qty", "pend_value", "max_days", "max_transit"], 0, 2, 12, 10, 5000, ("max_days", "desc")),
        T("p2", "PO - ASN & dispatch dates", ["po", "asn_applied", "asn_approved", "disp_date"],
          ["pend_qty", "pend_value", "max_days"], 0, 12, 12, 9, 5000, ("max_days", "desc")),
        T("p3", "Vehicle / LR wise", ["vehicle", "lr", "transporter", "disp_date"],
          ["pos", "pend_qty", "pend_value", "max_transit"], 0, 21, 12, 9, 5000, ("max_transit", "desc"))]
    p4 = top("v") + [
        T("v1", "Vendor wise", ["vendor", "vendor_name", "vendor_city", "rdc_code"], std + ["max_days"], 0, 2, 12, 10, 2000),
        T("v2", "Vendor x PO", ["vendor_name", "po", "po_date", "po_type"], ["articles", "pend_qty", "pend_value", "max_days"],
          0, 12, 12, 10, 5000),
        T("v3", "Transporter wise", ["transporter", "rdc_code"], ["pos", "vehicles", "lrs", "pend_qty", "pend_value"],
          0, 22, 12, 8, 500, ("pos", "desc"))]
    p5 = top("a") + [
        T("a1", "Article details", ["po", "article", "article_desc", "design"],
          ["pend_qty", "pend_value", "max_days"], 0, 2, 12, 11, 5000),
        T("a2", "Major category wise", ["division", "sub_division", "maj_cat"], ["pos", "articles", "pend_qty", "pend_value"],
          0, 13, 12, 9, 1000)]
    pages = [{"id": "p1", "name": "Summary", "slicers": [{"dim": "asn_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "Day wise", "slicers": [{"dim": "asn_month"}] + SL, "visuals": p2},
             {"id": "p3", "name": "PO / vehicle wise", "slicers": SL + [{"dim": "vehicle"}, {"dim": "lr"}], "visuals": p3},
             {"id": "p4", "name": "Vendor & PO", "slicers": SL + [{"dim": "vendor_city"}], "visuals": p4},
             {"id": "p5", "name": "Article details", "slicers": SL + [{"dim": "sub_division"}, {"dim": "article"}],
              "visuals": p5}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "ASN DONE GATE ENTRY PENDING Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("RDC vendor POs with ASN done and gate entry pending, by RDC / day / vendor / PO / vehicle / "
                           "article. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_asn_ge_pending_dash.json")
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


def folder(fid, dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    links = [("WM_ASN_GE_PENDING_DASHBOARD", "ASN DONE GATE ENTRY PENDING Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))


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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["rdc_code", "asn_status"],
                                                          "measures": ["pos", "pend_qty", "pend_value"], "limit": 20})
    print("by RDC:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    fid = folder_id()
    print("folder", fid)
    masters()
    dataset()
    d = dashboard()
    folder(fid, d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
