"""Register RDC GATE EXIT DETAILS on V2Pulse (Reports > dept:WAREHOUSE > LOGISTIC > RDC-DISPATCH): masters, BI dataset,
dashboard, link reports in the folder. Same pattern as HUB GRC. Run with env PE / PP (password never stored)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed KPI tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
FOLDER_ID = "0f2a002c-7bc1-4f21-9441-76e975b595bc"   # LOGISTIC > RDC-DISPATCH
DS = "wm_rdc_gate_exit"
NOTE = ("Gate exits from RDCs, same logic as SAP YWM_GENR (YWM_GATE_ENTRY_EXIT_DETAILS) gate exit details: gate pass / "
        "exit no, journey, vehicle, driver, transporter, LR, seal, km, gate entry at the receiver, invoices with GST OD "
        "no, qty, net / tax / gross value, e-way bill. Hub invoices split per final store with HU count. Last 30 exit "
        "days, live SAP + Snowflake, refreshed every 2 hours.")
TAGS = ["warehouse", "rdc", "dispatch", "gate exit"]
MASTERS = [
    ("wm-rdc-gate-exit-trip", "RDC GATE EXIT - Exit wise", "V2RETAIL.PULSE.V_WM_RDC_GATE_EXIT_SUMMARY", "EXIT_DATE",
     "One row per gate exit (vehicle trip): receiver, gate entry, vehicle, driver, transporter, LR, seal, km, "
     "gate pass items, invoices, stores, HUs, qty, value."),
    ("wm-rdc-gate-exit-detail", "RDC GATE EXIT - Details (invoice x store)", "V2RETAIL.PULSE.V_WM_RDC_GATE_EXIT_DETAIL",
     "EXIT_DATE", "SAP YWM_GENR exit details layout: gate exit x invoice x store with all gate, invoice and e-way "
     "bill columns."),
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
    dims = [D("RDC_CODE", "rdc_code", "RDC", "Route"), D("RDC_NAME", "rdc_name", "RDC name", "Route"),
            D("RECEIVING_SITE", "recv", "Receiving site", "Route"),
            D("RECEIVING_SITE_NAME", "recv_name", "Receiving site name", "Route"),
            D("RECEIVER_TYPE", "recv_type", "Receiver type", "Route"), D("STORE", "store", "Store", "Route"),
            D("STORE_NAME", "store_name", "Store name", "Route"), D("CITY", "city", "City", "Route"),
            D("EXIT_DATE", "exit_date", "Dispatch date", "Dates"), D("EXIT_TIME", "exit_time", "Dispatch time", "Dates"),
            D("GATE_PASS_DATE", "gp_date", "Gate pass date", "Dates"),
            D("ENTRY_DATE", "entry_date", "Gate entry date (receiver)", "Dates"),
            D("INVOICE_DATE", "inv_date", "Invoice date", "Dates"),
            {"col": "EXIT_DATE_D", "key": "exit_month", "type": "date", "grain": "month", "group": "Dates",
             "label": "Dispatch month"},
            D("GATE_PASS_NO", "gate_pass", "Gate pass no", "Gate"), D("GATE_EXIT_NO", "gate_exit", "Gate exit no", "Gate"),
            D("JOURNEY_NO", "journey", "Journey no", "Gate"), D("GATE_ENTRY_NO", "gate_entry", "Gate entry no", "Gate"),
            D("VEHICLE_NO", "vehicle", "Vehicle no", "Vehicle"), D("DRIVER_NAME", "driver", "Driver", "Vehicle"),
            D("TRANSPORTER", "transporter", "Transporter", "Vehicle"), D("LR_NO", "lr", "LR no", "Vehicle"),
            D("SEAL_NO", "seal", "Seal no", "Vehicle"),
            D("INVOICE_NO", "invoice", "Invoice no", "Invoice"), D("GST_INV_OD_NO", "od_no", "GST inv OD no", "Invoice"),
            D("EWAY_BILL_NO", "eway", "E-way bill no", "Invoice"), D("EWAY_STATUS", "eway_status", "E-way bill status", "Invoice"),
            D("ENTRY_STATUS", "entry_status", "Gate entry status", "Gate entry & TAT"),
            D("TAT_BUCKET", "tat_bucket", "TAT bucket", "Gate entry & TAT"),
            D("PENDING_BUCKET", "pending_bucket", "Entry pending since", "Gate entry & TAT"),
            D("ENTRY_TIME", "entry_time", "Gate entry time", "Gate entry & TAT"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Route"),
            D("EXIT_MONTH", "disp_month", "Dispatch month", "Month"),
            D("HUB_GRC_STATUS", "hub_grc_status", "Hub GRC status", "Hub GRC"),
            D("HUB_GRC_NOS", "hub_grc_nos", "Hub GRC no(s)", "Hub GRC"),
            D("HUB_LAST_GRC_DATE", "hub_last_grc", "Hub last GRC date", "Hub GRC")]
    meas = [M("exits", "Gate exits", "count_distinct", "GATE_EXIT_NO"),
            M("inv", "Invoices", "count_distinct", "INVOICE_NO"), M("hus", "HUs (packs)", "sum", "PACKS_HU"),
            M("qty", "SAP qty", "sum", "SAP_QTY"), M("net", "Net value", "sum", "NET_VALUE", "inr"),
            M("tax", "Tax value", "sum", "TAX_VALUE", "inr"), M("gross", "Gross value", "sum", "GROSS_VALUE", "inr"),
            M("vehicles", "Vehicles", "count_distinct", "VEHICLE_NO"),
            M("stores", "Stores", "count_distinct", "STORE"),
            M("entries", "Gate entries", "count_distinct", "GATE_ENTRY_NO"),
            M("pending", "Entry pending", "count_distinct", "PENDING_EXIT_NO"),
            M("avg_tat", "Avg TAT (days)", "avg", "TAT_DAYS"), M("max_tat", "Max TAT (days)", "max", "TAT_DAYS"),
            M("pend_days", "Max pending days", "max", "PENDING_DAYS"), M("sites", "Receiving sites", "count_distinct", "RECEIVING_SITE"),
            M("hub_disp", "HUs dispatched", "sum", "HUB_DISP_HU"), M("hub_scan", "HUs scanned at hub", "sum", "HUB_SCANNED_HU"),
            M("hub_grc", "HUs GRC done", "sum", "HUB_GRC_HU"), M("hub_gpend", "Scanned, GRC pending", "sum", "HUB_GRC_PEND_HU"),
            M("hub_short", "HUs short at hub", "sum", "HUB_SHORT_HU"), M("hub_transit", "HUs in transit", "sum", "HUB_INTRANSIT_HU"),
            M("hub_disp_qty", "Dispatched qty", "sum", "HUB_DISP_QTY"),
            M("hub_grc_qty", "GRC done qty", "sum", "HUB_GRC_QTY"),
            M("hub_transit_qty", "In transit qty", "sum", "HUB_INTRANSIT_QTY"),
            M("hub_short_qty", "Short qty", "sum", "HUB_SHORT_QTY"),
            M("hub_gpend_qty", "GRC pending qty", "sum", "HUB_GRC_PEND_QTY"), M("hub_grc_val", "Hub GRC value", "sum", "HUB_GRC_VALUE", "inr"),
            M("hub_open_inv", "Invoices GRC open", "count_distinct", "HUB_OPEN_INVOICE"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "RDC GATE EXIT (exit x invoice x store)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_RDC_GATE_EXIT_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("exit_date", "rdc_code", "recv", "store", "store_name", "recv_type", "entry_status")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("gross", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("Gate exits", "exits"), ("Vehicles", "vehicles"), ("Invoices", "inv"), ("HUs", "hus"), ("Gross value", "gross")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(ks)]

    std = ["exits", "vehicles", "inv", "hus", "qty", "net", "gross"]
    gate = ["exits", "entries", "pending", "avg_tat", "max_tat"]
    p1 = top("s") + [
        T("s1", "Gross value by RDC", ["rdc_code"], ["gross"], 0, 2, 4, 6, 20, None, "donut"),
        T("s2", "Gate exits by receiver type", ["recv_type"], ["exits"], 4, 2, 4, 6, 10, None, "donut"),
        T("s3", "Vehicles by transporter", ["transporter"], ["vehicles"], 8, 2, 4, 6, 15, None, "donut"),
        T("s4", "RDC x dispatch date", ["rdc_code", "exit_date"], std, 0, 8, 12, 9, 2000, ("exit_date", "desc")),
        T("s5", "RDC x receiving site", ["rdc_code", "recv", "recv_name", "recv_type"], std + ["entries", "pending", "avg_tat"], 0, 17, 12, 9, 2000)]
    p2 = top("g") + [
        T("g1", "Gate exit wise", ["gate_exit", "exit_date", "exit_time", "recv"], ["inv", "hus", "qty", "gross"],
          0, 2, 12, 9, 5000, ("exit_date", "desc")),
        T("g2", "Gate exit - vehicle", ["gate_exit", "vehicle", "transporter", "driver"], ["inv", "hus", "gross"],
          0, 11, 12, 9, 5000),
        T("g3", "Gate exit - gate entry at receiver", ["gate_exit", "gate_pass", "gate_entry", "entry_date"],
          ["inv", "hus"], 0, 20, 12, 9, 5000, ("hus", "desc"))]
    p3 = top("i") + [
        T("i1", "Invoice wise", ["invoice", "od_no", "inv_date", "recv"], ["stores", "hus", "qty", "net", "gross"],
          0, 2, 12, 9, 5000),
        T("i2", "Invoice x store (hub invoices split)", ["invoice", "recv", "store", "store_name"],
          ["hus", "qty", "net", "gross"], 0, 11, 12, 9, 5000),
        T("i3", "E-way bill", ["invoice", "eway", "eway_status", "exit_date"], ["gross"], 0, 20, 12, 9, 5000)]
    p4 = top("v") + [
        T("v1", "Vehicle wise", ["vehicle", "transporter", "rdc_code"], ["exits", "inv", "hus", "gross"], 0, 2, 12, 9, 2000,
          ("exits", "desc")),
        T("v2", "Transporter wise", ["transporter", "rdc_code"], ["exits", "vehicles", "inv", "hus", "gross"], 0, 11, 12, 8,
          500, ("exits", "desc")),
        T("v3", "LR / seal / driver", ["gate_exit", "lr", "seal", "driver"], ["inv", "hus"], 0, 19, 12, 9, 5000, ("hus", "desc"))]
    p5 = [{"id": f"tk{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
          for i, (t, m) in enumerate([("Gate exits", "exits"), ("Gate entries", "entries"), ("Entry pending", "pending"),
                                      ("Avg TAT (days)", "avg_tat"), ("Max TAT (days)", "max_tat")])] + [
        T("t1", "Gate exits by TAT bucket", ["tat_bucket"], ["exits"], 0, 2, 4, 6, 10, None, "donut"),
        T("t2", "Entry pending since", ["pending_bucket"], ["pending"], 4, 2, 4, 6, 10, None, "donut"),
        T("t3", "Avg TAT by RDC", ["rdc_code", "recv_type"], gate, 8, 2, 4, 6, 20, ("exits", "desc")),
        T("t4", "Gate exit vs gate entry at receiver", ["gate_exit", "exit_date", "recv", "gate_entry"],
          ["avg_tat", "pend_days", "hus"], 0, 8, 12, 10, 5000, ("pend_days", "desc")),
        T("t5", "Receiving site wise TAT", ["rdc_code", "recv", "recv_name", "recv_type"], gate, 0, 18, 12, 9, 2000,
          ("avg_tat", "desc")),
        T("t6", "Transporter wise TAT", ["transporter", "rdc_code"], gate + ["vehicles"], 0, 27, 12, 8, 500,
          ("exits", "desc"))]
    hubm = ["hub_disp", "hub_scan", "hub_grc", "hub_gpend", "hub_short", "hub_transit"]
    hubq = ["hub_disp_qty", "hub_grc_qty", "hub_gpend_qty", "hub_short_qty", "hub_transit_qty"]
    p6 = [{"id": f"hk{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
          for i, (t, m) in enumerate([("HUs dispatched", "hub_disp"), ("HUs GRC done", "hub_grc"),
                                      ("Scanned, GRC pending", "hub_gpend"), ("Short at hub", "hub_short"),
                                      ("In transit", "hub_transit")])] + [
        {"id": f"hq{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": x, "y": 2, "w": w, "h": 2}
        for i, (t, m, x, w) in enumerate([("Dispatched qty", "hub_disp_qty", 0, 3), ("GRC done qty", "hub_grc_qty", 3, 3),
                                          ("GRC pending qty", "hub_gpend_qty", 6, 2), ("Short qty", "hub_short_qty", 8, 2),
                                          ("In transit qty", "hub_transit_qty", 10, 2)])] + [
        T("h1", "Invoices by hub GRC status", ["hub_grc_status"], ["inv"], 0, 4, 4, 6, 10, None, "donut"),
        T("h2", "HU & qty status", ["rdc_code"], hubm + hubq, 4, 4, 8, 6, 20, ("hub_disp", "desc")),
        T("h3", "Invoice vs hub GRC", ["invoice", "gate_exit", "exit_date", "recv", "vehicle", "entry_status",
                                       "hub_grc_status", "hub_last_grc"], hubm + hubq, 0, 10, 12, 10, 5000,
          ("exit_date", "desc")),
        T("h4", "Hub wise", ["rdc_code", "recv", "recv_name"], hubm + hubq + ["hub_open_inv", "hub_grc_val"], 0, 20, 12, 8, 500,
          ("hub_disp", "desc")),
        T("h5", "Invoice x store vs hub GRC", ["rdc_code", "rdc_name", "invoice", "recv", "recv_name", "store", "store_name", "hub_grc_status", "hub_grc_nos"],
          hubm + hubq + ["hub_grc_val"], 0, 28, 12, 10, 5000, ("hub_short", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": [{"dim": "exit_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "Gate exit wise", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Invoice & store", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "Vehicle & transporter", "slicers": SL, "visuals": p4},
             {"id": "p5", "name": "Gate entry & TAT", "slicers": SL + [{"dim": "tat_bucket"}], "visuals": p5},
             {"id": "p6", "name": "Invoice vs Hub GRC", "slicers": [{"dim": "disp_month"}] + SL + [{"dim": "hub_grc_status"}], "visuals": p6,
              "filters": [{"dim": "recv_type", "op": "in", "values": ["HUB"]}]}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "RDC GATE EXIT DETAILS Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("RDC gate exits by RDC / date / receiver. " + NOTE)[:500], "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_rdc_gate_exit_dash.json")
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
    links = [("WM_RDC_GATE_EXIT_DASHBOARD", "RDC GATE EXIT DETAILS Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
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
                                                          "measures": ["exits", "inv", "hus", "gross"], "limit": 20})
    print("by RDC:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    folder(d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
