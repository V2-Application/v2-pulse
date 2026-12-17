"""Register RDC-INVENYTORY VERTICAL REPORT on V2Pulse (Reports > dept:WAREHOUSE): masters, BI dataset, dashboard
(slicer = RDC plant; vertical page adds grid attribute), folder + link reports. Same pattern as HUB INTRANSIT REPORT.
Run with env PE (emp code) / PP (V2 Parivar password, never stored)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed KPI tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
FOLDER = "RDC-INVENYTORY VERTICAL REPORT"   # name exactly as the user asked
DS = "wm_rdc_inv_vertical"
NOTE = ("MIS inventory report, vertical grid (SILVER.VW_INV_MR_ST_MJ_VERTICAL_ALL_GRID) for RDC plants only "
        "(store master type DC: DH24 FRK, DW01 Kolkata, DK04 Bangalore). Opening, inward, outward, closing and negative "
        "stock by MJ, hierarchy, SLOC and source, split by size, colour, MRP, vendor, fit, fabric and weave; season = major category season (A, S, HW, MW, PW, OC, SSNL; NA = no season, e.g. fixed assets). "
        "Latest built as-of date; refreshed hourly when the base inventory is rebuilt (about 07:15-08:00 IST).")
TAGS = ["warehouse", "rdc", "inventory", "vertical"]
MASTERS = [
    ("wm-rdc-inv-summary", "RDC INVENTORY VERTICAL - Summary", "V2RETAIL.PULSE.V_WM_RDC_INV_SUMMARY", "CL_V",
     "RDC x MJ x hierarchy x season x SLOC x source totals: opening, inward, outward, closing, negative qty and value."),
    ("wm-rdc-inv-attr", "RDC INVENTORY VERTICAL - Article attributes", "V2RETAIL.PULSE.V_WM_RDC_INV_ATTR", "CL_V",
     "RDC x MJ x hierarchy x season x SLOC x source x size / colour / MRP / vendor / fit / fabric / weave as columns."),
    ("wm-rdc-inv-vertical", "RDC INVENTORY VERTICAL - Grid", "V2RETAIL.PULSE.V_WM_RDC_INV_VERTICAL", "CL_V",
     "Vertical grid: each row is one grid attribute value (size, colour, MRP, vendor, fit, fabric, weave) with qty, "
     "value and % share. Filter on GRID_ATTRIBUTE; every attribute repeats the same stock."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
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


MEAS = [("op_q", "Opening qty", "OP_Q", "num"), ("op_v", "Opening value", "OP_V", "inr"),
        ("in_q", "Inward qty", "IN_Q", "num"), ("out_q", "Outward qty", "OUT_Q", "num"),
        ("cl_q", "Closing qty", "CL_Q", "num"), ("cl_v", "Closing value", "CL_V", "inr"),
        ("neg_q", "Negative qty", "NEG_Q", "num"), ("neg_v", "Negative value", "NEG_V", "inr")]
# grid attributes: (dataset key, view column, label)
ATTRS = [("size", "SIZE", "Size"), ("colour", "COLOUR", "Colour"), ("mrp", "MRP", "MRP"), ("vendor", "VENDOR", "Vendor"),
         ("fit", "FIT", "Fit"), ("fabric_1", "FABRIC_1", "Fabric 1"), ("fabric_2", "FABRIC_2", "Fabric 2"),
         ("weave_1", "WEAVE_1", "Weave 1"), ("weave_2", "WEAVE_2", "Weave 2")]


def dataset():
    # one row per plant x MJ x hierarchy x season x SLOC x source x all 9 grid attributes as columns: every
    # attribute is a plain filter and nothing is double counted
    dims = [D("RDC_CODE", "rdc_code", "RDC plant", "RDC"), D("RDC_NAME", "rdc_name", "RDC name", "RDC"),
            D("SLOC", "sloc", "SLOC", "RDC"), D("SLOC_DESC", "sloc_desc", "SLOC description", "RDC"),
            D("SOURCE", "source", "Source", "RDC"), D("AS_OF_DATE", "as_of", "As of date", "RDC"),
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MJ", "mj", "Major category", "Article"),
            D("SEASON", "season", "Season", "Article"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "RDC")]
    dims += [D(col, key, label, "Grid") for key, col, label in ATTRS]
    meas = [M(k, l, "sum", c, f) for k, l, c, f in MEAS]
    meas.append(dict(REFRESHED_MEAS))
    ds = {"code": DS, "name": "RDC INVENTORY VERTICAL (article attributes)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_RDC_INV_ATTR", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    # same filters on every page: RDC, hierarchy, season, SLOC and the 9 grid attributes
    SL = [{"dim": d} for d in ("rdc_code", "seg", "div", "mj", "season", "sloc")] + [{"dim": k} for k, _, _ in ATTRS]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None, typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("Closing qty", "cl_q"), ("Closing value", "cl_v"), ("Inward qty", "in_q"), ("Outward qty", "out_q")]
        return ([T(f"lastref_{p}", "Last refreshed", ["last_refreshed", "as_of"], ["cl_q"], 0, 0, 12, 2, 5)] +
                [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 2,
                  "w": 3, "h": 2} for i, (t, m) in enumerate(ks)])

    tot = ["op_q", "in_q", "out_q", "cl_q", "cl_v", "neg_q", "neg_v"]
    p1 = top("s") + [
        T("s1", "Closing value by RDC", ["rdc_name"], ["cl_v"], 0, 4, 6, 6, 10, None, "donut"),
        T("s2", "Closing value by season", ["season"], ["cl_v"], 6, 4, 6, 6, 20, None, "donut"),
        T("s3", "RDC x SLOC x source", ["rdc_code", "sloc", "sloc_desc", "source"], tot, 0, 10, 12, 8, 500,
          ("cl_v", "desc")),
        T("s4", "RDC x division", ["rdc_code", "seg", "div"], tot, 0, 18, 12, 8, 500, ("cl_v", "desc"))]
    # vertical grid: one table per grid attribute, two per row
    p2 = top("g") + [
        T(f"g{i + 1}", f"{label} wise", [key], ["op_q", "in_q", "out_q", "cl_q", "cl_v"], (i % 2) * 6, 4 + (i // 2) * 9,
          6, 9, 5000, ("cl_q", "desc"))
        for i, (key, _, label) in enumerate(ATTRS)]
    p3 = top("m") + [
        T("m1", "Hierarchy: segment > division > sub division > MJ", ["seg", "div", "sub_div", "mj"], tot,
          0, 4, 12, 10, 5000, ("cl_v", "desc")),
        T("m2", "RDC x MJ x SLOC x source", ["rdc_code", "mj", "sloc", "source"], tot, 0, 14, 12, 10, 5000,
          ("cl_v", "desc"))]
    p4 = top("n") + [
        T("n1", "Closing value by season", ["season"], ["cl_v"], 0, 4, 6, 6, 20, None, "donut"),
        T("n2", "Season x RDC", ["season", "rdc_code"], tot, 6, 4, 6, 6, 100, ("cl_v", "desc")),
        T("n3", "Major category x season", ["seg", "div", "mj", "season"], tot, 0, 10, 12, 10, 5000,
          ("cl_v", "desc")),
        T("n4", "RDC x major category x season", ["rdc_code", "mj", "season"], tot, 0, 20, 12, 10, 5000,
          ("cl_v", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Vertical grid", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Major category", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "MAJ CAT-SEASON", "slicers": SL, "visuals": p4}]
    # user 16-10: no "Last refreshed" table on dashboards (takes space) -> drop it, move the rest up
    for p in pages:
        lr = [v for v in p["visuals"] if v["id"].startswith("lastref")]
        p["visuals"] = [v for v in p["visuals"] if not v["id"].startswith("lastref")]
        for v in lr:
            for o in p["visuals"]:
                if o["y"] >= v["y"] + v["h"]:
                    o["y"] -= v["h"]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "RDC-INVENYTORY VERTICAL REPORT", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "",   # user 16-10: header shows the name only, no description
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_rdc_inv_vertical_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        r = pulse.s.put(f"{pulse.B}/api/v1/bi/reports/{did}", json=rep)
        print("PUT dashboard", r.status_code, r.text[:300])
        r.raise_for_status()
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 970, "audience_roles": [],
                        "description": "RDC inventory vertical report: opening / inward / outward / closing stock of "
                                       "RDC plants by MJ, SLOC, source and grid attribute (size, colour, MRP, vendor)."})
        fid = (r.get("data") or r)["id"]
    links = [("WM_RDC_INV_VERTICAL_DASHBOARD", "RDC-INVENYTORY VERTICAL REPORT - Dashboard",
              f"{pulse.B}/reports/dynamic/{dash_id}")]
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
    rep = pulse.call("GET", f"/api/v1/bi/reports/{dash_id}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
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
                                                          "measures": ["cl_q", "cl_v"], "limit": 50})
    print("rdc slicer values:", r.text[:800])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=3")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    print("folder", folder(d))
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
