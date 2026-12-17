"""HUB OPS HOD dashboard on V2Pulse (user 2026-10-28: "create a HUB dashboard for hod to review in one line of all the
report"): one row per hub over HUB INTRANSIT, HUB GRC, HUB PRD, HUB DISPATCH and STORE PRD-0005, from
PULSE.V_WM_HUB_HOD_SUMMARY (hub_hod_summary_view.sql). Master + BI dataset + 1-page dashboard, linked in folder HUB OPS.
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os

import pulse

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER_ID = "ca56a21d-83df-4424-abb5-45f9e1f0906b"   # HUB OPS
DS = "wm_hub_hod_summary"
MASTER = "wm-hub-hod-summary"
SRC = "V2RETAIL.PULSE.V_WM_HUB_HOD_SUMMARY"
NOTE = ("One line per hub across all HUB OPS reports. In transit = HUs on the way to the hub (4+ = aging over 3 days). "
        "YD = yesterday, TD = today. GRC YD / TD = HUs GRC'd at the hub yesterday / today; scan not GRC = scanned since yesterday, no GRC yet. "
        "PRD = HUs GRC'd at the hub, not yet dispatched (daily SAP snapshot), 0-3 / 4+ days. Dispatch YD / TD = HUs "
        "gate-exited from the hub to stores. Store PRD-0005 = HUs in store return sloc 0005 of stores last served by the "
        "hub. Values at MAP. Intransit / GRC / dispatch refresh every 2 hours.")
TAGS = ["warehouse", "hub", "hod", "summary"]
BAD_HIGH = {"good": "down", "at": [-1]}   # always red (same rule as HUB PRD 4+ HU)


def D(col, key, label):
    return {"col": col, "key": key, "type": "text", "group": "Hub", "label": label}


def M(key, label, agg, col, fmt="num", ta="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": ta}


MEAS = [M("it_hu", "INT HU", "sum", "INT_HU"), M("it_hu_4p", "INT 4+ days HU", "sum", "INT_HU_4P"),
        M("it_value", "INT value", "sum", "INT_VALUE", "inr"),
        M("grc_hu_d1", "GRC YD HU", "sum", "GRC_HU_YD"), M("grc_value_d1", "GRC YD value", "sum", "GRC_VALUE_YD", "inr"),
        M("grc_hu_d0", "GRC TD HU", "sum", "GRC_HU_TD"),
        M("grc_scan_pend", "Scanned not GRC HU", "sum", "GRC_SCAN_PEND_HU"),
        M("prd_hu", "PRD TTL HU", "sum", "PRD_HU"), M("prd_hu_0_3", "PRD 0-3 days HU", "sum", "PRD_HU_0_3"),
        M("prd_hu_4p", "PRD 4+ days HU", "sum", "PRD_HU_4P"), M("prd_value", "PRD value", "sum", "PRD_VALUE", "inr"),
        M("prd_max_age", "PRD max aging", "max", "PRD_MAX_AGING"),
        M("dis_hu_d1", "Dispatch YD HU", "sum", "DIS_HU_YD"),
        M("dis_value_d1", "Dispatch YD value", "sum", "DIS_VALUE_YD", "inr"),
        M("dis_veh_d1", "Dispatch YD vehicles", "sum", "DIS_VEH_YD"),
        M("dis_hu_d0", "Dispatch TD HU", "sum", "DIS_HU_TD"),
        M("st_stores", "Store PRD-0005 stores", "sum", "ST_STORES"),
        M("st_prd_hu", "Store PRD-0005 HU", "sum", "ST_PRD_HU"),
        M("st_prd_value", "Store PRD-0005 value", "sum", "ST_PRD_VALUE", "inr"),
        M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED", "num", "last")]


def master():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    body = {"code": MASTER, "name": "HUB OPS - HOD summary (one line per hub)", "description": NOTE,
            "source_object": SRC, "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh",
            "sensitivity": "internal", "status": "live", "tags": TAGS, "refresh_note": NOTE, "scope_column": None,
            "audience_roles": [], "cache_seconds": 900, "default_sort": None}
    if MASTER not in existing:
        print(pulse.call("POST", "/api/v1/admin/masters", body))
    print(pulse.call("POST", f"/api/v1/admin/masters/{MASTER}/profile"))
    body["columns"] = pulse.call("GET", f"/api/v1/masters/{MASTER}")["data"]["columns"]
    body["default_sort"] = "INT_HU"
    print(pulse.call("PUT", f"/api/v1/admin/masters/{MASTER}", body))


def dataset():
    dims = [D("HUB_CODE", "hub_code", "Hub code"), D("HUB_NAME", "hub_name", "Hub name"), D("HUB", "hub", "Hub"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed")]
    ds = {"code": DS, "name": "HUB OPS HOD summary", "description": NOTE, "source_object": SRC, "dimensions": dims,
          "measures": MEAS, "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [],
          "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    def K(i, x, w, title, m):
        return {"id": f"k{i}", "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": 3}

    def T(id, title, meas, y, h, sort):
        return {"id": id, "type": "table", "title": title, "dims": ["hub_code", "hub_name"], "measures": meas,
                "x": 0, "y": y, "w": 12, "h": h, "limit": 100, "sort": {"by": sort, "dir": "desc"}}

    vis = [K(0, 0, 2, "INT HU", "it_hu"), K(1, 2, 2, "INT 4+ days HU", "it_hu_4p"),
           K(2, 4, 2, "GRC YD HU", "grc_hu_d1"), K(3, 6, 1, "PRD TTL HU", "prd_hu"),
           K(4, 7, 1, "PRD 4+ days HU", "prd_hu_4p"), K(5, 8, 2, "Dispatch YD HU", "dis_hu_d1"),
           {"id": "lastref_p1", "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"],
            "totals": False, "x": 10, "y": 0, "w": 2, "h": 3},
           T("t1", "Hub one-line view (HU count)",
             ["it_hu", "it_hu_4p", "grc_hu_d1", "grc_hu_d0", "grc_scan_pend", "prd_hu", "prd_hu_0_3", "prd_hu_4p",
              "prd_max_age", "dis_hu_d1", "dis_veh_d1", "dis_hu_d0", "st_prd_hu"], 3, 10, "it_hu"),
           T("t2", "Hub one-line view (value at MAP)",
             ["it_value", "grc_value_d1", "prd_value", "dis_value_d1", "st_prd_value", "st_stores"], 13, 10, "it_value")]
    pages = [{"id": "p1", "name": "HOD Summary", "slicers": [{"dim": "hub_code"}], "visuals": vis}]
    rep = {"name": "HUB OPS - HOD Dashboard", "category": "Warehouse", "visibility": "library", "status": "published",
           "dataset": DS, "audience_roles": [], "description": ("One line per hub across all HUB OPS reports. " + NOTE)[:500],
           "definition": {"pages": pages, "colors": {"it_hu_4p": BAD_HIGH, "prd_hu_4p": BAD_HIGH,
                                                     "grc_scan_pend": BAD_HIGH}}}
    f = os.path.join(HERE, "pulse_hub_hod_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep)
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    print(r)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash_id):
    links = [("WM_HUB_HOD_DASHBOARD", "HUB OPS - HOD Dashboard (one line per hub)", f"{pulse.B}/reports/dynamic/{dash_id}"),
             ("WM_HUB_HOD_SUMMARY", "HUB OPS - HOD summary (table)", f"{pulse.B}/masters/view/{MASTER}?sort=INT_HU&dir=desc")]
    tree = pulse.call("GET", "/api/v1/reports/tree?tree=dept:WAREHOUSE")["data"]
    have = {i.get("report_code") or (i.get("report") or {}).get("code") for i in tree.get("items", [])
            if i.get("folder_id") == FOLDER_ID}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": code}))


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
            print(v["id"], r.status_code, r.text[:250])
    print("visuals ok", ok, "fail", bad)
    r = pulse.s.get(pulse.B + f"/api/v1/masters/{MASTER}/rows?limit=3")
    print("master", r.status_code, r.text[:200])


if __name__ == "__main__":
    master()
    dataset()
    d = dashboard()
    print("dashboard", d)
    folder(d)
    test(d)
