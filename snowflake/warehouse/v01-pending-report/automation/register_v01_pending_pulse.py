"""Register V01 PENDING on V2Pulse (Reports > tree=central): stock still lying in WM storage type V01 at every plant
(should always be cleared), plant wise with aging. Masters, BI dataset, dashboard, folder + link reports.
Data: live PULSE views over SILVER.V_V01_STK_REPORT (v01_pending_pulse_views.sql). Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  (small Last refreshed tile)

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "central"
FOLDER = "V01 Pending Report"
DS = "co_v01_pending"
NOTE = ("Stock lying in SAP WM storage type V01 (GR / receiving interim area) at every plant - DC, hub, store - that is not "
        "yet moved to another storage type. V01 should always be clear. Aging = days since GR date (LQUA WDATU). "
        "Value = qty x MAP. Source SAP LQUA via SILVER.V_V01_STK_REPORT (Snowflake daily load ~01:00 IST).")
TAGS = ["central", "v01", "putaway", "all plants", "aging"]
MASTERS = [
    ("co-v01-pending-plant", "V01 PENDING - Plant wise", "V2RETAIL.PULSE.V_CO_V01_PENDING_PLANT", "QTY",
     "One row per plant: articles, bins, deliveries, qty, value, qty by aging bucket, oldest GR date, max aging."),
    ("co-v01-pending-plant-art", "V01 PENDING - Plant x Article", "V2RETAIL.PULSE.V_CO_V01_PENDING_PLANT_ART", "QTY",
     "Plant x article with hierarchy: oldest GR date, max aging, bins, qty, value."),
    ("co-v01-pending-detail", "V01 PENDING - Detail (bin / delivery)", "V2RETAIL.PULSE.V_CO_V01_PENDING_DETAIL",
     "AGING_DAYS", "Plant x bin x article x GR date x delivery, aging bucket, qty, MAP, value."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
                "layer": "central", "owner_dept": None, "steward_name": "Anupam Singh",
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


BUCKETS = [("q01", "0-1 days", "QTY_0_1D"), ("q23", "2-3 days", "QTY_2_3D"), ("q47", "4-7 days", "QTY_4_7D"),
           ("q815", "8-15 days", "QTY_8_15D"), ("q1630", "16-30 days", "QTY_16_30D"), ("q3190", "31-90 days", "QTY_31_90D"),
           ("q90", "90+ days", "QTY_90PLUS_D")]


def dataset():
    dims = [D("PLANT", "plant_code", "Plant code", "Plant"), D("PLANT_DISP", "plant", "Plant", "Plant"),
            D("PLANT_TYPE", "plant_type", "Plant type", "Plant"), D("ZONE", "zone", "Zone", "Plant"),
            D("SLOC", "sloc", "SLOC", "Plant"), D("BIN", "bin", "Bin (GR doc)", "Stock"),
            D("DELIVERY", "delivery", "Delivery", "Stock"), D("GR_DATE_TXT", "gr_date", "GR date", "Stock"),
            D("AGING_BUCKET", "aging", "Aging bucket", "Stock"),
            {"col": "GR_DATE", "key": "gr_month", "type": "date", "grain": "month", "group": "Stock", "label": "GR month"},
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"),
            D("MC_CODE", "mc", "MC code", "Article"), D("MC_DESC", "mc_desc", "MC description", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article description", "Article")]
    meas = [M("qty", "Qty", "sum", "QTY"), M("value", "Value (MAP)", "sum", "VALUE", "inr"),
            M("mrp_value", "Value (MRP)", "sum", "MRP_VALUE", "inr"),
            M("qty_over1", "Qty > 1 day", "sum", "QTY_OVER_1D"), M("value_over1", "Value > 1 day", "sum", "VALUE_OVER_1D", "inr"),
            M("arts", "Articles", "count_distinct", "ARTICLE"), M("bins", "Bins", "count_distinct", "BIN"),
            M("dlv", "Deliveries", "count_distinct", "DELIVERY"), M("plants", "Plants", "count_distinct", "PLANT"),
            M("max_age", "Max aging days", "max", "AGING_DAYS")] + \
           [M(k, l, "sum", c) for k, l, c in BUCKETS] + [dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "V01 PENDING (all plants)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_CO_V01_PENDING_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("plant_type", "zone", "plant_code", "aging", "seg", "div", "sub_div", "maj_cat", "mc_desc")]

    def kpis(p):
        ks = [("V01 qty", "qty"), ("V01 value", "value"), ("Qty > 1 day", "qty_over1"), ("Plants", "plants")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("qty", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    aging = [k for k, _, _ in BUCKETS]
    p1 = kpis("s") + [
        T("s1", "Aging (qty)", ["aging"], ["qty"], 0, 2, 4, 6, 10, None, "donut"),
        T("s2", "Plant type (qty)", ["plant_type"], ["qty"], 4, 2, 4, 6, 10, None, "donut"),
        T("s3", "Zone (qty)", ["zone"], ["qty"], 8, 2, 4, 6, 20, None, "donut"),
        T("s4", "Plant wise V01 pending with aging (qty)", ["plant", "plant_type", "zone"],
          ["qty", "value", "qty_over1", "max_age"] + aging, 0, 8, 12, 10, 1000),
        T("s5", "Plant type x aging (qty)", ["plant_type"], ["plants", "qty", "value", "qty_over1"] + aging,
          0, 18, 12, 4, 20)]
    p2 = kpis("a") + [
        T("a1", "Plant x Article", ["plant_code", "article", "article_desc", "maj_cat"], ["qty", "value", "bins", "max_age"],
          0, 2, 12, 12, 5000),
        T("a2", "Product hierarchy", ["seg", "div", "sub_div", "maj_cat"], ["plants", "arts", "qty", "value", "qty_over1"] + aging,
          0, 14, 12, 8, 500)]
    p3 = kpis("b") + [
        T("b1", "Plant x Bin / Delivery / GR date", ["plant_code", "bin", "delivery", "gr_date"],
          ["arts", "qty", "value", "max_age"], 0, 2, 12, 12, 5000, ("max_age", "desc")),
        T("b2", "GR month wise", ["gr_month"], ["plants", "qty", "value"], 0, 14, 12, 6, 100, ("qty", "desc"))]
    pages = [{"id": "p1", "name": "Plant wise", "slicers": [{"dim": "gr_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "Article wise", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Bin / Delivery wise", "slicers": SL, "visuals": p3}]
    for p in pages:
        compact_page(p)
    rep = {"name": "V01 PENDING Dashboard", "category": "Central", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Plant wise V01 pending stock with aging. " + NOTE, "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_v01_pending_dash.json")
    if os.path.exists(f):   # re-run: update the existing dashboard
        did = json.load(open(f))["id"]
        pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep)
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
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 920, "audience_roles": [],
                        "description": "Stock pending in storage type V01 (all plants), plant wise with aging."})
        fid = (r.get("data") or r)["id"]
    links = [("CO_V01_PENDING_DASHBOARD", "V01 PENDING Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "central", "owner_dept": None,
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
            ok += r.status_code == 200; bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["plant_type"], "measures": ["qty", "value"],
                                                          "limit": 100, "sort": {"by": "qty", "dir": "desc"}})
    print("by plant type:", r.text[:800])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=3")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    print("folder", folder(d))
    test(d)
