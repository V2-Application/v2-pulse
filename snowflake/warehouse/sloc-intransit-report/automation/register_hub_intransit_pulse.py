"""Register HUB INTRANSIT REPORT on V2Pulse (Reports > dept:WAREHOUSE): masters, BI dataset, dashboard (only slicer =
hub code, for the hub team), folder + link reports. Same pattern as RDC-Vehicle Loading.
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os

import pulse

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
FOLDER = "HUB INTRANSIT REPORT"
DS = "wm_hub_intransit"
NOTE = ("In-transit HUs by RECEIVING hub (the next plant that will GR the HU), on the in-transit SLOC master "
        "G.FATHER (INTRANSIT-UP / DN) > FATHER-INT (route) > CHILD-INT (sending-receiving lane). In transit = goods issued, "
        "not received at the hub (live SAP VEKP), HU created in the last 60 days. Invoice from billing, vehicle / LR / "
        "transporter from gate exit (ZGEHD). Live SAP + Snowflake, refreshed every 2 hours.")
TAGS = ["warehouse", "hub", "intransit", "sloc"]
MASTERS = [
    ("wm-hub-intransit-summary", "HUB INTRANSIT - Summary", "V2RETAIL.PULSE.V_WM_HUB_INTRANSIT_SUMMARY", "HU_COUNT",
     "Hub x G.FATHER > FATHER-INT > CHILD-INT: HUs, deliveries, invoices, vehicles, HUs without invoice / vehicle, qty, value."),
    ("wm-hub-intransit-hu", "HUB INTRANSIT - HU wise", "V2RETAIL.PULSE.V_WM_HUB_INTRANSIT_HU", "AGING_DAYS",
     "One row per in-transit HU: hub, hierarchy, sending plant, final destination, delivery, STO, PGI, invoice, vehicle, "
     "LR, transporter, gate exit, aging, qty, value."),
    ("wm-hub-intransit-veh-inv", "HUB INTRANSIT - Vehicle & Invoice wise", "V2RETAIL.PULSE.V_WM_HUB_INTRANSIT_VEH_INV",
     "HU_COUNT", "Hub x vehicle x invoice: LR, transporter, driver, gate exit, PGI, deliveries, HUs, qty, value."),
    ("wm-hub-intransit-hu-art", "HUB INTRANSIT - HU x Article", "V2RETAIL.PULSE.V_WM_HUB_INTRANSIT_HU_ART", "AGING_DAYS",
     "HU x article detail with article hierarchy, invoice and vehicle."),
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


def dataset():
    dims = [D("HUB_CODE", "hub_code", "Hub code", "Hub"), D("HUB", "hub", "Hub", "Hub"),
            D("G_FATHER", "g_father", "G.Father", "Hierarchy"), D("FATHER_INT", "father", "Father-Int", "Hierarchy"),
            D("CHILD_INT", "child", "Child-Int (lane)", "Hierarchy"),
            D("CHILD_IN_MASTER", "child_in_master", "Child in master", "Hierarchy"),
            D("SENDING_PLANT", "sending", "Sending plant", "Route"),
            D("SENDING_PLANT_NAME", "sending_name", "Sending plant name", "Route"),
            D("FINAL_DEST", "final_dest", "Final destination", "Route"),
            D("FINAL_DEST_NAME", "final_dest_name", "Final destination name", "Route"),
            D("HU", "hu", "HU", "HU"), D("HU_STAGE", "hu_stage", "HU stage", "HU"),
            D("DELIVERY", "delivery", "Delivery", "HU"), D("STO", "sto", "STO", "HU"),
            D("PGI_DATE_TXT", "pgi_date", "PGI date", "HU"), D("AGING_BUCKET", "aging", "Aging bucket", "HU"),
            D("INVOICE", "invoice", "Invoice no", "Vehicle & invoice"),
            D("INV_DATE_TXT", "inv_date", "Invoice date", "Vehicle & invoice"),
            D("VEHICLE_NO", "vehicle", "Vehicle no", "Vehicle & invoice"),
            D("LR_NO", "lr", "LR no", "Vehicle & invoice"), D("TRANSPORTER", "transporter", "Transporter", "Vehicle & invoice"),
            D("DRIVER", "driver", "Driver", "Vehicle & invoice"),
            D("GATE_EXIT_TXT", "gate_exit", "Gate exit date", "Vehicle & invoice"),
            {"col": "PGI_DATE", "key": "pgi_month", "type": "date", "grain": "month", "group": "HU",
             "label": "PGI month"},
            D("MAJ_CAT", "maj_cat", "Major category", "Article"), D("DIV", "div", "Division", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article description", "Article")]
    meas = [M("hus", "HUs", "count_distinct", "HU"), M("qty", "Qty", "sum", "QTY"),
            M("value", "Value", "sum", "VALUE", "inr"), M("dlv", "Deliveries", "count_distinct", "DELIVERY"),
            M("inv", "Invoices", "count_distinct", "INV_NO"), M("veh", "Vehicles", "count_distinct", "VEHICLE_NO"),
            M("arts", "Articles", "count_distinct", "ARTICLE"), M("max_age", "Max aging days", "max", "AGING_DAYS"),
            M("hubs", "Hubs", "count_distinct", "HUB_CODE")]
    ds = {"code": DS, "name": "HUB INTRANSIT (HU x article)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_HUB_INTRANSIT_HU_ART", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("hub_code", "g_father", "father", "child")]   # hub code + in-transit hierarchy

    def kpis(p):
        ks = [("HUs in transit", "hus"), ("Value", "value"), ("Invoices", "inv"), ("Vehicles", "veh")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("hus", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    std = ["hus", "dlv", "inv", "veh", "qty", "value", "max_age"]
    p1 = kpis("s") + [
        T("s1", "G.Father (HUs)", ["g_father"], ["hus"], 0, 2, 4, 6, 10, None, "donut"),
        T("s2", "Aging (HUs)", ["aging"], ["hus"], 4, 2, 4, 6, 10, None, "donut"),
        T("s3", "Father-Int (HUs)", ["father"], ["hus"], 8, 2, 4, 6, 20, None, "donut"),
        T("s4", "Hierarchy: G.Father > Father-Int > Child-Int", ["g_father", "father", "child", "child_in_master"], std,
          0, 8, 12, 8, 1000, ("hus", "desc")),
        T("s5", "Hub wise", ["hub", "g_father", "father"], std, 0, 16, 12, 8, 1000, ("hus", "desc"))]
    p2 = kpis("h") + [
        T("h1", "HU wise - route", ["hu", "child", "final_dest", "aging"], ["qty", "value", "max_age"], 0, 2, 12, 9, 5000,
          ("max_age", "desc")),
        T("h2", "HU wise - invoice & vehicle", ["hu", "invoice", "vehicle", "pgi_date"], ["qty", "value"], 0, 11, 12, 9, 5000,
          ("qty", "desc"))]
    p3 = kpis("v") + [
        T("v1", "Vehicle & invoice wise", ["vehicle", "invoice", "child", "gate_exit"], std, 0, 2, 12, 9, 2000,
          ("hus", "desc")),
        T("v2", "Vehicle - transporter / LR", ["vehicle", "transporter", "lr", "driver"], ["hus", "inv", "qty", "value"],
          0, 11, 12, 8, 2000, ("hus", "desc"))]
    p4 = kpis("a") + [
        T("a1", "HU x Article", ["hu", "article", "article_desc", "maj_cat"], ["qty", "value"], 0, 2, 12, 12, 5000,
          ("qty", "desc")),
        T("a2", "Major category", ["div", "maj_cat"], ["hus", "arts", "qty", "value"], 0, 14, 12, 7, 500, ("qty", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": [{"dim": "pgi_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "HU wise", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Vehicle & Invoice wise", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "HU x Article", "slicers": SL, "visuals": p4}]
    rep = {"name": "HUB INTRANSIT Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Hub in-transit by receiving hub; filter by hub code. " + NOTE, "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_hub_intransit_dash.json")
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
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 960, "audience_roles": [],
                        "description": "Hub in-transit report for the hub team: HUs on the way to each hub by SLOC "
                                       "hierarchy, HU wise, vehicle & invoice wise, HU x article."})
        fid = (r.get("data") or r)["id"]
    links = [("WM_HUB_INTRANSIT_DASHBOARD", "HUB INTRANSIT Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {i.get("report_code") for f in tree["folders"] if f["id"] == fid for i in f.get("items", [])}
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
            ok += r.status_code == 200; bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["hub_code"], "measures": ["hus", "value"],
                                                          "limit": 100, "sort": {"by": "hus", "dir": "desc"}})
    print("hub slicer values:", r.text[:800])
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
