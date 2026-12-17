"""Register RDC BULK BIN REPORT on V2Pulse (Reports > dept:WAREHOUSE > folder 3b205235): masters, BI dataset,
dashboard, link reports in the folder. Same pattern as RDC BIN MOVEMENT. Run with env PE / PP (password never stored)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\GE GRC PENDING REPORT\automation")
import pulse  # noqa: E402

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
FOLDER_ID = "3b205235-b421-4ccd-9eb9-9748b3b28e47"
DS = "wm_rdc_bulk_bin"
NOTE = ("RDC bulk bins = SAP bin master LAGP picking area BLK (bulk bin) / BLF (MSA floor bins), DH24 FRK-RDC and DW01 "
        "KOL-RDC, all storage types. Content = WM stock (LQUA snapshot) + pallets parked in the bins (ZCLA_PALETTE) and "
        "their HUs (ZCLA_HU -> VEKP / VEPO) with current HU status; only HUs still RDC-IN PALLET count in closing stock. "
        "Op / cl stock, today and MTD in / out, picking pending, value = qty x MAP, last movement aging, hierarchy. "
        "Snowflake + live SAP HU lookups, refreshed daily 07:45 and 10:45 IST.")
TAGS = ["warehouse", "rdc", "bulk bin", "pallet", "hu"]
MASTERS = [
    ("wm-rdc-bulk-bin-summary", "RDC BULK BIN - Summary", "V2RETAIL.PULSE.V_WM_RDC_BULK_BIN_SUMMARY", "CL_STK_QTY",
     "RDC x LOB x storage type x bin type x content x HU status: bins, pallets, HUs, articles, stock, value, movement."),
    ("wm-rdc-bulk-bin-bin", "RDC BULK BIN - Bin wise", "V2RETAIL.PULSE.V_WM_RDC_BULK_BIN_BIN", "CL_STK_QTY",
     "One row per bulk / MSA floor bin: pallets (count + list), HUs in bin vs left, articles single / mix, WM vs pallet "
     "stock, op / cl / in / out, pick pending, aging."),
    ("wm-rdc-bulk-bin-detail", "RDC BULK BIN - Bin x pallet x HU x article", "V2RETAIL.PULSE.V_WM_RDC_BULK_BIN_DETAIL",
     "CL_STK_QTY", "Bin x pallet x HU x article with HU status, status date, HU destination, hierarchy, stock and movement."),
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
    dims = [D("RDC_CODE", "rdc_code", "RDC", "Bin"), D("RDC", "rdc", "RDC name", "Bin"), D("LOB", "lob", "LOB", "Bin"),
            D("SLOC", "sloc", "SLOC", "Bin"), D("FLOOR", "floor", "Floor", "Bin"), D("SECTION", "section", "Section", "Bin"),
            D("ROW_NO", "row_no", "Row", "Bin"), D("GONDOLA", "gondola", "Gondola", "Bin"),
            D("STORAGE_TYPE", "lgtyp", "Storage type", "Bin"), D("BIN", "bin", "Bin", "Bin"),
            D("BIN_TYPE", "bin_type", "Bin type (bulk / MSA floor)", "Bin"),
            D("BIN_STATUS", "bin_status", "Bin status (full / empty)", "Bin"), D("BIN_GF", "bin_gf", "Bin G1 / F1", "Bin"),
            D("CONTENT", "content", "Content", "Pallet & HU"), D("PALLET", "pallet", "Pallet", "Pallet & HU"),
            D("HU_NO", "hu", "HU no", "Pallet & HU"), D("HU_TYPE", "hu_type", "HU type", "Pallet & HU"),
            D("HU_STATUS", "hu_status", "Current HU status", "Pallet & HU"),
            D("IN_BIN", "in_bin", "In bin / left bin", "Pallet & HU"),
            D("STATUS_DATE", "status_date", "HU status date", "Pallet & HU"),
            D("HU_DEST", "hu_dest", "HU destination", "Pallet & HU"),
            D("AGING_BUCKET", "aging_bucket", "Last movement aging", "Movement"),
            D("LAST_MOVEMENT_DATE", "last_mov", "Last movement date", "Movement"),
            D("CL_DATE", "cl_date", "Closing date", "Movement"),
            D("SEGMENT", "segment", "Segment", "Article"), D("DIVISION", "division", "Division", "Article"),
            D("SUB_DIVISION", "sub_division", "Sub division", "Article"),
            D("MAJ_CATEGORY", "maj_cat", "Major category", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article desc", "Article"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Movement")]
    meas = [M("bins", "Bins", "count_distinct", "RDC_BIN"), M("full_bins", "Full bins", "count_distinct", "FULL_BIN_KEY"),
            M("empty_bins", "Empty bins", "count_distinct", "EMPTY_BIN_KEY"),
            M("pallets", "Pallets in bin", "count_distinct", "PALLET_IN_BIN_KEY"),
            M("hus_in", "HUs in bin", "count_distinct", "HU_IN_BIN_KEY"),
            M("hus_left", "HUs left bin", "count_distinct", "HU_LEFT_BIN_KEY"),
            M("articles", "Articles in stock", "count_distinct", "STOCK_ART_KEY"),
            M("op_qty", "OP stock qty", "sum", "OP_STK_QTY"), M("cl_qty", "CL stock qty", "sum", "CL_STK_QTY"),
            M("cl_val", "CL stock value", "sum", "CL_STK_VAL", "inr"),
            M("td_in", "TD IN qty", "sum", "TD_IN_QTY"), M("td_out", "TD OUT qty", "sum", "TD_OUT_QTY"),
            M("mtd_in", "MTD IN qty", "sum", "MTD_IN_QTY"), M("mtd_out", "MTD OUT qty", "sum", "MTD_OUT_QTY"),
            M("pend_qty", "Pick pending qty", "sum", "PICK_PEND_QTY"), M("hu_qty", "HU qty", "sum", "HU_QTY"),
            M("max_aging", "Aging days (last movement)", "max", "AGING_DAYS"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "RDC BULK BIN (bin x pallet x HU x article)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_RDC_BULK_BIN_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("rdc_code", "lob", "lgtyp", "bin_type", "content", "in_bin", "hu_status", "segment",
                               "division", "maj_cat", "bin")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("cl_qty", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("Bulk bins", "bins"), ("Pallets in bin", "pallets"), ("HUs in bin", "hus_in"), ("CL stock qty", "cl_qty"),
              ("CL stock value", "cl_val")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(ks)]

    stk = ["op_qty", "cl_qty", "cl_val", "td_in", "td_out", "mtd_in", "mtd_out", "pend_qty"]
    cnt = ["bins", "full_bins", "pallets", "hus_in", "articles"]
    p1 = top("s") + [
        T("s1", "CL stock by content", ["content"], ["cl_qty"], 0, 2, 4, 4, 5, None, "donut"),
        T("s2", "Bins by bin type", ["bin_type"], ["bins"], 4, 2, 4, 4, 5, None, "donut"),
        T("s3", "HUs by current status", ["hu_status"], ["hu_qty"], 8, 2, 4, 4, 15, None, "donut"),
        T("s4", "RDC x bin type", ["rdc_code", "bin_type"], cnt + stk, 0, 6, 12, 4, 20),
        T("s5", "RDC x LOB x storage type x content", ["rdc_code", "lob", "lgtyp", "bin_type", "content"], cnt + stk,
          0, 10, 12, 6, 200),
        T("s6", "RDC x segment x division", ["rdc_code", "segment", "division"], cnt + ["cl_qty", "cl_val", "td_in", "td_out"],
          0, 16, 12, 6, 300)]
    p2 = top("b") + [
        T("b1", "Bin wise", ["rdc_code", "lgtyp", "bin", "bin_type"],
          ["pallets", "hus_in", "hus_left", "articles"] + stk + ["max_aging"], 0, 2, 12, 7, 5000),
        T("b2", "Bin location", ["rdc_code", "floor", "section", "row_no"], cnt + ["cl_qty", "cl_val", "td_in", "td_out"],
          0, 9, 12, 6, 3000),
        T("b3", "Bin aging (in-bin stock)", ["rdc_code", "aging_bucket"], cnt + ["cl_qty", "cl_val", "max_aging"],
          0, 15, 12, 5, 50, ("max_aging", "desc"))]
    p3 = top("h") + [
        T("h1", "HU status (all HUs ever on a bulk pallet)", ["rdc_code", "in_bin", "hu_status"],
          ["hus_in", "hus_left", "hu_qty", "cl_qty"], 0, 2, 12, 5, 100, ("hu_qty", "desc")),
        T("h2", "Pallet wise (in bin)", ["rdc_code", "bin", "pallet"], ["hus_in", "articles", "cl_qty", "cl_val", "max_aging"],
          0, 7, 12, 6, 5000),
        T("h3", "HU wise", ["rdc_code", "bin", "pallet", "hu", "hu_status", "status_date"], ["hu_qty", "cl_qty"],
          0, 13, 12, 7, 5000, ("hu_qty", "desc")),
        T("h4", "HUs left bin - destination", ["rdc_code", "hu_status", "hu_dest"], ["hus_left", "hu_qty"], 0, 20, 12, 6,
          2000, ("hus_left", "desc"))]
    p4 = top("a") + [
        T("a1", "Segment x division wise", ["rdc_code", "segment", "division"], ["bins", "articles"] + stk, 0, 2, 12, 5, 300),
        T("a2", "Major category wise (seg > div > sub div > maj cat)",
          ["rdc_code", "segment", "division", "sub_division", "maj_cat"], ["bins", "articles"] + stk, 0, 7, 12, 6, 3000),
        T("a3", "Bin x article details", ["rdc_code", "bin", "segment", "division", "article", "article_desc"],
          ["cl_qty", "cl_val", "td_in", "td_out", "pend_qty", "max_aging"], 0, 13, 12, 7, 5000)]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Bin wise", "slicers": SL + [{"dim": "floor"}, {"dim": "section"}, {"dim": "bin_status"},
                                                               {"dim": "aging_bucket"}], "visuals": p2},
             {"id": "p3", "name": "Pallet & HU", "slicers": SL + [{"dim": "pallet"}, {"dim": "hu"}, {"dim": "hu_dest"}],
              "visuals": p3},
             {"id": "p4", "name": "Article wise", "slicers": SL + [{"dim": "sub_division"}, {"dim": "article"}],
              "visuals": p4}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "RDC BULK BIN Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("RDC bulk / MSA floor bins by RDC / bin / pallet / HU / article. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_rdc_bulk_bin_dash.json")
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
    links = [("WM_RDC_BULK_BIN_DASHBOARD", "RDC BULK BIN Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["rdc_code", "bin_type"],
                                                          "measures": ["bins", "pallets", "hus_in", "cl_qty"], "limit": 20})
    print("by RDC:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    print(json.dumps([f.get("name") for f in pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
                      .get("folders", []) if f.get("id") == FOLDER_ID]))
    masters()
    dataset()
    d = dashboard()
    folder(d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
