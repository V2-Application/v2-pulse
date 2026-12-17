"""Register GRC vs Putaway on V2Pulse: masters, BI dataset, dashboard, folder + link reports
under Reports > Warehouse (dept:WAREHOUSE). Same pattern as HU Swap / HUB PRD.
Run with env PE (emp code) / PP (password)."""
import json

import pulse

TREE = "dept:WAREHOUSE"
FOLDER = "GRC vs Putaway"
MASTERS = [
    ("wm-grc-vs-putaway-date", "GRC vs Putaway - Date wise", "V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_DATE", "GRC_SCAN_DATE",
     "RDC GRC vs putaway per plant x GRC scan date: crates scanned / putaway done / pending, GRC, scan, putaway and pending qty."),
    ("wm-grc-vs-putaway-po", "GRC vs Putaway - PO wise", "V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_PO", "GRC_SCAN_DATE",
     "RDC PO wise GRC vs putaway, date wise: per plant x GRC scan date x PO x GE doc."),
    ("wm-putaway-pending-crates", "Putaway Pending Crates", "V2RETAIL.PULSE.V_WM_PUTAWAY_PENDING_CRATES", "AGEING_DAYS",
     "RDC crates with bin not updated (putaway pending) with ageing and ageing bucket."),
]
NOTE = ("Source BRONZE.ZWM_ITEM_PUTWAY (DH24/DW01), loads ~04:30 IST. Crate with bin updated = putaway done. "
        "Snowflake copy keeps the bin as at scan day, so pending is overstated until the load re-pulls recent days.")


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
                "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": ["warehouse", "putaway", "grc"],
                "refresh_note": NOTE, "scope_column": None, "audience_roles": [], "cache_seconds": 1800,
                "default_sort": None}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        full = pulse.call("GET", f"/api/v1/masters/{code}")
        body["columns"] = full["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def D(col, key, label, group, typ="text", grain=None):
    d = {"col": col, "key": key, "type": typ, "group": group, "label": label}
    if grain:
        d["grain"] = grain
    return d


def M(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


def dashboard():
    dims = [D("GRC_SCAN_DATE", "grc_month", "GRC month", "Time", "date", "month"),
            D("GRC_SCAN_DATE", "grc_week", "GRC week", "Time", "date", "week"),
            D("GRC_SCAN_DATE", "grc_date", "GRC scan date", "Time", "date"),
            D("RDC", "rdc", "RDC", "RDC"), D("PLANT", "plant", "Plant", "RDC"),
            D("CRATE_STATUS", "crate_status", "Crate status", "RDC"), D("AGEING_BUCKET", "ageing_bucket", "Ageing bucket", "RDC"),
            D("SCANNED_BY", "scanned_by", "Scanned by", "RDC"),
            D("PO_NO", "po", "PO no", "Document"), D("GE_DOC", "ge_doc", "GE doc", "Document"),
            D("BILL_NO", "bill_no", "Bill no", "Document"), D("GRC_NO", "grc_no", "GRC no", "Document"),
            D("CRATE", "crate", "Crate", "Crate"), D("ARTICLE", "article", "Article", "Crate")]
    meas = [M("crates", "Crates scanned", "count_distinct", "CRATE_KEY"),
            M("crates_done", "Crates putaway done", "count_distinct", "DONE_CRATE_KEY"),
            M("crates_pend", "Crates pending", "count_distinct", "PENDING_CRATE_KEY"),
            M("po_count", "PO count", "count_distinct", "PO_NO"),
            M("grc_qty", "GRC qty", "sum", "GRC_QTY"), M("scan_qty", "Scan qty", "sum", "SCAN_QTY"),
            M("put_qty", "Putaway qty", "sum", "PUTAWAY_QTY"), M("pend_qty", "Pending qty", "sum", "PENDING_QTY"),
            M("avg_age", "Avg ageing (days)", "avg", "AGEING_DAYS"), M("max_age", "Max ageing (days)", "max", "AGEING_DAYS")]
    ds = {"code": "wm_grc_vs_putaway", "name": "GRC vs Putaway (crate x article)",
          "description": "RDC inbound: GE/GRC crate scanning vs putaway (bin updated against crate). DH24 FRK-RDC, DW01 KOL-RDC.",
          "source_object": "V2RETAIL.PULSE.V_WM_GRC_VS_PUTAWAY_LINES", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 1800,
          "refresh_note": NOTE}
    print(pulse.call("PUT", "/api/v1/admin/bi/datasets/wm_grc_vs_putaway", ds))

    SL = [{"dim": d} for d in ("grc_month", "grc_week", "grc_date", "rdc", "crate_status", "ageing_bucket")]

    def kpis(p):
        ks = [("Crates scanned", "crates"), ("Crates putaway done", "crates_done"), ("Crates pending", "crates_pend"),
              ("Pending qty", "pend_qty")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("crates", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    std = ["crates", "crates_done", "crates_pend", "grc_qty", "scan_qty", "put_qty", "pend_qty"]
    p1 = kpis("s") + [
        T("c1", "Crate status", ["crate_status"], ["crates"], 0, 2, 4, 6, 10, None, "donut"),
        T("c2", "RDC x ageing bucket (crates)", ["rdc", "ageing_bucket"], ["crates"], 4, 2, 8, 6, 100, None, "matrix"),
        T("t1", "RDC wise", ["rdc"], std + ["po_count", "max_age"], 0, 8, 12, 4, 10, ("crates", "desc")),
        T("t2", "Date wise", ["grc_date", "rdc"], std + ["po_count"], 0, 12, 12, 8, 2000, ("grc_date", "desc"))]
    p2 = kpis("p") + [
        T("po1", "PO wise GRC vs putaway (latest 5,000 in the filter)",
          ["grc_date", "rdc", "po", "ge_doc"], std + ["max_age"], 0, 2, 12, 14, 5000, ("grc_date", "desc"))]
    p3 = kpis("c") + [
        T("cr1", "Pending crates (oldest 5,000 in the filter)",
          ["grc_date", "rdc", "po", "crate"], ["scan_qty", "grc_qty", "pend_qty", "max_age"], 0, 2, 12, 14, 5000,
          ("grc_date", "asc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "PO wise", "slicers": SL + [{"dim": "po"}], "visuals": p2},
             {"id": "p3", "name": "Pending crates", "slicers": SL + [{"dim": "po"}, {"dim": "crate"}], "visuals": p3}]
    rep = {"name": "GRC vs Putaway Dashboard", "category": "Warehouse", "visibility": "library", "status": "published",
           "dataset": "wm_grc_vs_putaway", "audience_roles": [],
           "description": "RDC GRC vs putaway: filter by GRC date / week / month, RDC, crate status, ageing bucket; cards follow the filters. " + NOTE,
           "definition": {"pages": pages}}
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    json.dump(r, open("pulse_dash_created.json", "w"), default=str)
    return (r.get("data") or r)["id"]


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 930, "audience_roles": [],
                        "description": "RDC (DH24/DW01) GRC / crate scanning vs putaway reports and dashboard."})
        fid = (r.get("data") or r)["id"]
    links = [("WM_GRC_VS_PUTAWAY_DASHBOARD", "GRC vs Putaway Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": ["warehouse", "putaway", "grc"]}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))


if __name__ == "__main__":
    masters()
    folder(dashboard())
