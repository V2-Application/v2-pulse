"""Register FA TRANSFER INVOICE vs GRN on V2Pulse (Reports > Inventory (custom:inventory) > FA TRANSFER): masters,
BI dataset, dashboard, link reports in the folder. Same pattern as RDC GATE EXIT. Run with env PE / PP (password never
stored)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "custom:inventory"
FOLDER = "FA TRANSFER"
DEPT = "FINANCE"
DS = "inv_fa_transfer"
NOTE = ("FA / asset transfers (SAP STO type ZSTA, raised on asset-transfer.v2retail.net or manually): when the invoice "
        "was created at the sending store and when the GRN was done at the destination, with aging. Pending aging = "
        "today - invoice date, GRN done = GRN date - invoice date. Live SAP, refreshed every 2 hours.")
TAGS = ["inventory", "fixed asset", "asset transfer", "grn"]
MASTERS = [
    ("inv-fa-transfer-invoice", "FA TRANSFER - Invoice wise", "V2RETAIL.PULSE.V_INV_FA_TRANSFER_INVOICE", "INVOICE_DATE",
     "One row per invoice: source and destination store, PO, delivery, PGI, invoice date / time, GRN date / time / "
     "document, qty, value, pending value, status, aging."),
    ("inv-fa-transfer-detail", "FA TRANSFER - Article detail", "V2RETAIL.PULSE.V_INV_FA_TRANSFER_DETAIL", "INVOICE_DATE",
     "PO line x article: PO, delivery, PGI, invoice, GRN qty / date / document, pending qty and value, aging."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": (desc + " " + NOTE)[:1000], "source_object": src,
                "layer": "department", "owner_dept": DEPT, "steward_name": "Anupam Singh",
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
    dims = [D("DEST_STORE", "dest", "Destination store", "Store"), D("DEST_STORE_NAME", "dest_name", "Destination name", "Store"),
            D("DEST_ZONE", "dest_zone", "Destination zone", "Store"), D("SRC_STORE", "src", "Source store", "Store"),
            D("SRC_STORE_NAME", "src_name", "Source name", "Store"), D("CREATED_VIA", "via", "Created via", "Store"),
            D("INVOICE_NO", "invoice", "Invoice no", "Invoice"), D("INVOICE_TYPE", "inv_type", "Invoice type", "Invoice"),
            D("INVOICE_CANCELLED", "cancelled", "Invoice cancelled", "Invoice"),
            D("INVOICE_DATE", "inv_date", "Invoice date", "Dates"),
            D("INVOICE_CREATED_AT", "inv_at", "Invoice created at", "Dates"),
            {"col": "INVOICE_DATE_D", "key": "inv_month", "type": "date", "grain": "month", "group": "Dates",
             "label": "Invoice month"},
            D("PO_NO", "po", "PO no", "Invoice"), D("DELIVERY_NO", "dlv", "Delivery no", "Invoice"),
            D("PGI_DATE", "pgi_date", "PGI date", "Dates"), D("GRN_DATE", "grn_date", "GRN date", "Dates"),
            D("GRN_CREATED_AT", "grn_at", "GRN created at", "Dates"), D("GRN_DOC_NO", "grn_doc", "GRN document", "GRN"),
            D("STATUS", "status", "Status", "GRN"), D("AGING_BUCKET", "bucket", "Aging bucket", "GRN"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Store")]
    meas = [M("invoices", "Invoices", "count_distinct", "INVOICE_NO"),
            M("done", "GRN done", "count_distinct", "GRN_DONE_INVOICE_NO"),
            M("pending", "GRN pending", "count_distinct", "GRN_PENDING_INVOICE_NO"),
            M("inv_value", "Invoice value", "sum", "INVOICE_VALUE", "inr"),
            M("pend_value", "Pending value", "sum", "PENDING_VALUE", "inr"),
            M("inv_qty", "Invoice qty", "sum", "INVOICE_QTY"), M("grn_qty", "GRN qty", "sum", "GRN_QTY"),
            M("pend_qty", "Pending qty", "sum", "PENDING_QTY"),
            M("avg_grn", "Avg invoice to GRN (days)", "avg", "INV_TO_GRN_DAYS"),
            M("avg_pend", "Avg pending (days)", "avg", "PENDING_DAYS"),
            M("max_pend", "Max pending (days)", "max", "PENDING_DAYS"),
            M("aging", "Aging (days)", "max", "AGING_DAYS"),
            M("dests", "Destination stores", "count_distinct", "DEST_STORE"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "FA TRANSFER INVOICE vs GRN (invoice wise)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_INV_FA_TRANSFER_INVOICE", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("inv_month", "dest", "dest_name", "src", "status", "bucket", "via")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("pend_value", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("Invoices", "invoices"), ("GRN done", "done"), ("GRN pending", "pending"), ("Pending value", "pend_value"),
              ("Avg invoice to GRN (days)", "avg_grn")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(ks)]

    store = ["invoices", "done", "pending", "inv_value", "pend_value", "avg_grn", "avg_pend", "max_pend"]
    p1 = top("s") + [
        T("s1", "Invoices by status", ["status"], ["invoices"], 0, 2, 4, 6, 10, None, "donut"),
        T("s2", "Pending invoices by aging", ["bucket"], ["pending"], 4, 2, 4, 6, 10, None, "donut"),
        T("s3", "Pending value by created via", ["via"], ["pend_value"], 8, 2, 4, 6, 10, None, "donut"),
        T("s4", "Destination store wise", ["dest", "dest_name", "dest_zone"], store, 0, 8, 12, 10, 1000),
        T("s5", "Source store wise", ["src", "src_name"], store, 0, 18, 12, 9, 1000)]
    p2 = top("a") + [
        T("a1", "Destination store x aging bucket", ["dest", "dest_name", "bucket"],
          ["pending", "pend_qty", "pend_value", "max_pend"], 0, 2, 12, 10, 2000),
        T("a2", "Source -> destination", ["src", "dest", "dest_name", "status"],
          ["invoices", "inv_value", "pend_value", "max_pend"], 0, 12, 12, 10, 2000)]
    p3 = top("i") + [
        T("i1", "Invoice wise - invoice vs GRN", ["invoice", "dest", "inv_at", "grn_at"],
          ["inv_value", "pend_value", "aging"], 0, 2, 12, 10, 5000, ("aging", "desc")),
        T("i2", "Invoice - documents", ["invoice", "po", "dlv", "grn_doc"], ["inv_qty", "grn_qty", "pend_qty"],
          0, 12, 12, 9, 5000, ("pend_qty", "desc")),
        T("i3", "Invoice - status", ["invoice", "src", "status", "bucket"], ["inv_value", "aging"], 0, 21, 12, 9, 5000,
          ("aging", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Store aging", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Invoice wise", "slicers": SL + [{"dim": "invoice"}], "visuals": p3}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "FA TRANSFER INVOICE vs GRN Dashboard", "category": "Inventory", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("Asset transfer invoice vs destination GRN by store with aging. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_fa_transfer_dash.json")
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


def folder_id():
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    for fo in tree.get("folders", []):
        if fo["name"] == FOLDER:
            return fo["id"], tree
    r = pulse.call("POST", "/api/v1/reports/folders", {"tree": TREE, "parent_id": None, "name": FOLDER,
                                                         "description": NOTE, "sort_order": 0, "audience_roles": []})
    print(r)
    return r["data"]["id"], pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]


def folder(dash_id):
    fid, tree = folder_id()
    links = [("INV_FA_TRANSFER_DASHBOARD", "FA TRANSFER INVOICE vs GRN Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": DEPT,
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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["status"],
                                                          "measures": ["invoices", "pend_value", "avg_grn"], "limit": 20})
    print("by status:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    fid = folder(d)
    print("folder", fid, "dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
