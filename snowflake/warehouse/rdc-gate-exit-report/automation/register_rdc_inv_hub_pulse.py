"""Register RDC -> HUB DISPATCH vs RECEIVING (invoice & HU wise) on V2Pulse, folder LOGISTIC > RDC-DISPATCH (same as
RDC GATE EXIT). Masters, BI dataset wm_rdc_inv_hub, 4-page dashboard, folder links. Env PE / PP (password never stored).
Source: PULSE.V_WM_RDC_INV_HUB_HU / _INVOICE (rdc_inv_hub_grc_views.sql) over GOLD.RDC_INV_HUB_GRC_HU."""
import json
import os
import sys

import pulse
from register_rdc_gate_exit_pulse import D, M, FOLDER_ID, TREE, compact_page, REFRESHED_MEAS

HERE = os.path.dirname(os.path.abspath(__file__))
DS = "wm_rdc_inv_hub"
NAME = "RDC TO HUB DISPATCH vs RECEIVING"
NOTE = ("RDC gate exits to hubs, invoice and HU wise: every HU on the RDC->hub invoice (from the invoice deliveries) "
        "matched to the hub scan / GRC (ZWM_VIA_HUB). HU status GRC DONE / SCANNED - GRC PENDING / SHORT AT HUB "
        "(vehicle gate entry done at hub, HU not scanned) / IN TRANSIT. Last 30 exit days, refreshed every 2 hours.")
TAGS = ["warehouse", "rdc", "hub", "dispatch", "grc"]
MASTERS = [
    ("wm-rdc-inv-hub-invoice", "RDC TO HUB - Invoice wise HU receiving", "V2RETAIL.PULSE.V_WM_RDC_INV_HUB_INVOICE",
     "EXIT_DATE", "One row per RDC->hub invoice: HUs dispatched vs scanned / GRC done / short / in transit at hub."),
    ("wm-rdc-inv-hub-hu", "RDC TO HUB - HU wise dispatch vs receiving", "V2RETAIL.PULSE.V_WM_RDC_INV_HUB_HU",
     "EXIT_DATE", "One row per gate exit x invoice x HU with hub scan, GRC no / date / time / user and HU status."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": (desc + " " + NOTE)[:1000], "source_object": src,
                "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": TAGS, "refresh_note": NOTE, "scope_column": None,
                "audience_roles": [], "cache_seconds": 900, "default_sort": None}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        body["columns"] = pulse.call("GET", f"/api/v1/masters/{code}")["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def dataset():
    dims = [D("RDC_CODE", "rdc_code", "RDC", "Route"), D("RDC_NAME", "rdc_name", "RDC name", "Route"), D("HUB_CODE", "hub", "Hub", "Route"),
            D("HUB_NAME", "hub_name", "Hub name", "Route"), D("STORE", "store", "Store", "Route"),
            D("STORE_NAME", "store_name", "Store name", "Route"),
            D("EXIT_DATE", "exit_date", "Dispatch date", "Dates"), D("EXIT_TIME", "exit_time", "Dispatch time", "Dates"),
            {"col": "EXIT_DATE_D", "key": "exit_month", "type": "date", "grain": "month", "group": "Dates",
             "label": "Dispatch month"},
            D("EXIT_MONTH", "disp_month", "Dispatch month", "Month"),
            D("ENTRY_DATE", "entry_date", "Hub gate entry date", "Dates"), D("ENTRY_TIME", "entry_time", "Hub gate entry time", "Dates"),
            D("GATE_EXIT_NO", "gate_exit", "Gate exit no", "Gate"), D("GATE_ENTRY_NO", "gate_entry", "Hub gate entry no", "Gate"),
            D("ENTRY_STATUS", "entry_status", "Hub gate entry status", "Gate"),
            D("VEHICLE_NO", "vehicle", "Vehicle no", "Vehicle"), D("TRANSPORTER", "transporter", "Transporter", "Vehicle"),
            D("INVOICE_NO", "invoice", "Invoice no", "Invoice"), D("GST_INV_OD_NO", "od_no", "GST inv OD no", "Invoice"),
            D("INVOICE_DATE", "inv_date", "Invoice date", "Invoice"), D("DELIVERY", "delivery", "Delivery", "Invoice"),
            D("HU", "hu", "HU", "HU"), D("EXTERNAL_HU", "ext_hu", "External HU", "HU"),
            D("HU_STATUS", "hu_status", "HU status", "HU"), D("WRONG_HUB", "wrong_hub", "Scanned at other hub", "HU"),
            D("PENDING_BUCKET", "pending_bucket", "Open since (exit)", "HU"),
            D("SCAN_HUB", "scan_hub", "Scanned at hub", "Hub GRC"), D("SCAN_DATE", "scan_date", "Hub scan date", "Hub GRC"),
            D("SCAN_TIME", "scan_time", "Hub scan time", "Hub GRC"), D("GRC_NO", "grc_no", "GRC no", "Hub GRC"),
            D("GRC_DATE", "grc_date", "GRC date", "Hub GRC"), D("GRC_TIME", "grc_time", "GRC time", "Hub GRC"),
            D("GRC_BY", "grc_by", "GRC by", "Hub GRC"), D("HUB_DO", "hub_do", "Hub DO", "Hub GRC"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Route")]
    meas = [M("inv", "Invoices", "count_distinct", "INVOICE_NO"), M("exits", "Gate exits", "count_distinct", "GATE_EXIT_NO"),
            M("disp", "HUs dispatched", "sum", "DISP_HU"), M("scan", "HUs scanned at hub", "sum", "SCANNED_HU"),
            M("grc", "HUs GRC done", "sum", "GRC_HU"), M("gpend", "Scanned, GRC pending", "sum", "GRC_PEND_HU"),
            M("short", "HUs short at hub", "sum", "SHORT_HU"), M("transit", "HUs in transit", "sum", "INTRANSIT_HU"),
            M("open_hu", "Open HUs", "count_distinct", "OPEN_HU"),
            M("open_inv", "Invoices GRC open", "count_distinct", "OPEN_INVOICE"),
            M("qty", "Dispatched qty", "sum", "HU_QTY"),
            M("grc_qty", "GRC done qty", "sum", "GRC_QTY"), M("gpend_qty", "GRC pending qty", "sum", "GRC_PEND_QTY"),
            M("short_qty", "Short qty", "sum", "SHORT_QTY"), M("transit_qty", "In transit qty", "sum", "INTRANSIT_QTY"), M("value", "GRC value", "sum", "HU_VALUE", "inr"),
            M("weight", "HU weight", "sum", "HU_WEIGHT"), M("arts", "Articles", "sum", "ARTICLES"),
            M("tat", "Avg exit -> hub entry (days)", "avg", "TAT_DAYS"),
            M("e2g", "Avg hub entry -> GRC (hrs)", "avg", "ENTRY_TO_GRC_HOURS"),
            M("days", "Max days since exit", "max", "DAYS_SINCE_EXIT"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": NAME + " (gate exit x invoice x HU)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_RDC_INV_HUB_HU", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("disp_month", "exit_date", "rdc_code", "hub", "store", "entry_status", "hu_status")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("disp", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p, ks=(("HUs dispatched", "disp"), ("HUs GRC done", "grc"), ("Scanned, GRC pending", "gpend"),
                   ("Short at hub", "short"), ("In transit", "transit"))):
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(ks)]

    hum = ["disp", "scan", "grc", "gpend", "short", "transit"]
    hq = ["qty", "grc_qty", "gpend_qty", "short_qty", "transit_qty"]
    p1 = top("a") + [
        T("a1", "HUs by status", ["hu_status"], ["disp"], 0, 2, 4, 6, 10, None, "donut"),
        T("a2", "Open HUs since dispatch", ["pending_bucket"], ["open_hu"], 4, 2, 4, 6, 10, None, "donut"),
        T("a3", "RDC wise", ["rdc_code"], ["inv", "open_inv"] + hum + hq, 8, 2, 4, 6, 10),
        T("a4", "RDC x hub", ["rdc_code", "hub", "hub_name"], ["inv", "open_inv"] + hum + hq + ["tat", "e2g"], 0, 8, 12, 9, 500),
        T("a5", "Dispatch date x RDC", ["exit_date", "rdc_code"], ["exits", "inv"] + hum + hq, 0, 17, 12, 9, 2000,
          ("exit_date", "desc"))]
    p2 = top("b") + [
        T("b1", "Invoice wise dispatch vs hub receiving",
          ["invoice", "od_no", "exit_date", "rdc_code", "hub", "vehicle", "entry_status", "entry_date"],
          hum + hq + ["value"], 0, 2, 12, 12, 5000, ("exit_date", "desc")),
        T("b2", "Invoice x store", ["rdc_code", "rdc_name", "invoice", "hub", "hub_name", "store", "store_name"], hum + hq, 0, 14, 12, 10, 5000, ("short", "desc"))]
    p3 = top("c") + [
        T("c1", "HU wise dispatch vs hub receiving",
          ["hu", "invoice", "delivery", "hub", "store", "hu_status", "scan_date", "grc_no", "grc_date"],
          ["qty", "value"], 0, 2, 12, 14, 5000, ("qty", "desc")),
        T("c2", "HU GRC timing", ["hu", "invoice", "entry_date", "entry_time", "scan_time", "grc_time", "grc_by", "hub_do"],
          ["e2g"], 0, 16, 12, 10, 5000, ("e2g", "desc")),
        T("c3", "Scanned hub check (Y = other hub)", ["hu", "invoice", "hub", "scan_hub", "scan_date", "grc_no", "wrong_hub"],
          ["disp"], 0, 26, 12, 7, 2000, ("wrong_hub", "desc"))]
    p4 = top("d", (("Open HUs", "open_hu"), ("Invoices open", "open_inv"), ("Scanned, GRC pending", "gpend"),
                   ("Short at hub", "short"), ("In transit", "transit"))) + [
        T("d1", "Open HUs by hub", ["rdc_code", "hub", "hub_name"], ["open_hu", "open_inv", "gpend", "short", "transit", "gpend_qty", "short_qty", "transit_qty"],
          0, 2, 12, 7, 500, ("open_hu", "desc")),
        T("d2", "Open HU list", ["hu", "invoice", "exit_date", "hub", "store", "vehicle", "entry_status", "hu_status",
                                 "pending_bucket"], ["days", "weight"], 0, 9, 12, 14, 5000, ("days", "desc"))]
    open_f = [{"dim": "hu_status", "op": "in", "values": ["SCANNED - GRC PENDING", "SHORT AT HUB", "IN TRANSIT"]}]
    # second KPI row: qty; push the rest of each page down 2
    def qrow(vs, p, ks):
        for v in vs:
            if v["type"] != "kpi":
                v["y"] += 2
        w = 12 // len(ks)
        return vs + [{"id": f"{p}q{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * w, "y": 2,
                      "w": w if i < len(ks) - 1 else 12 - w * i, "h": 2} for i, (t, m) in enumerate(ks)]
    QK = [("Dispatched qty", "qty"), ("GRC done qty", "grc_qty"), ("GRC pending qty", "gpend_qty"),
          ("Short qty", "short_qty"), ("In transit qty", "transit_qty")]
    main_q = [QK[0], QK[1], QK[4], QK[3]]          # dispatched, GRC done, in transit, short (w=3 each)
    p1, p2, p3 = qrow(p1, "a", main_q), qrow(p2, "b", main_q), qrow(p3, "c", main_q)
    p4 = qrow(p4, "d", QK[2:])                       # open page: GRC pending, short, in transit qty
    pages = [{"id": "q1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "q2", "name": "Invoice wise", "slicers": SL + [{"dim": "invoice"}], "visuals": p2},
             {"id": "q3", "name": "HU wise", "slicers": SL + [{"dim": "invoice"}, {"dim": "hu"}], "visuals": p3},
             {"id": "q4", "name": "Open HUs (short / pending)", "slicers": SL + [{"dim": "pending_bucket"}],
              "visuals": p4, "filters": open_f}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": NAME + " Dashboard", "category": "Warehouse", "visibility": "library", "status": "published",
           "dataset": DS, "audience_roles": [], "description": NOTE[:500], "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_rdc_inv_hub_dash.json")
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
    links = [("WM_RDC_INV_HUB_DASHBOARD", NAME + " Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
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
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100),
                    "filters": p.get("filters", [])}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["rdc_code"],
                                                          "measures": ["inv", "disp", "grc", "short", "transit"], "limit": 20})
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
