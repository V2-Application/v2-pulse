"""Register GATE ENTRY GRC PENDING on V2Pulse (Reports > dept:WAREHOUSE > LOGISTIC > GATE ENTRY GRC PENDING): masters, BI dataset,
dashboard, link reports in the folder. Same pattern as RDC GATE EXIT. Run with env PE / PP (password never stored)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
FOLDER_ID = "f3c99717-7dd4-4e18-ae37-7e6acad38480"   # LOGISTIC > GATE ENTRY GRC PENDING
DS = "wm_ge_grc_pending"
NOTE = ("Vendor PO gate entries (SAP ZGENHD) at the RDCs DH24 / DW01 with no GRC material document against the gate "
        "entry in ZWM_ITEM_PUTWAY; once GRC is posted the gate entry drops out. PO article qty / value from the PO, "
        "qty already GRC'd on the PO from ZWM_ITEM_PUTWAY, gate entry invoice qty / value, vendor, invoice, vehicle, "
        "transporter, hierarchy. Last 90 gate entry days, live SAP + Snowflake, refreshed every 2 hours.")
TAGS = ["warehouse", "rdc", "gate entry", "grc"]
MASTERS = [
    ("wm-ge-grc-pending-date", "GE GRC PENDING - Day wise", "V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_DATE", "GATE_ENTRY_DATE",
     "RDC x gate entry date: pending gate entries (not started / scan started), POs, vendors, qty, value."),
    ("wm-ge-grc-pending-ge", "GE GRC PENDING - Gate entry / PO wise", "V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_GE",
     "PENDING_DAYS", "One row per pending gate entry: vendor, PO, invoice, vehicle, articles, qty, value, pending days."),
    ("wm-ge-grc-pending-detail", "GE GRC PENDING - Article details", "V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_DETAIL",
     "PENDING_DAYS", "Gate entry x PO article with hierarchy, PO qty / rate / value, GRC qty till date, pending qty / value."),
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
    dims = [D("RDC_CODE", "rdc_code", "RDC", "Gate entry"), D("RDC", "rdc", "RDC name", "Gate entry"),
            D("GATE_ENTRY_NO", "ge_no", "Gate entry no", "Gate entry"),
            D("GATE_ENTRY_DATE", "ge_date", "Gate entry date", "Gate entry"),
            D("GATE_ENTRY_TIME", "ge_time", "Gate entry time", "Gate entry"),
            {"col": "GATE_ENTRY_DATE_D", "key": "ge_month", "type": "date", "grain": "month", "group": "Gate entry",
             "label": "Gate entry month"},
            D("GRC_STATUS", "grc_status", "GRC status", "Gate entry"),
            D("PENDING_BUCKET", "pending_bucket", "Pending since", "Gate entry"),
            D("VENDOR_CODE", "vendor", "Vendor code", "Vendor & PO"), D("VENDOR_NAME", "vendor_name", "Vendor name", "Vendor & PO"),
            D("VENDOR_CITY", "vendor_city", "Vendor city", "Vendor & PO"), D("PO_NO", "po", "PO no", "Vendor & PO"),
            D("PO_DATE", "po_date", "PO date", "Vendor & PO"), D("PO_TYPE", "po_type", "PO type", "Vendor & PO"),
            D("PURCH_GROUP", "purch_group", "Purchase group", "Vendor & PO"),
            D("VENDOR_INVOICE_NO", "inv_no", "Vendor invoice no", "Vendor & PO"),
            D("VENDOR_INVOICE_DATE", "inv_date", "Vendor invoice date", "Vendor & PO"),
            D("VEHICLE_NO", "vehicle", "Vehicle no", "Vehicle"), D("TRANSPORTER", "transporter", "Transporter", "Vehicle"),
            D("LR_NO", "lr", "LR no", "Vehicle"), D("DRIVER_NAME", "driver", "Driver", "Vehicle"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article desc", "Article"),
            D("MC_CODE", "mc", "MC code", "Article"), D("MC_DESC", "mc_desc", "MC desc", "Article"),
            D("SEGMENT", "segment", "Segment", "Article"), D("DIVISION", "division", "Division", "Article"),
            D("SUB_DIVISION", "sub_division", "Sub division", "Article"),
            D("MAJ_CATEGORY", "maj_cat", "Major category", "Article"),
            D("SIZE", "size", "Size", "Article"), D("COLOR", "color", "Color", "Article"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Gate entry")]
    meas = [M("ges", "Gate entry GRC pending", "count_distinct", "GATE_ENTRY_NO"),
            M("pos", "POs", "count_distinct", "PO_NO"), M("vendors", "Vendors", "count_distinct", "VENDOR_CODE"),
            M("vehicles", "Vehicles", "count_distinct", "VEHICLE_NO"),
            M("articles", "Articles", "count_distinct", "ARTICLE"),
            M("ge_qty", "GE invoice qty", "sum", "GE_INVOICE_QTY"),
            M("ge_value", "GE invoice value", "sum", "GE_INVOICE_VALUE", "inr"),
            M("po_qty", "PO qty", "sum", "PO_QTY"), M("po_value", "PO value", "sum", "PO_VALUE", "inr"),
            M("grc_qty", "GRC qty till date", "sum", "GRC_QTY_TILL_DATE"),
            M("pend_qty", "PO pending qty", "sum", "PENDING_QTY"),
            M("pend_value", "PO pending value", "sum", "PENDING_VALUE", "inr"),
            M("rate", "PO rate", "avg", "PO_RATE", "inr"),
            M("max_days", "Aging days (since GE)", "max", "PENDING_DAYS"),
            M("avg_days", "Avg pending days", "avg", "PENDING_DAYS"),
            M("crates", "Crates scanned", "max", "CRATES_SCANNED"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "GATE ENTRY GRC PENDING (gate entry x PO article)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_GE_GRC_PENDING_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("ge_date", "rdc_code", "grc_status", "pending_bucket", "vendor_name", "po", "ge_no",
                               "division", "maj_cat", "transporter")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("ge_value", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("Gate entry GRC pending", "ges"), ("POs", "pos"), ("Vendors", "vendors"), ("GE invoice qty", "ge_qty"),
              ("GE invoice value", "ge_value")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(ks)]

    std = ["ges", "pos", "vendors", "ge_qty", "ge_value", "pend_qty", "pend_value"]
    p1 = top("s") + [
        T("s1", "Gate entries by RDC", ["rdc_code"], ["ges"], 0, 2, 4, 4, 10, None, "donut"),
        T("s2", "Pending since", ["pending_bucket"], ["ges"], 4, 2, 4, 4, 10, None, "donut"),
        T("s3", "GRC status", ["grc_status"], ["ges"], 8, 2, 4, 4, 5, None, "donut"),
        T("s4", "RDC x pending since", ["rdc_code", "pending_bucket"], std + ["max_days"], 0, 6, 12, 5, 100,
          ("max_days", "desc")),
        T("s5", "Division wise", ["rdc_code", "division"], std, 0, 11, 12, 6, 200)]
    p2 = top("d") + [
        T("d1", "Day wise - gate entry date", ["ge_date", "rdc_code"], std + ["vehicles", "max_days"], 0, 2, 12, 6, 1000,
          ("ge_date", "desc")),
        T("d2", "Day wise x GRC status", ["ge_date", "rdc_code", "grc_status"], ["ges", "pos", "ge_qty", "ge_value"],
          0, 8, 12, 6, 2000, ("ge_date", "desc"))]
    p3 = top("g") + [
        T("g0", "Aging by gate entry date", ["pending_bucket", "ge_date", "rdc_code"],
          ["max_days", "ges", "pos", "vendors", "ge_qty", "ge_value", "pend_qty", "pend_value"], 0, 2, 8, 6, 1000,
          ("max_days", "desc")),
        T("g0b", "Aging bucket", ["pending_bucket"], ["ges"], 8, 2, 4, 6, 10, None, "donut"),
        T("g1", "Gate entry / PO wise", ["ge_no", "ge_date", "po", "vendor_name"],
          ["articles", "ge_qty", "ge_value", "pend_qty", "pend_value", "max_days"], 0, 8, 12, 6, 5000, ("max_days", "desc")),
        T("g2", "Gate entry - invoice & vehicle", ["ge_no", "inv_no", "vehicle", "transporter"],
          ["ge_qty", "ge_value", "max_days"], 0, 14, 12, 6, 5000, ("max_days", "desc")),
        T("g3", "Gate entry - GRC status & crates", ["ge_no", "grc_status", "rdc_code", "lr"],
          ["crates", "ge_qty", "max_days"], 0, 20, 12, 6, 5000, ("max_days", "desc"))]
    p4 = top("v") + [
        T("v1", "Vendor wise", ["vendor", "vendor_name", "vendor_city", "rdc_code"], std + ["max_days"], 0, 2, 12, 6, 2000),
        T("v2", "Vendor x PO", ["vendor_name", "po", "po_date", "po_type"],
          ["ges", "po_qty", "po_value", "grc_qty", "pend_qty", "pend_value"], 0, 8, 12, 6, 5000, ("pend_value", "desc")),
        T("v3", "Transporter wise", ["transporter", "rdc_code"], ["ges", "vehicles", "ge_qty", "ge_value"], 0, 14, 12, 6,
          500, ("ges", "desc"))]
    p5 = top("a") + [
        T("a1", "Article details", ["ge_no", "po", "article", "article_desc"],
          ["po_qty", "rate", "po_value", "grc_qty", "pend_qty", "pend_value"], 0, 2, 12, 6, 5000, ("pend_value", "desc")),
        T("a2", "Major category wise", ["division", "sub_division", "maj_cat"], ["ges", "articles", "pend_qty", "pend_value"],
          0, 8, 12, 6, 1000, ("pend_value", "desc")),
        T("a3", "MC wise", ["mc", "mc_desc", "rdc_code"], ["ges", "articles", "pend_qty", "pend_value"], 0, 14, 12, 6,
          2000, ("pend_value", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": [{"dim": "ge_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "Day wise", "slicers": [{"dim": "ge_month"}] + SL, "visuals": p2},
             {"id": "p3", "name": "Gate entry / PO wise", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "Vendor & PO", "slicers": SL + [{"dim": "vendor_city"}], "visuals": p4},
             {"id": "p5", "name": "Article details", "slicers": SL + [{"dim": "sub_division"}, {"dim": "mc"},
                                                                       {"dim": "article"}], "visuals": p5}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "GATE ENTRY GRC PENDING Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("RDC gate entries pending GRC by RDC / day / vendor / PO / article. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_ge_grc_pending_dash.json")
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
    links = [("WM_GE_GRC_PENDING_DASHBOARD", "GATE ENTRY GRC PENDING Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == FOLDER_ID}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": code}))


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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["rdc_code"],
                                                          "measures": ["ges", "pos", "ge_qty", "ge_value"], "limit": 20})
    print("by RDC:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    folder(d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
