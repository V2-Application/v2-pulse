"""Register RDC GRC DAY WISE on V2Pulse (Reports > dept:WAREHOUSE > folder 6cff05fc): masters, BI dataset, dashboard,
link reports in the folder. Same pattern as GATE ENTRY GRC PENDING. Run with env PE / PP (password never stored)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
FOLDER_ID = "6cff05fc-b4b0-4104-abb6-2e70394f4861"   # folder given by the user (26-10)
DS = "wm_rdc_grc"
NOTE = ("PO goods receipts (GRC, SAP MATDOC 101 less 102 reversals) at the RDCs DH24 / DW01 / DK04, day wise: "
        "merchandise (51*), non-trade (52*), service, fabric, subcontract POs; STO receipts are not included. "
        "GRC document, PO, vendor, gate entry (DH24 / DW01, from Aug-26), user, article hierarchy, net qty / value. "
        "From 01-04-2026, Snowflake only (SAP copy lags up to a day), refreshed hourly.")
TAGS = ["warehouse", "rdc", "grc", "goods receipt"]
MASTERS = [
    ("wm-rdc-grc-date", "RDC GRC - Day wise", "V2RETAIL.PULSE.V_WM_RDC_GRC_DATE", "GRC_DATE",
     "RDC x GRC date x GRC type: GRC documents, POs, vendors, articles, qty, value."),
    ("wm-rdc-grc-doc", "RDC GRC - Document / PO wise", "V2RETAIL.PULSE.V_WM_RDC_GRC_DOC", "GRC_DATE",
     "One row per GRC material document: PO, vendor, gate entry, user, articles, qty, value."),
    ("wm-rdc-grc-detail", "RDC GRC - Article details", "V2RETAIL.PULSE.V_WM_RDC_GRC_DETAIL", "GRC_DATE",
     "GRC material document line x article with hierarchy, GRC / reversal / net qty, net value."),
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
    dims = [D("RDC_CODE", "rdc_code", "RDC", "GRC"), D("RDC", "rdc", "RDC name", "GRC"),
            D("GRC_DATE", "grc_date", "GRC date", "GRC"),
            {"col": "GRC_DATE_D", "key": "grc_month", "type": "date", "grain": "month", "group": "GRC", "label": "GRC month"},
            D("GRC_TIME", "grc_time", "GRC time", "GRC"), D("GRC_USER", "grc_user", "GRC user", "GRC"),
            D("MAT_DOC", "mat_doc", "GRC document", "GRC"), D("MVT_TYPE", "mvt", "Movement type", "GRC"),
            D("LINE_STATUS", "line_status", "Line status", "GRC"), D("SLOC", "sloc", "SLOC", "GRC"),
            D("GRC_TYPE", "grc_type", "GRC type", "GRC"),
            D("PO_NO", "po", "PO no", "Vendor & PO"), D("PO_TYPE", "po_type", "PO type", "Vendor & PO"),
            D("PO_DATE", "po_date", "PO date", "Vendor & PO"), D("PURCH_GROUP", "purch_group", "Purchase group", "Vendor & PO"),
            D("VENDOR_CODE", "vendor", "Vendor code", "Vendor & PO"), D("VENDOR_NAME", "vendor_name", "Vendor name", "Vendor & PO"),
            D("VENDOR_CITY", "vendor_city", "Vendor city", "Vendor & PO"),
            D("DELIVERY_NOTE", "dlv_note", "Delivery note / invoice", "Vendor & PO"),
            D("GATE_ENTRY_NO", "ge_no", "Gate entry no", "Gate entry"), D("GATE_ENTRY_DATE", "ge_date", "Gate entry date", "Gate entry"),
            D("VEHICLE_NO", "vehicle", "Vehicle no", "Gate entry"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article desc", "Article"),
            D("MC_CODE", "mc", "MC code", "Article"), D("MC_DESC", "mc_desc", "MC desc", "Article"),
            D("SEGMENT", "segment", "Segment", "Article"), D("DIVISION", "division", "Division", "Article"),
            D("SUB_DIVISION", "sub_division", "Sub division", "Article"),
            D("MAJ_CATEGORY", "maj_cat", "Major category", "Article"),
            D("SIZE", "size", "Size", "Article"), D("COLOR", "color", "Color", "Article"), D("UOM", "uom", "UoM", "Article"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "GRC")]
    meas = [M("docs", "GRC documents", "count_distinct", "MAT_DOC"),
            M("pos", "POs", "count_distinct", "PO_NO"), M("vendors", "Vendors", "count_distinct", "VENDOR_CODE"),
            M("articles", "Articles", "count_distinct", "ARTICLE"),
            M("ges", "Gate entries", "count_distinct", "GATE_ENTRY_NO"),
            M("vehicles", "Vehicles", "count_distinct", "VEHICLE_NO"),
            M("days", "GRC days", "count_distinct", "GRC_DATE"),
            M("grc_qty", "GRC qty", "sum", "GRC_QTY"), M("rev_qty", "Reversal qty", "sum", "REVERSAL_QTY"),
            M("net_qty", "Net GRC qty", "sum", "NET_QTY"),
            M("net_value", "Net GRC value", "sum", "NET_VALUE", "inr"),
            M("avg_tat", "Avg GE to GRC days", "avg", "GE_TO_GRC_DAYS"),
            M("max_tat", "Max GE to GRC days", "max", "GE_TO_GRC_DAYS"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "RDC GRC DAY WISE (GRC document line x article)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_RDC_GRC_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("grc_date", "rdc_code", "grc_type", "vendor_name", "po", "mat_doc", "segment",
                               "division", "maj_cat", "grc_user")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("net_value", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("GRC documents", "docs"), ("POs", "pos"), ("Vendors", "vendors"), ("Net GRC qty", "net_qty"),
              ("Net GRC value", "net_value")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(ks)]

    std = ["docs", "pos", "vendors", "articles", "net_qty", "net_value"]
    p1 = top("s") + [
        T("s1", "Net GRC value by RDC", ["rdc_code"], ["net_value"], 0, 2, 4, 4, 10, None, "donut"),
        T("s2", "GRC type", ["grc_type"], ["net_value"], 4, 2, 4, 4, 10, None, "donut"),
        T("s3", "Division", ["division"], ["net_value"], 8, 2, 4, 4, 15, None, "donut"),
        T("s4", "RDC x GRC type", ["rdc_code", "grc_type"], std + ["days"], 0, 6, 12, 5, 100),
        T("s5", "RDC x month", ["grc_month", "rdc_code"], std + ["days"], 0, 11, 12, 6, 200, ("grc_month", "desc"))]
    p2 = top("d") + [
        T("d1", "Day wise - RDC", ["grc_date", "rdc_code"], std + ["ges", "rev_qty"], 0, 2, 12, 7, 2000,
          ("grc_date", "desc")),
        T("d2", "Day wise - RDC x GRC type", ["grc_date", "rdc_code", "grc_type"], std, 0, 9, 12, 6, 3000,
          ("grc_date", "desc")),
        T("d3", "Day wise - RDC x segment x division", ["grc_date", "rdc_code", "segment", "division"], ["docs", "articles", "net_qty", "net_value"],
          0, 15, 12, 6, 5000, ("grc_date", "desc"))]
    p3 = top("g") + [
        T("g1", "GRC document wise", ["grc_date", "mat_doc", "po", "vendor_name"],
          ["articles", "grc_qty", "rev_qty", "net_qty", "net_value"], 0, 2, 12, 7, 5000, ("grc_date", "desc")),
        T("g2", "GRC document - gate entry & TAT", ["mat_doc", "ge_no", "ge_date", "vehicle"],
          ["net_qty", "net_value", "max_tat"], 0, 9, 12, 6, 5000, ("max_tat", "desc")),
        T("g3", "GRC user wise", ["grc_user", "rdc_code"], ["docs", "pos", "days", "net_qty", "net_value"], 0, 15, 12, 6,
          500, ("docs", "desc"))]
    p4 = top("v") + [
        T("v1", "Vendor wise", ["vendor", "vendor_name", "vendor_city", "rdc_code"], std + ["days"], 0, 2, 12, 6, 2000),
        T("v2", "Vendor x PO", ["vendor_name", "po", "po_date", "po_type"], ["docs", "grc_qty", "rev_qty", "net_qty", "net_value"],
          0, 8, 12, 6, 5000),
        T("v3", "Purchase group wise", ["purch_group", "rdc_code"], std, 0, 14, 12, 5, 500)]
    p5 = top("a") + [
        T("a1", "Article details", ["mat_doc", "po", "article", "article_desc"], ["grc_qty", "rev_qty", "net_qty", "net_value"],
          0, 2, 12, 6, 5000),
        T("a2", "Major category wise", ["segment", "division", "sub_division", "maj_cat"], ["docs", "articles", "net_qty", "net_value"],
          0, 8, 12, 6, 1000),
        T("a3", "MC wise", ["mc", "mc_desc", "rdc_code"], ["docs", "articles", "net_qty", "net_value"], 0, 14, 12, 6, 2000)]
    pages = [{"id": "p1", "name": "Summary", "slicers": [{"dim": "grc_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "Day wise", "slicers": [{"dim": "grc_month"}] + SL, "visuals": p2},
             {"id": "p3", "name": "GRC document wise", "slicers": SL + [{"dim": "ge_no"}, {"dim": "line_status"}],
              "visuals": p3},
             {"id": "p4", "name": "Vendor & PO", "slicers": SL + [{"dim": "vendor_city"}, {"dim": "purch_group"}],
              "visuals": p4},
             {"id": "p5", "name": "Article details", "slicers": SL + [{"dim": "sub_division"}, {"dim": "mc"},
                                                                       {"dim": "article"}], "visuals": p5}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "RDC GRC DAY WISE Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("RDC goods receipts (GRC) by RDC / day / GRC type / vendor / PO / article. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_rdc_grc_dash.json")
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
    links = [("WM_RDC_GRC_DASHBOARD", "RDC GRC DAY WISE Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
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
                                                          "measures": ["docs", "pos", "net_qty", "net_value"], "limit": 20})
    print("by RDC:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    if "--peek" in sys.argv:   # show the target folder before touching anything
        t = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
        print([f for f in t.get("folders", []) if f.get("id") == FOLDER_ID])
        print([(i.get("report") or {}).get("code") for i in t.get("items", []) if i.get("folder_id") == FOLDER_ID])
        sys.exit()
    masters()
    dataset()
    d = dashboard()
    folder(d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
