"""Register RDC-Vehicle Loading on V2Pulse: masters, BI dataset, dashboard, folder + link reports
under Reports > Warehouse (dept:WAREHOUSE). Same pattern as HU Swap / RDC PRD.
Run with env PE (emp code) / PP (password)."""
import json

import pulse

TREE = "dept:WAREHOUSE"
FOLDER = "RDC-Vehicle Loading"
MASTERS = [
    ("wm-rdc-veh-loading", "RDC-Vehicle Loading - Vehicle wise", "V2RETAIL.PULSE.V_WM_RDC_VEH_LOADING_TRIP", "LOADING_START",
     "One row per vehicle trip: source, vehicle, driver, loading start / end date-time, loaded hours, HUs, deliveries, "
     "invoices, hubs, stores, PGI status and PGI date-time."),
    ("wm-rdc-veh-loading-summary", "RDC-Vehicle Loading - Date wise summary", "V2RETAIL.PULSE.V_WM_RDC_VEH_LOADING_SUMMARY",
     "LOAD_DATE", "Load date x source: vehicle trips, vehicles, HUs, deliveries, invoices, hubs, stores, avg / max loaded "
     "hours, trips PGI done / partial / pending."),
    ("wm-rdc-veh-loading-dest", "RDC-Vehicle Loading - Vehicle x destination", "V2RETAIL.PULSE.V_WM_RDC_VEH_LOADING_DEST",
     "FIRST_SCAN", "Vehicle trip x destination hub / store: HUs, deliveries, invoice numbers, PGI status, final stores behind the hub."),
    ("wm-rdc-veh-loading-hu", "RDC-Vehicle Loading - HU wise", "V2RETAIL.PULSE.V_WM_RDC_VEH_LOADING_HU", "SCAN_DATE_TIME",
     "One row per HU loaded: vehicle trip, scan date-time, delivery, destination, final store, invoice, PGI done / date-time."),
]
NOTE = ("Live SAP PROD ZWM_HU_PGI (HU loading scans), refreshed every hour. Source = delivery shipping point (LIKP.VSTEL). "
        "Trip = same vehicle + source, new trip after a 6 h gap. Loading start/end = first/last HU scan. "
        "PGI from LIKP.WBSTK + goods-issue doc time; invoice = billing doc of the deliveries.")
TAGS = ["warehouse", "rdc", "vehicle", "loading"]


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


def D(col, key, label, group, typ="text", grain=None):
    d = {"col": col, "key": key, "type": typ, "group": group, "label": label}
    if grain:
        d["grain"] = grain
    return d


def M(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


def dashboard():
    dims = [D("LOAD_DATE", "load_month", "Load month", "Time", "date", "month"),
            D("LOAD_DATE", "load_week", "Load week", "Time", "date", "week"),
            D("LOAD_DATE", "load_date", "Load date", "Time", "date"),
            D("SOURCE", "source", "Source", "Vehicle"), D("SOURCE_NAME", "source_name", "Source name", "Vehicle"),
            D("VEHICLE_NO", "vehicle", "Vehicle no", "Vehicle"), D("TRIP_ID", "trip", "Trip", "Vehicle"),
            D("DRIVER", "driver", "Driver", "Vehicle"), D("PGI_STATUS", "pgi_status", "PGI status", "Vehicle"),
            D("LOADING_START_TXT", "start", "Loading start", "Vehicle"),
            D("LOADING_END_TXT", "end", "Loading end", "Vehicle"),
            D("LAST_PGI_TXT", "last_pgi", "Last PGI", "Vehicle"),
            D("HUBS", "hubs", "Hubs", "Vehicle")]
    meas = [M("trips", "Vehicle trips", "count_distinct", "TRIP_ID"),
            M("vehicles", "Vehicles", "count_distinct", "VEHICLE_NO"),
            M("hus", "HU count", "sum", "HU_COUNT"), M("qty", "Qty", "sum", "QTY"),
            M("dlv", "Deliveries", "sum", "DELIVERY_COUNT"), M("inv", "Invoices", "sum", "INVOICE_COUNT"),
            M("hubs_n", "Hubs", "sum", "HUB_COUNT"), M("stores_n", "Stores", "sum", "TOTAL_STORE_COUNT"),
            M("avg_h", "Avg loaded hours", "avg", "LOADED_HOURS"), M("max_h", "Max loaded hours", "max", "LOADED_HOURS"),
            M("hours", "Loaded hours", "sum", "LOADED_HOURS"),
            M("pgi_pend", "Dlv PGI pending", "sum", "DLV_PGI_PENDING"),
            M("inv_pend", "Dlv invoice pending", "sum", "DLV_INVOICE_PENDING")]
    ds = {"code": "wm_rdc_veh_loading", "name": "RDC-Vehicle Loading (trip wise)",
          "description": "RDC vehicle loading, one row per vehicle trip. " + NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_RDC_VEH_LOADING_TRIP", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", "/api/v1/admin/bi/datasets/wm_rdc_veh_loading", ds))

    SL = [{"dim": d} for d in ("load_month", "load_week", "load_date", "source", "vehicle", "pgi_status")]

    def kpis(p):
        ks = [("Vehicle trips", "trips"), ("HUs", "hus"), ("Invoices", "inv"), ("Avg loaded hours", "avg_h")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("trips", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    std = ["trips", "vehicles", "hus", "dlv", "inv", "hubs_n", "stores_n", "avg_h", "max_h", "pgi_pend"]
    p1 = kpis("s") + [
        T("c1", "PGI status (trips)", ["pgi_status"], ["trips"], 0, 2, 4, 6, 10, None, "donut"),
        T("c2", "Load date x source (trips)", ["load_date", "source"], ["trips"], 4, 2, 8, 6, 200, None, "matrix"),
        T("t1", "Date wise", ["load_date", "source", "source_name"], std, 0, 8, 12, 8, 1000, ("load_date", "desc")),
        T("t2", "Vehicle wise", ["vehicle", "source"], std, 0, 16, 12, 8, 2000, ("hus", "desc"))]
    p2 = kpis("v") + [
        T("v1", "Vehicle trip - loading time", ["trip", "start", "end", "driver"],
          ["hus", "dlv", "inv", "hubs_n", "stores_n", "hours"], 0, 2, 12, 9, 5000, ("hus", "desc")),
        T("v2", "Vehicle trip - PGI", ["trip", "pgi_status", "last_pgi", "hubs"],
          ["hus", "dlv", "pgi_pend", "inv", "inv_pend"], 0, 11, 12, 9, 5000, ("pgi_pend", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Vehicle trips", "slicers": SL + [{"dim": "driver"}], "visuals": p2}]
    rep = {"name": "RDC-Vehicle Loading Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": "wm_rdc_veh_loading", "audience_roles": [],
           "description": "RDC vehicle loading: filter by load date / week / month, source, vehicle, PGI status; cards follow the filters. " + NOTE,
           "definition": {"pages": pages}}
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    json.dump(r, open("pulse_dash_created.json", "w"), default=str)
    return (r.get("data") or r)["id"]


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 950, "audience_roles": [],
                        "description": "RDC vehicle loading (live SAP ZWM_HU_PGI): date / vehicle wise loading start-end, "
                                       "loaded hours, HUs, invoices, hubs, stores, PGI status."})
        fid = (r.get("data") or r)["id"]
    links = [("WM_RDC_VEH_LOADING_DASHBOARD", "RDC-Vehicle Loading Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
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
