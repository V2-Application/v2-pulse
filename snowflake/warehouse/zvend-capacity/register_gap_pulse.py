"""VENDOR CAPACITY GAP on V2Pulse (user 30-10-2026: "make the dashboard also to see the gap in this master").
Masters vendor-capacity-gap (vendor wise) + vendor-capacity-gap-field (field wise) in masters SOURCING > Vendors,
BI dataset src_vend_cap_gap + dashboard, link reports in Reports dept:SOURCING folder "Vendors".
Views from create_gap_view.py. Run with env PE / PP (password never stored). Safe to re-run."""
import json
import os
import sys

os.environ.setdefault("MSYS_NO_PATHCONV", "1")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\GE GRC PENDING REPORT\automation")
import pulse  # noqa: E402

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

from create_gap_view import FIELDS  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:SOURCING"
MASTER_FOLDER = "dd183c9c-f329-45cb-b7e8-82cd67ccfdd5"   # masters SOURCING > VENDOR CAPACITY MASTER
REPORT_FOLDER_NAME = "Vendors"
DS = "src_vend_cap_gap"
NOTE = ("GAP in the vendor capacity master (SAP ZVEND_CAPACITY): fields left blank per vendor, and merchandise vendors "
        "with a ZMNB PO since 01-04-2026 but NO capacity record. Missing = blank, '-', NA; for monthly production "
        "capacity, yearly turnover qty and total final V2 qty also 0 (SAP stores 0 when not entered). 23 fields checked. "
        "Vendor created on = SAP vendor master (LFA1) creation date. Daily refresh after the ~05:15 IST SAP sync.")
TAGS = ["vendor", "capacity", "sourcing", "gap", "mdm"]
MASTERS = [
    ("vendor-capacity-gap", "VENDOR CAPACITY GAP - Vendor wise", "V2RETAIL.PULSE.V_SRC_VEND_CAP_GAP", "FIELDS_MISSING", "desc",
     "One row per vendor: fields missing, fill %, list of missing fields, PO count this FY, vendor created on."),
    ("vendor-capacity-gap-field", "VENDOR CAPACITY GAP - Field wise", "V2RETAIL.PULSE.V_SRC_VEND_CAP_GAP_FIELD", "SEQ", "asc",
     "One row per capacity field: vendors filled / missing and fill %."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, _, desc in MASTERS:
        body = {"code": code, "name": name, "description": (desc + " " + NOTE)[:1000], "source_object": src,
                "layer": "central", "owner_dept": "SOURCING", "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": TAGS, "refresh_note": NOTE, "scope_column": None,
                "audience_roles": [], "cache_seconds": 900, "default_sort": None, "can_export": True}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        body["columns"] = pulse.call("GET", f"/api/v1/masters/{code}")["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))
    tree = pulse.call("GET", "/api/v1/masters/tree?tree=dept:SOURCING")["data"]
    have = {(i.get("master") or {}).get("code") for i in tree["items"]}
    for n, (code, *_) in enumerate(MASTERS):
        if code not in have:
            print(pulse.call("POST", f"/api/v1/masters/folders/{MASTER_FOLDER}/items",
                             {"kind": "master", "master_code": code, "sort_order": 40 + n}))


def D(col, key, label, group="Vendor", typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


MISS = [M("m_" + c.lower()[:24], lbl, "sum", "MISS_" + c) for c, lbl, _ in FIELDS]


def dataset():
    dims = [D("VENDOR_CODE", "vendor", "Vendor code"), D("VENDOR_NAME", "vendor_name", "Vendor name"),
            D("CITY", "city", "City"), D("VENDOR_TYPE", "vendor_type", "Vendor type"),
            D("VENDOR_CREATED_ON", "vendor_created", "Vendor created on"),
            {"col": "VENDOR_CREATED_ON", "key": "vendor_created_month", "type": "date", "grain": "month",
             "group": "Vendor", "label": "Vendor created month"},
            D("IN_CAPACITY_MASTER", "in_master", "In capacity master", "Gap"),
            D("GAP_STATUS", "gap_status", "Gap status", "Gap"),
            D("MISSING_FIELDS", "missing_fields", "Missing fields", "Gap"),
            D("CAPACITY_CREATED_ON", "cap_created", "Capacity entry date", "Gap"),
            D("CAPACITY_CREATED_BY", "cap_created_by", "Capacity entered by", "Gap"),
            D("PO_THIS_FY", "po_fy", "PO this FY (ZMNB)", "PO"), D("LAST_PO_DATE", "last_po", "Last PO date", "PO"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed")]
    meas = [M("vendors", "Vendors", "sum", "VENDORS"), M("in_master_n", "In capacity master", "sum", "VENDORS_IN_MASTER"),
            M("no_record", "No capacity record", "sum", "VENDORS_NO_RECORD"),
            M("fields_missing", "Fields missing", "sum", "FIELDS_MISSING"),
            M("fields_filled", "Fields filled", "sum", "FIELDS_FILLED"),
            M("fields_total", "Fields checked", "sum", "FIELDS_TOTAL"),
            M("fill_pct", "Fill %", "ratio", None, "pct", num="fields_filled", den="fields_total"),
            M("po_count", "POs this FY", "sum", "PO_COUNT_FY")] + MISS + [dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "VENDOR CAPACITY GAP", "description": NOTE, "source_object": "V2RETAIL.PULSE.V_SRC_VEND_CAP_GAP",
          "dimensions": dims, "measures": meas, "snapshot_dim": None, "scope_column": None, "status": "live",
          "audience_roles": [], "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("in_master", "gap_status", "vendor_created_month", "vendor_type", "city",
                               "cap_created_by", "po_fy")]

    def T(id, title, dims, meas, x, y, w, h, limit=1000, sort=("fields_missing", "desc"), **kw):
        v = {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit, **kw}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("Vendors", "vendors"), ("In capacity master", "in_master_n"), ("No capacity record", "no_record"),
              ("Fill %", "fill_pct"), ("Fields missing", "fields_missing")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0,
                 "w": 2, "h": 2} for i, (t, m) in enumerate(ks)]

    half = (len(MISS) + 1) // 2
    std = ["vendors", "in_master_n", "no_record", "fill_pct", "fields_missing", "po_count"]
    p1 = top("s") + [
        T("s1", "Gap status", ["gap_status"], ["vendors", "fill_pct", "fields_missing", "po_count"], 0, 2, 6, 5, 20,
          ("vendors", "desc")),
        T("s2", "Capacity entered by", ["cap_created_by"], std, 6, 2, 6, 5, 100, ("vendors", "desc")),
        T("s3", "Vendors missing each field (1 of 2)", [], [m["key"] for m in MISS[:half]], 0, 7, 12, 3, 1, None,
          totals=False),
        T("s4", "Vendors missing each field (2 of 2)", [], [m["key"] for m in MISS[half:]], 0, 10, 12, 3, 1, None,
          totals=False),
        T("s5", "Vendor type", ["vendor_type"], std, 0, 13, 6, 6, 100, ("vendors", "desc")),
        T("s6", "Vendor created month", ["vendor_created_month"], std, 6, 13, 6, 6, 200, ("vendor_created_month", "desc"))]
    p2 = top("v") + [
        T("v1", "Vendor wise gap (most fields missing first)",
          ["vendor", "vendor_name", "city", "vendor_type", "vendor_created", "gap_status", "missing_fields"],
          ["fields_missing", "fill_pct", "po_count"], 0, 2, 12, 12, 5000)]
    p3 = top("n") + [
        T("n1", "Merchandise vendors with PO this FY but NO capacity record (use slicer In capacity master = NO)",
          ["vendor", "vendor_name", "city", "vendor_created", "last_po", "in_master"],
          ["po_count", "no_record"], 0, 2, 12, 12, 5000, ("no_record", "desc"))]
    pages = [{"id": "p1", "name": "Gap summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Vendor wise gap", "slicers": SL + [{"dim": "vendor_name"}], "visuals": p2},
             {"id": "p3", "name": "No capacity record", "slicers": SL + [{"dim": "vendor_name"}], "visuals": p3}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "VENDOR CAPACITY GAP Dashboard", "category": "Sourcing", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [], "description": NOTE[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_vend_cap_gap_dash.json")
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


def report_folder():
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    for fo in tree.get("folders", []):
        if fo.get("name", "").strip().upper() == REPORT_FOLDER_NAME.upper():
            return fo["id"], tree
    r = pulse.call("POST", "/api/v1/reports/folders", {"tree": TREE, "parent_id": None, "name": REPORT_FOLDER_NAME,
                                                       "description": "Vendor masters and gap reports", "sort_order": 50,
                                                       "audience_roles": []})
    return (r.get("data") or r)["id"], pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]


def folder(dash_id):
    fid, tree = report_folder()
    links = [("SRC_VEND_CAP_GAP_DASHBOARD", "VENDOR CAPACITY GAP Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir={d}") for c, n, _, s, d, _ in MASTERS]
    links.append(("VENDOR_CAPACITY_MASTER", "Vendor capacity master", f"{pulse.B}/masters/view/vendor-capacity?sort=VENDOR_CREATED_ON&dir=desc"))
    have = {(i.get("report") or {}).get("code") or i.get("report_code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for n, (code, name, url) in enumerate(links):
        body = {"code": code, "name": name, "description": NOTE, "layer": "central", "owner_dept": "SOURCING",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items",
                             {"kind": "report", "report_code": code, "sort_order": (n + 1) * 10}))
    print("report folder", fid)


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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["gap_status"],
                                                          "measures": ["vendors", "fill_pct", "po_count"], "limit": 20})
    print("by gap status:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS + [("vendor-capacity",)]:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:200])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    folder(d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
