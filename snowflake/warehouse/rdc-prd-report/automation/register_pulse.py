"""Register RDC PRD on V2Pulse: masters, BI dataset, dashboard, folder + link reports
under Reports > Warehouse (dept:WAREHOUSE). Same pattern as HU Swap / HUB PRD / GRC vs Putaway.
Run with env PE (emp code) / PP (password)."""
import json

import pulse

TREE = "dept:WAREHOUSE"
FOLDER = "RDC PRD Report"
MASTERS = [
    ("wm-rdc-prd-summary", "RDC PRD - Summary", "V2RETAIL.PULSE.V_WM_RDC_PRD_SUMMARY", "MAX_AGING",
     "RDC PRD per RDC x via hub x store: DOs, HUs, DCLA done / pending HUs, qty, value, oldest HU, HUs aged over 7 days."),
    ("wm-rdc-prd-hu", "RDC PRD - HU wise", "V2RETAIL.PULSE.V_WM_RDC_PRD_HU", "AGING",
     "RDC PRD HU wise: one row per HU packed at the RDC and not yet PGI'd, with store, via hub, DO, ext HU, DCLA status, palette, CLA bin, aging, articles, qty, value."),
    ("wm-rdc-prd-hu-art", "RDC PRD - HU x Article", "V2RETAIL.PULSE.V_WM_RDC_PRD_HU_ART", "AGING",
     "RDC PRD HU x article with hierarchy (seg / div / sub div / maj cat / MC), colour, size, MRP, qty, value."),
]
NOTE = ("Source BRONZE.ZWM_PRD_DATE1 (SAP YWM_PRDNEW daily snapshot, DH24 FRK-RDC / DW01 KOL-RDC), latest run date. "
        "PRD = HU packed at RDC, PGI pending. DCLA DONE = HU found in ZCLA_HU for the RDC. Aging = today - HU created date.")
TAGS = ["warehouse", "prd", "rdc"]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
                "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": TAGS,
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
    dims = [D("HU_CREATED_DATE", "hu_month", "HU created month", "Time", "date", "month"),
            D("HU_CREATED_DATE", "hu_week", "HU created week", "Time", "date", "week"),
            D("HU_CREATED_DATE", "hu_date", "HU created date", "Time", "date"),
            D("DO_DATE", "do_date", "DO date", "Time", "date"),
            D("RDC", "rdc", "RDC", "RDC"), D("RDC_NAME", "rdc_name", "RDC name", "RDC"),
            D("VIA_HUB", "via_hub", "Via hub", "RDC"), D("VIA_HUB_NAME", "via_hub_name", "Via hub name", "RDC"),
            D("STORE", "store", "Store", "RDC"), D("STORE_NAME", "store_name", "Store name", "RDC"),
            D("DCLA_STATUS", "dcla_status", "DCLA status", "RDC"), D("AGING_BUCKET", "aging_bucket", "Aging bucket", "RDC"),
            D("SLOC", "sloc", "SLOC", "RDC"),
            D("DELIVERY", "delivery", "Delivery", "HU"), D("HU", "hu", "HU", "HU"), D("EXT_HU", "ext_hu", "Ext HU", "HU"),
            D("PALETTE", "palette", "Palette", "HU"), D("CLA_BIN", "cla_bin", "CLA bin", "HU"),
            D("SEG", "seg", "Segment", "Hierarchy"), D("DIV", "div", "Division", "Hierarchy"),
            D("SUB_DIV", "sub_div", "Sub division", "Hierarchy"), D("MAJ_CAT", "maj_cat", "Major category", "Hierarchy"),
            D("MC_DESC", "mc_desc", "MC", "Hierarchy"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article desc", "Article")]
    meas = [M("hus", "HU count", "count_distinct", "HU"),
            M("dcla_done", "DCLA done HUs", "count_distinct", "DCLA_DONE_HU"),
            M("dcla_pend", "DCLA pending HUs", "count_distinct", "DCLA_PEND_HU"),
            M("dos", "DO count", "count_distinct", "DELIVERY"),
            M("stores", "Store count", "count_distinct", "STORE"),
            M("articles", "Article count", "count_distinct", "ARTICLE"),
            M("qty", "Qty", "sum", "QTY"), M("value", "Value", "sum", "VALUE", "inr"),
            M("avg_age", "Avg aging (days)", "avg", "AGING"), M("max_age", "Max aging (days)", "max", "AGING")]
    ds = {"code": "wm_rdc_prd", "name": "RDC PRD (HU x article)",
          "description": "RDC PRD: HUs packed at DH24 FRK-RDC / DW01 KOL-RDC, PGI pending. " + NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_RDC_PRD_HU_ART", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 1800,
          "refresh_note": NOTE}
    print(pulse.call("PUT", "/api/v1/admin/bi/datasets/wm_rdc_prd", ds))

    SL = [{"dim": d} for d in ("hu_month", "hu_week", "hu_date", "rdc", "via_hub", "dcla_status", "aging_bucket", "seg", "div")]

    def kpis(p):
        ks = [("HUs", "hus"), ("DCLA pending HUs", "dcla_pend"), ("Qty", "qty"), ("Value", "value")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("hus", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    std = ["hus", "dcla_done", "dcla_pend", "qty", "value", "max_age"]
    p1 = kpis("s") + [
        T("c1", "DCLA status (HUs)", ["dcla_status"], ["hus"], 0, 2, 4, 6, 10, None, "donut"),
        T("c2", "RDC x aging bucket (HUs)", ["rdc", "aging_bucket"], ["hus"], 4, 2, 8, 6, 100, None, "matrix"),
        T("t1", "RDC wise", ["rdc", "rdc_name"], std + ["dos", "stores"], 0, 8, 12, 4, 10),
        T("t2", "Via hub wise", ["rdc", "via_hub", "via_hub_name"], std + ["stores"], 0, 12, 12, 7, 500),
        T("t3", "Store wise", ["rdc", "via_hub", "store", "store_name"], std + ["dos"], 0, 19, 12, 9, 2000),
        T("t4", "HU created date wise", ["hu_date", "rdc"], std, 0, 28, 12, 7, 1000, ("hu_date", "desc"))]
    p2 = kpis("h") + [
        T("hi1", "Segment / division", ["rdc", "seg", "div"], ["hus", "qty", "value", "articles"], 0, 2, 12, 7, 500, ("qty", "desc")),
        T("hi2", "Major category", ["rdc", "div", "sub_div", "maj_cat"], ["hus", "qty", "value", "articles"], 0, 9, 12, 10, 2000,
          ("qty", "desc"))]
    p3 = kpis("d") + [
        T("hu1", "HU detail (oldest 5,000 in the filter)", ["hu", "rdc", "store", "dcla_status"],
          ["qty", "value", "articles", "max_age"], 0, 2, 12, 14, 5000, ("max_age", "desc"))]
    p4 = kpis("a") + [
        T("ha1", "HU x article (5,000 in the filter)", ["hu", "article", "article_desc", "maj_cat"],
          ["qty", "value", "max_age"], 0, 2, 12, 14, 5000, ("max_age", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL + [{"dim": "store"}], "visuals": p1},
             {"id": "p2", "name": "Hierarchy", "slicers": SL + [{"dim": "store"}, {"dim": "maj_cat"}], "visuals": p2},
             {"id": "p3", "name": "HU detail", "slicers": SL + [{"dim": "store"}, {"dim": "hu"}], "visuals": p3},
             {"id": "p4", "name": "HU x Article", "slicers": SL + [{"dim": "store"}, {"dim": "hu"}, {"dim": "article"}],
              "visuals": p4}]
    rep = {"name": "RDC PRD Dashboard", "category": "Warehouse", "visibility": "library", "status": "published",
           "dataset": "wm_rdc_prd", "audience_roles": [],
           "description": "RDC PRD: filter by HU created date / week / month, RDC, via hub, DCLA status, aging bucket, segment, division; cards follow the filters. " + NOTE,
           "definition": {"pages": pages}}
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    json.dump(r, open("pulse_dash_created.json", "w"), default=str)
    return (r.get("data") or r)["id"]


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 940, "audience_roles": [],
                        "description": "RDC (DH24 FRK / DW01 KOL) PRD: HUs packed, PGI pending. Summary, HU wise, HU x article and dashboard."})
        fid = (r.get("data") or r)["id"]
    links = [("WM_RDC_PRD_DASHBOARD", "RDC PRD Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))


if __name__ == "__main__":
    masters()
    folder(dashboard())
