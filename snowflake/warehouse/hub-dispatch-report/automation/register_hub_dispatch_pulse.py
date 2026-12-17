"""Register HUB DISPATCH REPORT on V2Pulse in dept:WAREHOUSE > HUB OPS > HUB DISPATCH (subfolder): masters, BI dataset,
dashboard (slicers: hub code, store, gate exit date) and link reports in the folder. Same pattern as HUB INTRANSIT.
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
PARENT = "ca56a21d-83df-4424-abb5-45f9e1f0906b"   # HUB OPS
FOLDER = "HUB DISPATCH"
DS = "wm_hub_dispatch"
NOTE = ("Hub to store dispatch, HU wise (same logic as SAP ZHUB_TO_ST_DISP_REP / ZWM_DIS_HUB): gate exit (ZGEHD) of the "
        "hub to store invoice, HU qty and value (MAP at the sending DC), DC to hub invoice, hub GRC, vehicle, LR, seal, "
        "transporter, driver, journey. Gate exits from 17-08-2026. Live SAP + Snowflake, refreshed every 2 hours.")
TAGS = ["warehouse", "hub", "dispatch", "gate exit"]
MASTERS = [
    ("wm-hub-dispatch-hu", "HUB DISPATCH - HU wise", "V2RETAIL.PULSE.V_WM_HUB_DISPATCH_HU", "GATE_EXIT_DATE",
     "One row per HU dispatched from a hub to a store: the SAP report columns plus articles, DC, deliveries, GRC date, "
     "days at hub."),
    ("wm-hub-dispatch-vehicle", "HUB DISPATCH - Vehicle wise", "V2RETAIL.PULSE.V_WM_HUB_DISPATCH_VEHICLE",
     "GATE_EXIT_DATE", "Gate exit date x hub x vehicle / gate exit: stores, transporter, driver, LR, seal, invoices, HUs, "
     "qty, value."),
    ("wm-hub-dispatch-summary", "HUB DISPATCH - Hub x Store summary", "V2RETAIL.PULSE.V_WM_HUB_DISPATCH_SUMMARY",
     "GATE_EXIT_DATE", "Gate exit date x hub x store: invoices, gate exits, vehicles, HUs, qty, value, avg days at hub."),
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
    dims = [D("GATE_EXIT_DT", "exit_date", "Gate exit date", "Gate exit"),
            D("GATE_EXIT_TIME", "exit_time", "Gate exit time", "Gate exit"),
            D("HUB_CODE", "hub_code", "Hub code", "Hub"), D("HUB", "hub", "Hub", "Hub"),
            D("STORE_CODE", "store_code", "Store code", "Store"), D("STORE", "store", "Store", "Store"),
            D("HU", "hu", "HU", "HU"), D("EXTERNAL_HU", "ext_hu", "External HU", "HU"),
            D("DC_CODE", "dc", "DC", "HU"), D("DC_TO_HUB_INV_NO", "dc_inv", "DC to hub inv no", "Invoice"),
            D("HUB_TO_ST_INV_NO", "st_inv", "Hub to store inv no", "Invoice"),
            D("GATE_EXIT_NO", "gate_exit", "Gate exit no", "Gate exit"),
            D("VEHICLE_NO", "vehicle", "Vehicle no", "Gate exit"), D("LR_NO", "lr", "LR no", "Gate exit"),
            D("SEAL_NO", "seal", "Seal no", "Gate exit"), D("TRANSPORTER", "transporter", "Transporter", "Gate exit"),
            D("DRIVER", "driver", "Driver", "Gate exit"), D("JOURNEY_NO", "journey", "Journey no", "Gate exit"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Refresh")]
    meas = [M("hus", "HUs", "count_distinct", "HU"), M("qty", "Qty", "sum", "QTY"),
            M("value", "Value", "sum", "VALUE", "inr"), M("inv", "Invoices", "count_distinct", "HUB_TO_ST_INV_NO"),
            M("veh", "Vehicles", "count_distinct", "VEHICLE_NO"), M("exits", "Gate exits", "count_distinct", "GATE_EXIT_NO"),
            M("stores", "Stores", "count_distinct", "STORE_CODE"), M("arts", "Articles", "sum", "ARTICLES"),
            M("days_hub", "Avg days at hub", "avg", "DAYS_AT_HUB"), M("hubs", "Hubs", "count_distinct", "HUB_CODE")]
    ds = {"code": DS, "name": "HUB DISPATCH (HU wise)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_HUB_DISPATCH_HU", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("exit_date", "hub_code", "store_code")]

    def kpis(p):
        ks = [("HUs dispatched", "hus"), ("Value", "value"), ("Invoices", "inv"), ("Vehicles", "veh")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("hus", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    std = ["hus", "inv", "veh", "qty", "value"]
    p1 = kpis("s") + [
        T("s1", "Date wise", ["exit_date"], std + ["stores"], 0, 2, 6, 8, 100, ("exit_date", "desc")),
        T("s2", "Hub wise (HUs)", ["hub"], ["hus"], 6, 2, 6, 8, 30, None, "donut"),
        T("s3", "Hub x Store", ["exit_date", "hub", "store"], std + ["days_hub"], 0, 10, 12, 9, 5000, ("exit_date", "desc"))]
    p2 = kpis("v") + [
        T("v1", "Vehicle / gate exit", ["exit_date", "hub_code", "vehicle", "gate_exit"], std + ["stores"], 0, 2, 12, 9,
          5000, ("exit_date", "desc")),
        T("v2", "Transporter / driver / LR", ["vehicle", "transporter", "driver", "lr"], ["exits", "hus", "qty", "value"],
          0, 11, 12, 8, 5000, ("hus", "desc"))]
    p3 = kpis("h") + [
        T("h1", "HU wise - invoices", ["hu", "ext_hu", "dc_inv", "st_inv"], ["qty", "value"], 0, 2, 12, 9, 5000,
          ("qty", "desc")),
        T("h2", "HU wise - gate exit", ["hu", "store_code", "gate_exit", "vehicle"], ["qty", "value", "days_hub"], 0, 11,
          12, 9, 5000, ("qty", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Vehicle wise", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "HU wise", "slicers": SL, "visuals": p3}]
    rep = {"name": "HUB DISPATCH Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Hub to store dispatch; filter by gate exit date, hub, store. " + NOTE,
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_hub_dispatch_dash.json")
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
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER and f.get("parent_id") == PARENT), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": PARENT, "name": FOLDER, "sort_order": 40, "audience_roles": [],
                        "description": "Hub dispatch: HUs sent from each hub to stores by gate exit - summary, vehicle "
                                       "wise, HU wise (SAP ZHUB_TO_ST_DISP_REP / ZWM_DIS_HUB logic)."})
        fid = (r.get("data") or r)["id"]
    links = [("WM_HUB_DISPATCH_DASHBOARD", "HUB DISPATCH Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))
    print("subfolder", fid)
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
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=3")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    if sys.argv[1:] == ["tree"]:
        print(json.dumps(pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}"), indent=1)[:4000])
        sys.exit()
    masters()
    dataset()
    d = dashboard()
    folder(d)
    test(d)
