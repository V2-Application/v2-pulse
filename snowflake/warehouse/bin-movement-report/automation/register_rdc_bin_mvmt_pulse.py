"""Register RDC BIN MOVEMENT REPORT on V2Pulse (Reports > dept:WAREHOUSE > folder 1022dfd3): masters, BI dataset,
dashboard, link reports in the folder. Same pattern as GATE ENTRY GRC PENDING. Run with env PE / PP (password never stored)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\GE GRC PENDING REPORT\automation")
import pulse  # noqa: E402

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
FOLDER_ID = "1022dfd3-04dc-4d31-ad0b-1b663cf803d0"
DS = "wm_rdc_bin_mvmt"
NOTE = ("RDC wise bin movement: DH24 FRK-RDC (E01) and DW01 KOL-RDC (E03) bins. Opening / closing stock from the last two "
        "daily LQUA snapshots, today in / out from confirmed transfer orders (LTAP) on the closing date, picking pending "
        "from ZWM_PICKING_PEN_PRD_RFC, value = qty x MAP, last movement aging, floor / section / row / gondola, "
        "article hierarchy. Snowflake, refreshed daily 07:30 and 10:30 IST.")
TAGS = ["warehouse", "rdc", "bin", "bin movement"]
MASTERS = [
    ("wm-rdc-bin-mvmt-summary", "RDC BIN MOVEMENT - RDC / floor / section", "V2RETAIL.PULSE.V_WM_RDC_BIN_MVMT_SUMMARY",
     "CL_STK_QTY", "RDC x floor x section: bins, full / empty / moved bins, op / in / out / cl stock, value, pick pending."),
    ("wm-rdc-bin-mvmt-bin", "RDC BIN MOVEMENT - Bin wise", "V2RETAIL.PULSE.V_WM_RDC_BIN_MVMT_BIN", "AGING_DAYS",
     "One row per RDC bin: location, status, crate, articles, op / in / out / cl stock, pick pending, last movement aging."),
    ("wm-rdc-bin-mvmt-art", "RDC BIN MOVEMENT - Bin x article", "V2RETAIL.PULSE.V_WM_RDC_BIN_MVMT_ART", "CL_STK_QTY",
     "Bin x article with hierarchy, op / in / out / cl stock qty and value, pick pending, last movement aging."),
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
    dims = [D("RDC_CODE", "rdc_code", "RDC", "Bin"), D("RDC", "rdc", "RDC name", "Bin"), D("SLOC", "sloc", "SLOC", "Bin"),
            D("FLOOR", "floor", "Floor", "Bin"), D("SECTION", "section", "Section", "Bin"),
            D("ROW_NO", "row_no", "Row", "Bin"), D("GONDOLA", "gondola", "Gondola", "Bin"),
            D("STORAGE_TYPE", "lgtyp", "Storage type", "Bin"), D("BIN", "bin", "Bin", "Bin"),
            D("BIN_STATUS", "bin_status", "Bin status (full / empty)", "Bin"), D("CRATE", "crate", "Crate", "Bin"),
            D("BIN_TYPE", "bin_type", "Bin type (G1 / F1)", "Bin"),
            D("DAY_MOVEMENT", "day_movement", "Day movement", "Movement"),
            D("AGING_BUCKET", "aging_bucket", "Last movement aging", "Movement"),
            D("LAST_MOVEMENT_DATE", "last_mov", "Last movement date", "Movement"),
            D("CL_DATE", "cl_date", "Closing date", "Movement"),
            D("SEGMENT", "segment", "Segment", "Article"), D("DIVISION", "division", "Division", "Article"),
            D("SUB_DIVISION", "sub_division", "Sub division", "Article"),
            D("MAJ_CATEGORY", "maj_cat", "Major category", "Article"), D("SEASON", "season", "Season", "Article"),
            D("MC_CODE", "mc", "MC code", "Article"), D("MC_DESC", "mc_desc", "MC desc", "Article"),
            D("GEN_ARTICLE", "gen_art", "Gen article", "Article"), D("GEN_ART_DESC", "gen_art_desc", "Gen article desc", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article desc", "Article"),
            D("SIZE", "size", "Size", "Article"), D("COLOR", "color", "Color", "Article"),
            D("MACRO_MVGR", "macro_mvgr", "Macro MVGR", "Article"), D("FABRIC", "fabric", "Fabric", "Article"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Movement")]
    meas = [M("bins", "Bins", "count_distinct", "RDC_BIN"), M("full_bins", "Full bins", "count_distinct", "FULL_BIN_KEY"),
            M("empty_bins", "Empty bins", "count_distinct", "EMPTY_BIN_KEY"),
            M("moved_bins", "Bins moved today", "count_distinct", "MOVED_BIN_KEY"),
            M("articles", "Articles in stock", "count_distinct", "STOCK_ART_KEY"),
            M("op_qty", "OP stock qty", "sum", "OP_STK_QTY"), M("op_val", "OP stock value", "sum", "OP_STK_VAL", "inr"),
            M("in_qty", "IN qty", "sum", "IN_QTY"), M("out_qty", "OUT qty", "sum", "OUT_QTY"),
            M("cl_qty", "CL stock qty", "sum", "CL_STK_QTY"), M("cl_val", "CL stock value", "sum", "CL_STK_VAL", "inr"),
            M("pend_qty", "Pick pending qty", "sum", "PICK_PEND_QTY"),
            M("ttl_qty", "CL + pick pending qty", "sum", "CL_PLUS_PICK_PEND_QTY"),
            M("max_aging", "Aging days (last movement)", "max", "AGING_DAYS"),
            M("min_aging", "Min aging days", "min", "AGING_DAYS"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "RDC BIN MOVEMENT (bin x article)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_RDC_BIN_MVMT_ART", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("rdc_code", "floor", "section", "bin_status", "bin_type", "day_movement", "aging_bucket",
                               "segment", "division", "maj_cat", "bin")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("cl_qty", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("Bins", "bins"), ("Bins moved today", "moved_bins"), ("IN qty", "in_qty"), ("OUT qty", "out_qty"),
              ("CL stock qty", "cl_qty")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(ks)]

    flow = ["op_qty", "in_qty", "out_qty", "cl_qty", "cl_val", "pend_qty"]
    binm = ["bins", "full_bins", "empty_bins", "moved_bins"]
    p1 = top("s") + [
        T("s1", "CL stock by RDC", ["rdc_code"], ["cl_qty"], 0, 2, 4, 4, 10, None, "donut"),
        T("s2", "Bins full / empty", ["bin_status"], ["bins"], 4, 2, 4, 4, 5, None, "donut"),
        T("s3", "Last movement aging", ["aging_bucket"], ["bins"], 8, 2, 4, 4, 10, None, "donut"),
        T("s4", "RDC wise bin movement", ["rdc_code", "rdc"], binm + ["articles"] + flow + ["op_val"], 0, 6, 12, 4, 10),
        T("s5", "RDC x floor", ["rdc_code", "floor"], binm + flow, 0, 10, 12, 6, 200),
        T("s7", "RDC x segment x division", ["rdc_code", "segment", "division"], ["bins", "articles"] + flow, 0, 23, 12, 6, 300),
        T("s6", "RDC x floor x section", ["rdc_code", "floor", "section"], binm + flow, 0, 16, 12, 7, 1000)]
    p2 = top("b") + [
        T("b1", "Bin wise movement", ["rdc_code", "bin", "bin_status", "crate"],
          ["articles"] + flow + ["max_aging"], 0, 2, 12, 7, 5000, ("in_qty", "desc")),
        T("b2", "Bin location", ["rdc_code", "floor", "section", "row_no", "gondola"], binm + flow, 0, 9, 12, 6, 5000,
          ("moved_bins", "desc")),
        T("b3", "Bin type x day movement", ["rdc_code", "bin_type", "day_movement"], binm + flow, 0, 15, 12, 5, 100)]
    p3 = top("g") + [
        T("g1", "Aging bucket x RDC", ["rdc_code", "aging_bucket"], binm + ["articles", "cl_qty", "cl_val", "max_aging"],
          0, 2, 8, 6, 100, ("max_aging", "desc")),
        T("g1b", "Aging bucket", ["aging_bucket"], ["cl_qty"], 8, 2, 4, 6, 10, None, "donut"),
        T("g2", "Non-moving bins (with stock)", ["rdc_code", "bin", "last_mov", "aging_bucket"],
          ["articles", "cl_qty", "cl_val", "max_aging"], 0, 8, 12, 7, 5000, ("max_aging", "desc"))]
    p4 = top("a") + [
        T("a0", "Segment wise", ["rdc_code", "segment"], ["bins", "articles"] + flow, 0, 2, 12, 4, 100),
        T("a1", "Segment x division wise", ["rdc_code", "segment", "division"], ["bins", "articles"] + flow, 0, 6, 12, 5, 300),
        T("a2", "Major category wise (seg > div > sub div > maj cat)", ["rdc_code", "segment", "division", "sub_division", "maj_cat"],
          ["bins", "articles"] + flow, 0, 11, 12, 6, 3000),
        T("a3", "Bin x article details", ["rdc_code", "bin", "segment", "division", "article", "article_desc"],
          flow + ["max_aging"], 0, 17, 12, 7, 5000, ("in_qty", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Bin wise", "slicers": SL + [{"dim": "row_no"}, {"dim": "crate"}], "visuals": p2},
             {"id": "p3", "name": "Aging / non-moving", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "Article wise", "slicers": SL + [{"dim": "sub_division"}, {"dim": "mc"},
                                                                   {"dim": "article"}], "visuals": p4}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "RDC BIN MOVEMENT Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("RDC wise bin movement by RDC / floor / section / bin / article. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_rdc_bin_mvmt_dash.json")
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
    links = [("WM_RDC_BIN_MVMT_DASHBOARD", "RDC BIN MOVEMENT Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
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
                                                          "measures": ["bins", "moved_bins", "in_qty", "out_qty",
                                                                       "cl_qty"], "limit": 20})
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
