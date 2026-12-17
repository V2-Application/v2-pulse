"""User 16-11-2026: STORE PRD-0005 dashboard 746b5d32 - tab of HUs deleted from PRD 0005, HU wise and summary, with the
stock transfer 0005 -> 0001, HU count and HU x article. Rows ROW_TYPE 'HU DELETED' in PULSE.V_WM_STORE_PRD_0005_BI
(EVENT 'HU DELETED' = HU x article lines, 'TRANSFER 0005 TO 0001' = all 0005 -> 0001 transfers store x article x day).
Pages p8 summary, p9 HU wise. Master wm-store-hu-deleted + folder links. Mart copy serving switched off (live view).
Run with env PE / PP. Re-runnable."""
import copy
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DS, DID = "wm_store_prd_0005", "746b5d32-45a9-4f47-814b-cefd1d633fd7"
FOLDERS = ["58dc4acc-3086-4c6e-840f-adc13fcde558", "f21ca340-4972-4498-b3a1-750d3e695774"]
MST, MST_SRC = "wm-store-hu-deleted", "V2RETAIL.PULSE.V_WM_STORE_HU_DELETED"
NOTE = ("Store PRD HUs deleted in SAP (HU status 0060, packed at the store in sloc 0005) and stock transfers from sloc 0005 "
        "to 0001 (mvt 311 less 312 reversals). Deleted date = SAP HU change date. 'Transfer from deleted HUs' = same-day "
        "0005 -> 0001 transfer of the same store x article matched to the deleted HU. Since 29-05-2026, refreshed daily 07:30 IST.")
DELF = {"dim": "row_type", "op": "in", "values": ["HU DELETED"]}


def M(key, label, agg, col):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": "num", "time_agg": "sum"}


MEAS = [M("del_hus", "HUs deleted", "count_distinct", "DELETED_HU"), M("del_qty", "Deleted HU qty", "sum", "DELETED_QTY"),
        M("del_tr_qty", "Transferred 0005 to 0001 from deleted HUs", "sum", "TR_MATCHED_QTY"),
        M("tr_qty", "Total transfer 0005 to 0001", "sum", "TR_QTY"),
        M("days_prd", "Max days in PRD", "max", "AGING_DAYS")]
DIMS = [{"col": "EVENT_DATE", "key": "event_month", "type": "date", "grain": "month", "group": "TD HU", "label": "Event month"}]


def K(id_, x, w, title, m, h):
    return {"id": id_, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": h}


def T(id_, title, dims, meas, y, h, sort, limit=500, x=0, w=12, d="desc"):
    return {"id": id_, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
            "limit": limit, "sort": {"by": sort, "dir": d}}


def main():
    ds = next(d for d in pulse.call("GET", "/api/v1/admin/bi/datasets")["data"] if d["code"] == DS)
    json.dump(ds, open(os.path.join(HERE, f"backup_dataset_{DS}_before_hu_deleted.json"), "w"), indent=1)
    for k in ("reports", "updated_at"):
        ds.pop(k, None)
    have = {d["key"] for d in ds["dimensions"]}
    ds["dimensions"] += [d for d in DIMS if d["key"] not in have]
    have = {m["key"] for m in ds["measures"]}
    ds["measures"] += [m for m in MEAS if m["key"] not in have]
    print(str(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))[:200])
    print("mart serve off", pulse.call("PUT", f"/api/v1/admin/bi/mart/datasets/{DS}", {"serve": False}))

    rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")
    rep = rep.get("data") or rep
    json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID}_before_hu_deleted.json"), "w"), indent=1)
    pages = [p for p in rep["definition"]["pages"] if p["id"] not in ("p8", "p9")]
    lr = next(copy.deepcopy(v) for v in pages[0]["visuals"] if v["id"].startswith("lastref"))
    kh = lr["h"]

    def tile(pid):
        t = copy.deepcopy(lr)
        t.update(id=f"lastref_{pid}", x=10, y=0, w=2, h=kh)
        return t

    sl = [{"dim": "event_month"}, {"dim": "event_date"}, {"dim": "store_code"}, {"dim": "zone"}, {"dim": "region"},
          {"dim": "store_status"}, {"dim": "seg"}, {"dim": "div"}, {"dim": "maj_cat"}]
    sm = ["del_hus", "del_qty", "del_tr_qty", "tr_qty"]
    p8 = [K("dk1", 0, 2, "HUs deleted", "del_hus", kh), K("dk2", 2, 3, "Deleted HU qty", "del_qty", kh),
          K("dk3", 5, 3, "Transfer 0005 to 0001 from deleted HUs", "del_tr_qty", kh),
          K("dk4", 8, 2, "Total transfer 0005 to 0001", "tr_qty", kh), tile("p8"),
          T("dm", "Month wise - HUs deleted vs transfer 0005 to 0001", ["event_month"], ["t_stores"] + sm, kh, 5,
            "event_month", 50),
          T("ds", "Store wise - HUs deleted and transfer 0005 to 0001", ["store", "zone", "region"], sm, kh + 5, 10,
            "del_hus", 1000),
          T("dd", "Day wise", ["event_date"], ["t_stores"] + sm, kh + 15, 8, "tr_qty", 400),
          T("dc", "Major category wise", ["seg", "div", "maj_cat"], sm, kh + 23, 8, "del_qty", 500)]
    p9 = [K("ek1", 0, 3, "HUs deleted", "del_hus", kh), K("ek2", 3, 3, "Deleted HU qty", "del_qty", kh),
          K("ek3", 6, 4, "Transferred 0005 to 0001 from these HUs", "del_tr_qty", kh), tile("p9"),
          T("eh", "HU wise - deleted HUs (created date, deleted date, days in PRD)",
            ["store_code", "store_name", "hu", "hu_date", "event_date"], ["t_arts", "del_qty", "del_tr_qty", "days_prd"],
            kh, 12, "del_qty", 5000),
          T("ea", "HU x Article - deleted HUs", ["store_code", "hu", "event_date", "article", "article_desc", "maj_cat"],
            ["del_qty", "del_tr_qty"], kh + 12, 12, "del_qty", 5000)]
    pages += [{"id": "p8", "name": "HU deleted - summary (0005 to 0001)", "slicers": sl, "visuals": p8, "filters": [DELF]},
              {"id": "p9", "name": "HU deleted - HU wise", "slicers": sl, "visuals": p9,
               "filters": [DELF, {"dim": "event", "op": "in", "values": ["HU DELETED"]}]}]
    rep["definition"]["pages"] = pages
    body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description",
                                "definition") if k in rep}
    print(str(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))[:200])

    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    mb = {"code": MST, "name": "STORE HU deleted + transfer 0005 to 0001 (HU x article)", "description": NOTE,
          "source_object": MST_SRC, "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh",
          "sensitivity": "internal", "status": "live", "tags": ["warehouse", "store", "hu", "deleted", "0005"],
          "refresh_note": NOTE, "scope_column": None, "audience_roles": [], "cache_seconds": 900, "default_sort": None}
    if MST not in existing:
        print(pulse.call("POST", "/api/v1/admin/masters", mb))
    print(str(pulse.call("POST", f"/api/v1/admin/masters/{MST}/profile"))[:120])
    mb["columns"] = pulse.call("GET", f"/api/v1/masters/{MST}")["data"]["columns"]
    mb["default_sort"] = "EVENT_DATE"
    print(str(pulse.call("PUT", f"/api/v1/admin/masters/{MST}", mb))[:200])
    code = "WM_STORE_HU_DELETED_LIST"
    print(str(pulse.call("POST", "/api/v1/admin/reports", {
        "code": code, "name": "STORE HU deleted + transfer 0005 to 0001 - HU x article (Excel export)",
        "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE", "kind": "link",
        "url": f"{pulse.B}/masters/view/{MST}?sort=EVENT_DATE&dir=desc", "status": "live", "audience_roles": [],
        "tags": ["warehouse", "store", "hu"]}))[:200])
    have = ""
    for tree in ("dept:WAREHOUSE", "central"):
        have += str(pulse.s.get(pulse.B + "/api/v1/reports/tree", params={"tree": tree}).json())
    for fid in FOLDERS:
        if code in have:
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
            if r.status_code != 200 or (p["id"] in ("p8", "p9") and v["type"] in ("kpi", "table")):
                print(p["id"], v["id"], r.status_code, str(rows)[:160])
    print("visuals ok", ok, "fail", bad)


if __name__ == "__main__":
    main()
