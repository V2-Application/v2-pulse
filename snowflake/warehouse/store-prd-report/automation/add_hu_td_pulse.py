"""User 12-11: STORE PRD-0005 dashboard 746b5d32 - TD HU created at store + TD HU dispatched from store
(dispatched = PGI + invoice + gate exit) + detail. Dataset wm_store_prd_0005 -> PULSE.V_WM_STORE_PRD_0005_BI
(ROW_TYPE CLOSING / TD HU); existing pages get filter ROW_TYPE = CLOSING. New pages p5 TD summary (DAY_FLAG TD),
p6 detail (all days), p7 dispatch in process. Master wm-store-hu-td + folder links. Edits live objects in place.
Run with env PE / PP. Re-runnable."""
import copy
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DS, DID = "wm_store_prd_0005", "746b5d32-45a9-4f47-814b-cefd1d633fd7"
SRC = "V2RETAIL.PULSE.V_WM_STORE_PRD_0005_BI"
FOLDERS = ["58dc4acc-3086-4c6e-840f-adc13fcde558", "f21ca340-4972-4498-b3a1-750d3e695774"]
MST, MST_SRC = "wm-store-hu-td", "V2RETAIL.PULSE.V_WM_STORE_HU_TD"
NOTE = ("Store HUs created and dispatched per closing day (Snowflake closing, D-1 = yesterday), HU x article, 35 days. "
        "CREATED = HU packed at the store that day (VEKP/VEPO, store sloc). DISPATCHED = PGI done + invoice created + "
        "gate exit done; date = gate exit date. IN PROCESS = store delivery PGI'd in the last 7 days without gate exit "
        "(PGI DONE - INVOICE PENDING / INVOICE DONE - GATE EXIT PENDING). Refreshed daily 07:30 IST.")


def D(col, key, label, group="TD HU"):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def M(key, label, agg, col):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": "num", "time_agg": "sum"}


DIMS = [D("ROW_TYPE", "row_type", "Row type", "Info"), D("EVENT", "event", "Event"),
        D("EVENT_DATE_TXT", "event_date", "Event date"), D("EVENT_TIME", "event_time", "Event time"),
        D("DAY_FLAG", "day_flag", "Closing day (D-1/D-2)"), D("DISPATCH_STAGE", "dispatch_stage", "Dispatch stage"),
        D("HU_CREATED_TIME", "hu_created_time", "HU created time"), D("CREATED_BY", "created_by", "HU created by"),
        D("DELIVERY", "delivery", "Delivery"), D("DLV_TYPE", "dlv_type", "Delivery type"),
        D("TO_PLANT", "to_plant", "To plant"), D("TO_PLANT_NAME", "to_plant_name", "To plant name"),
        D("PGI_DATE", "pgi_date", "PGI date"), D("INVOICE", "invoice", "Invoice"), D("GATE_PASS", "gate_pass", "Gate pass"),
        D("GATE_EXIT_NO", "gate_exit_no", "Gate exit no"), D("EXIT_DATE", "exit_date", "Gate exit date"),
        D("EXIT_TIME", "exit_time", "Gate exit time"), D("VEHICLE", "vehicle", "Vehicle"), D("SLOC", "sloc", "SLOC")]
MEAS = [M("c_hus", "HUs created", "count_distinct", "CREATED_HU"), M("c_qty", "Created qty", "sum", "CREATED_QTY"),
        M("d_hus", "HUs dispatched", "count_distinct", "DISPATCHED_HU"), M("d_qty", "Dispatched qty", "sum", "DISPATCHED_QTY"),
        M("p_hus", "HUs dispatch in process", "count_distinct", "IN_PROCESS_HU"),
        M("p_qty", "Dispatch in process qty", "sum", "IN_PROCESS_QTY"),
        M("t_stores", "Stores", "count_distinct", "STORE_CODE"), M("t_arts", "Articles", "count_distinct", "ARTICLE"),
        M("t_dlv", "Deliveries", "count_distinct", "DELIVERY"), M("t_exits", "Gate exits", "count_distinct", "GATE_EXIT_NO")]
CL = {"dim": "row_type", "op": "in", "values": ["CLOSING"]}
TDF = {"dim": "row_type", "op": "in", "values": ["TD HU"]}


def K(id_, x, w, title, m, y=0, h=3):
    return {"id": id_, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": y, "w": w, "h": h}


def T(id_, title, dims, meas, y, h, sort, limit=500, x=0, w=12):
    return {"id": id_, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
            "limit": limit, "sort": {"by": sort, "dir": "desc"}}


def main():
    ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
    json.dump(ds, open(os.path.join(HERE, f"backup_dataset_{DS}_before_hu_td.json"), "w"), indent=1)
    for k in ("reports", "updated_at"):
        ds.pop(k, None)
    ds["source_object"] = SRC
    have = {d["key"] for d in ds["dimensions"]}
    ds["dimensions"] += [d for d in DIMS if d["key"] not in have]
    have = {m["key"] for m in ds["measures"]}
    ds["measures"] += [m for m in MEAS if m["key"] not in have]
    print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:200])

    rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
    rep = rep.get("data") or rep
    json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_before_hu_td.json"), "w"), indent=1)
    pages = [p for p in rep["definition"]["pages"] if p["id"] not in ("p5", "p6", "p7")]
    for p in pages:
        p["filters"] = [f for f in p.get("filters", []) if f["dim"] != "row_type"] + [CL]
    lr = next(copy.deepcopy(v) for v in pages[0]["visuals"] if v["id"].startswith("lastref"))
    kh = lr["h"]

    def tile(pid, x=10, y=0):
        t = copy.deepcopy(lr)
        t.update(id=f"lastref_{pid}", x=x, y=y, w=2, h=kh)
        return t

    sl = [{"dim": "store_code"}, {"dim": "zone"}, {"dim": "region"}, {"dim": "store_status"}]
    cd = ["c_hus", "c_qty", "d_hus", "d_qty"]
    p5 = [K("x1", 0, 2, "D-1 HUs created", "c_hus", h=kh), K("x2", 2, 2, "D-1 created qty", "c_qty", h=kh),
          K("x3", 4, 2, "D-1 HUs dispatched", "d_hus", h=kh), K("x4", 6, 2, "D-1 dispatched qty", "d_qty", h=kh),
          K("x5", 8, 2, "D-1 gate exits", "t_exits", h=kh), tile("p5"),
          T("xs", "Store wise - D-1 HU created vs dispatched", ["store", "zone", "region"], ["t_stores"] + cd + ["t_exits"],
            kh, 10, "c_hus", 1000),
          T("xg", "D-1 dispatch - gate exit wise (PGI + invoice + gate exit)",
            ["store", "to_plant", "to_plant_name", "delivery", "invoice", "gate_exit_no", "exit_time", "vehicle"],
            ["d_hus", "d_qty"], kh + 10, 8, "d_hus", 1000),
          T("xz", "Zone wise", ["zone", "region"], ["t_stores"] + cd, kh + 18, 6, "c_hus")]
    p6 = [K("u1", 0, 3, "HUs created", "c_hus", h=kh), K("u2", 3, 3, "HUs dispatched", "d_hus", h=kh),
          K("u3", 6, 2, "Created qty", "c_qty", h=kh), K("u4", 8, 2, "Dispatched qty", "d_qty", h=kh), tile("p6"),
          T("ud", "Day wise - HU created vs dispatched", ["event_date", "day_flag"], ["t_stores"] + cd, kh, 6, "event_date", 100),
          T("uh", "HU list - created / dispatched", ["event_date", "event", "store", "hu", "hu_created_time",
            "dispatch_stage", "delivery", "invoice", "gate_exit_no", "exit_date", "exit_time", "vehicle"],
            ["t_arts", "c_qty", "d_qty"], kh + 6, 12, "event_date", 5000),
          T("ua", "HU x article", ["event_date", "event", "store_code", "store_name", "hu", "article", "article_desc",
            "maj_cat"], ["c_qty", "d_qty"], kh + 18, 12, "event_date", 5000)]
    p7 = [K("v1", 0, 3, "HUs in process", "p_hus", h=kh), K("v2", 3, 3, "Qty in process", "p_qty", h=kh),
          K("v3", 6, 2, "Deliveries", "t_dlv", h=kh), K("v4", 8, 2, "Stores", "t_stores", h=kh), tile("p7"),
          T("vs", "Dispatch stage", ["dispatch_stage"], ["t_stores", "t_dlv", "p_hus", "p_qty"], kh, 4, "p_hus", 20),
          T("vd", "Delivery wise - PGI done, gate exit pending",
            ["pgi_date", "store", "to_plant", "to_plant_name", "delivery", "invoice", "dispatch_stage"],
            ["p_hus", "p_qty"], kh + 4, 10, "p_hus", 2000),
          T("vh", "HU list - dispatch in process", ["pgi_date", "store", "hu", "delivery", "invoice", "dispatch_stage"],
            ["t_arts", "p_qty"], kh + 14, 10, "p_qty", 5000)]
    pages += [
        {"id": "p5", "name": "Closing D-1 HU created & dispatched", "slicers": sl, "visuals": p5,
         "filters": [TDF, {"dim": "day_flag", "op": "in", "values": ["D-1"]}]},
        {"id": "p6", "name": "HU created / dispatched detail", "slicers": [{"dim": "event_date"}, {"dim": "day_flag"},
                                                                           {"dim": "event"}] + sl, "visuals": p6,
         "filters": [TDF, {"dim": "event", "op": "in", "values": ["CREATED", "DISPATCHED"]}]},
        {"id": "p7", "name": "Dispatch in process", "slicers": [{"dim": "dispatch_stage"}, {"dim": "pgi_date"}] + sl,
         "visuals": p7, "filters": [TDF, {"dim": "event", "op": "in", "values": ["IN PROCESS"]}]}]
    rep["definition"]["pages"] = pages
    body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                                "definition") if k in rep}
    print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:200])

    # master (full export) + folder links
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    mb = {"code": MST, "name": "STORE HU created / dispatched (HU x article)", "description": NOTE, "source_object": MST_SRC,
          "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh", "sensitivity": "internal",
          "status": "live", "tags": ["warehouse", "store", "hu", "dispatch", "0005"], "refresh_note": NOTE,
          "scope_column": None, "audience_roles": [], "cache_seconds": 900, "default_sort": None}
    if MST not in existing:
        print(pulse.call("POST", "/api/v1/admin/masters", mb))
    print(pulse.call("POST", f"/api/v1/admin/masters/{MST}/profile"))
    mb["columns"] = pulse.call("GET", f"/api/v1/masters/{MST}")["data"]["columns"]
    mb["default_sort"] = "EVENT_DATE"
    print(str(pulse.call("PUT", f"/api/v1/admin/masters/{MST}", mb))[:200])
    code = "WM_STORE_HU_TD_LIST"
    print(str(pulse.call("POST", "/api/v1/admin/reports", {
        "code": code, "name": "STORE HU created / dispatched - HU x article (Excel export)", "description": NOTE,
        "layer": "department", "owner_dept": "WAREHOUSE", "kind": "link",
        "url": f"{pulse.B}/masters/view/{MST}?sort=EVENT_DATE&dir=desc", "status": "live", "audience_roles": [],
        "tags": ["warehouse", "store", "hu"]}))[:200])
    have = ""
    for tree in ("dept:WAREHOUSE", "central"):
        have += str(pulse.s.get(pulse.B + "/api/v1/reports/tree", params={"tree": tree}).json())
    for fid in FOLDERS:
        if fid in have and code in have:     # already linked (re-run): no duplicate folder item
            continue
        r = pulse.s.post(pulse.B + f"/api/v1/reports/folders/{fid}/items", json={"kind": "report", "report_code": code})
        print("folder", fid[:8], r.status_code, r.text[:120])

    ok = bad = 0
    for p in pages:
        for v in p["visuals"]:
            b = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100),
                 "filters": p.get("filters", [])}
            if v.get("sort"):
                b["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b, timeout=180)
            ok += r.status_code == 200
            bad += r.status_code != 200
            rows = r.json().get("data", {}).get("rows") if r.status_code == 200 else r.text[:200]
            if r.status_code != 200 or v["type"] == "kpi":
                print(p["id"], v["id"], r.status_code, str(rows)[:120])
    print("visuals ok", ok, "fail", bad)


if __name__ == "__main__":
    main()
