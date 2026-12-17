"""Add tab "BLANK BIN TYPE" to the RDC bin movement dashboard 52bab60b (user 25-11-2026): E01/E03 pick bins that hold
stock while bin type (LAGP.LPTYP F1/G1) is blank - bin wise stock, last movement, how stock came in, why the bin type is
blank and which process / FM did it. Segment + division filters. Data rebuilt once a day 06:00 IST
(GOLD.TASK_RDC_BLANK_BINTYPE -> GOLD.RDC_BLANK_BINTYPE_STK).

A Pulse dashboard reads ONE dataset, so dataset wm_rdc_bin_mvmt is re-pointed to PULSE.V_WM_RDC_BIN_MVMT_DS
(= V_WM_RDC_BIN_MVMT_ART rows with ROW_SRC 'MAIN' + blank-bin rows with ROW_SRC 'BLANK_BIN_TYPE', BB_* columns).
Every existing page gets a fixed page filter row_src = MAIN (so old tabs show exactly what they showed before); the new
page filters row_src = BLANK_BIN_TYPE. Masters keep reading V_WM_RDC_BIN_MVMT_ART. Full list: master wm-rdc-blank-bin-type.
Re-runnable. Run with env PE / PP:  python add_blank_bintype_tab.py"""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = "52bab60b-6c3a-4ebb-8fc1-b52b9aea15ce"
DS = "wm_rdc_bin_mvmt"
SRC = "V2RETAIL.PULSE.V_WM_RDC_BIN_MVMT_DS"
FOLDER_ID = "1022dfd3-04dc-4d31-ad0b-1b663cf803d0"
MASTER = "wm-rdc-blank-bin-type"
PAGE_ID, PAGE = "p6", "BLANK BIN TYPE"
NOTE = ("RDC pick bins (DH24 E01 / DW01 E03, excl. BLK / BLF) that HOLD STOCK while the bin type (F1 / G1) is blank: bin x "
        "article stock, last movement, last putaway (how the stock came in), why the bin type is blank and which HHT "
        "process / FM blanked it, and the fix. Rebuilt once a day 06:00 IST.")

# (column, key, label, group) - dims are looked up by column first, so existing keys are reused
DIMS = [("ROW_SRC", "row_src", "Row source", "System"),
        ("FLOOR", "floor", "Floor", "Bin"), ("SECTION", "section", "Section", "Bin"), ("BIN", "bin", "Bin", "Bin"),
        ("ARTICLE", "article", "Article", "Article"), ("ARTICLE_DESC", "article_desc", "Article desc", "Article"),
        ("LAST_MOVEMENT_DATE", "last_movement_date", "Last movement date", "Bin"),
        ("BB_PICK_AREA", "bb_pick_area", "Picking area (KOBER)", "Blank bin type"),
        ("BB_EXPECTED_BIN_TYPE", "bb_expected_type", "Expected bin type", "Blank bin type"),
        ("BB_LAST_TO", "bb_last_to", "Last TO", "Blank bin type"),
        ("BB_LAST_TO_MOVEMENT", "bb_last_to_mvt", "Last TO movement type", "Blank bin type"),
        ("BB_LAST_TO_USER", "bb_last_to_user", "Last TO user", "Blank bin type"),
        ("BB_LAST_PUTAWAY_DATE", "bb_putaway_date", "Last putaway date", "Blank bin type"),
        ("BB_LAST_PUTAWAY_TO", "bb_putaway_to", "Last putaway TO", "Blank bin type"),
        ("BB_LAST_PUTAWAY_MOVEMENT", "bb_putaway_mvt", "Last putaway movement", "Blank bin type"),
        ("BB_PUTAWAY_FROM", "bb_putaway_from", "Putaway from (st type / bin)", "Blank bin type"),
        ("BB_PUTAWAY_USER", "bb_putaway_user", "Putaway user", "Blank bin type"),
        ("BB_PUTAWAY_PROCESS", "bb_putaway_process", "How stock came in", "Blank bin type"),
        ("BB_PUTAWAY_CHANNEL", "bb_putaway_channel", "Putaway channel", "Blank bin type"),
        ("BB_LAST_BIN_GRT_PICK_DATE", "bb_grt_date", "Last BIN-GRT pick", "Blank bin type"),
        ("BB_LAST_V11_SAVE_DATE", "bb_v11_date", "Last MSA (V11) stock-take save", "Blank bin type"),
        ("BB_BIN_MASTER_CHANGED_BY", "bb_changed_by", "Bin master changed by", "Blank bin type"),
        ("BB_BIN_MASTER_CHANGED_ON", "bb_changed_on", "Bin master changed on", "Blank bin type"),
        ("BB_BLANK_REASON", "bb_reason", "Why bin type is blank", "Blank bin type"),
        ("BB_REASON_DETAIL", "bb_reason_detail", "Reason detail", "Blank bin type"),
        ("BB_CLEARED_BY", "bb_cleared_by", "Blanked by process / FM", "Blank bin type"),
        ("BB_FIX", "bb_fix", "Fix", "Blank bin type")]


def M(key, label, agg, col, fmt="num", time_agg="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": time_agg}


MEAS = [M("bb_bins", "Blank-type bins with stock", "count_distinct", "BB_BIN_KEY"),
        M("bb_lines", "Bin x article lines", "count_distinct", "BB_ART_KEY"),
        M("bb_qty", "Stock qty", "sum", "BB_STK_QTY"), M("bb_val", "Stock value", "sum", "BB_STK_VAL", "inr"),
        M("bb_days", "Days since last movement", "max", "BB_DAYS_SINCE_LAST_MOVEMENT"),
        M("bb_full_list", "Full list (all rows)", "max", "BB_FULL_LIST_URL", "link", "last")]


def dataset():
    ds = next(d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
    json.dump(ds, open(os.path.join(HERE, "backup_dataset_wm_rdc_bin_mvmt_before_blank_bintype.json"), "w"), indent=1)
    ds["source_object"] = SRC
    bycol = {d["col"]: d["key"] for d in ds["dimensions"]}
    keys = {d["key"] for d in ds["dimensions"]}
    k = {}
    for col, key, label, grp in DIMS:
        if col in bycol:
            k[key] = bycol[col]
            continue
        while key in keys:
            key += "_x"
        ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": grp, "label": label})
        keys.add(key)
        k[key] = key
    have = {m["key"] for m in ds["measures"]}
    ds["measures"] += [m for m in MEAS if m["key"] not in have]
    body = {x: v for x, v in ds.items() if x not in ("reports", "updated_at")}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body))
    dimkey = {col: k.get(key, bycol.get(col, key)) for col, key, _, _ in DIMS}
    for d in ds["dimensions"]:
        dimkey.setdefault(d["col"], d["key"])
    return dimkey


def dashboard(dk):
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DASH[:8]}_before_blank_bintype.json"), "w"), indent=1)
    body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
    rs = dk["ROW_SRC"]
    pages = []
    for p in rep["definition"]["pages"]:
        if p["id"] == PAGE_ID:
            continue
        f = [x for x in p.get("filters", []) if x["dim"] != rs] + [{"dim": rs, "op": "in", "values": ["MAIN"]}]
        pages.append(dict(p, filters=f))
    lr = next(v for p in pages for v in p["visuals"] if v["id"].startswith("lastref"))
    h = lr["h"]
    D = lambda *cols: [dk[c] for c in cols]  # noqa: E731

    def K(i, title, m, x, w=2):
        return {"id": f"xk{i}", "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": h}

    def T(id, title, dims, meas, y, hh, limit, sort="bb_qty"):
        return {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": 0, "y": y, "w": 12,
                "h": hh, "limit": limit, "sort": {"by": sort, "dir": "desc"}}

    y = h
    vis = [K(0, "Blank-type bins with stock", "bb_bins", 0), K(1, "Bin x article lines", "bb_lines", 2),
           K(2, "Stock qty", "bb_qty", 4), K(3, "Stock value", "bb_val", 6),
           {"id": "xlink", "type": "table", "title": "Full list download", "dims": [], "measures": ["bb_full_list"],
            "totals": False, "x": 8, "y": 0, "w": 2, "h": h},
           dict(lr, id=f"lastref_{PAGE_ID}", x=10, y=0, w=2, h=h)]
    vis.append(T("x1", "WHY BIN TYPE IS BLANK - process / FM that blanked it and the fix",
                 D("RDC_CODE", "BB_BLANK_REASON", "BB_CLEARED_BY", "BB_FIX"),
                 ["bb_bins", "bb_lines", "bb_qty", "bb_val"], y, 5, 50))
    y += 5
    vis.append(T("x2", "How the stock came into the blank-type bins (last putaway)",
                 D("RDC_CODE", "BB_PUTAWAY_PROCESS", "BB_PUTAWAY_CHANNEL", "BB_LAST_PUTAWAY_MOVEMENT"),
                 ["bb_bins", "bb_qty", "bb_val"], y, 5, 100))
    y += 5
    vis.append(T("x3", "Segment / division wise", D("RDC_CODE", "SEGMENT", "DIVISION", "BB_PICK_AREA"),
                 ["bb_bins", "bb_lines", "bb_qty", "bb_val"], y, 6, 500))
    y += 6
    vis.append(T("x4", "BIN WISE - stock, last movement, last putaway, reason",
                 D("RDC_CODE", "FLOOR", "BIN", "BB_PICK_AREA", "BB_EXPECTED_BIN_TYPE", "LAST_MOVEMENT_DATE",
                   "BB_LAST_TO_MOVEMENT", "BB_LAST_PUTAWAY_DATE", "BB_PUTAWAY_PROCESS", "BB_PUTAWAY_USER",
                   "BB_BLANK_REASON", "BB_CLEARED_BY"),
                 ["bb_lines", "bb_qty", "bb_val", "bb_days"], y, 12, 5000))
    y += 12
    vis.append(T("x5", "Bin x article (seg / div) - top 5000 by qty, all rows: Full list download",
                 D("RDC_CODE", "SEGMENT", "DIVISION", "BIN", "ARTICLE", "ARTICLE_DESC", "BB_BLANK_REASON"),
                 ["bb_qty", "bb_val"], y, 10, 5000))
    sl = [{"dim": d} for d in D("RDC_CODE", "SEGMENT", "DIVISION", "BB_BLANK_REASON", "BB_PICK_AREA", "FLOOR",
                                "BB_PUTAWAY_PROCESS")]
    page = {"id": PAGE_ID, "name": PAGE, "slicers": sl, "visuals": vis,
            "filters": [{"dim": rs, "op": "in", "values": ["BLANK_BIN_TYPE"]}]}
    pages.append(page)
    body["definition"] = dict(rep["definition"], pages=pages)
    print(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))
    return body


def master():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    body = {"code": MASTER, "name": "RDC BIN MVMT - Blank bin type with stock (full list)", "description": NOTE,
            "source_object": "V2RETAIL.PULSE.V_WM_RDC_BLANK_BINTYPE_LIST", "layer": "department",
            "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh", "sensitivity": "internal", "status": "live",
            "tags": ["warehouse", "rdc", "bin", "bin-type"], "refresh_note": NOTE, "scope_column": None,
            "audience_roles": [], "cache_seconds": 900, "default_sort": None}
    if MASTER not in existing:
        print(pulse.call("POST", "/api/v1/admin/masters", body))
    print(pulse.call("POST", f"/api/v1/admin/masters/{MASTER}/profile"))
    body["columns"] = pulse.call("GET", f"/api/v1/masters/{MASTER}")["data"]["columns"]
    body["default_sort"] = "BB_STK_QTY"
    print(pulse.call("PUT", f"/api/v1/admin/masters/{MASTER}", body))
    code = "WM_RDC_BLANK_BIN_TYPE"
    link = {"code": code, "name": "RDC BIN MVMT - Blank bin type with stock (full list)", "description": NOTE,
            "layer": "department", "owner_dept": "WAREHOUSE", "kind": "link",
            "url": f"{pulse.B}/masters/view/{MASTER}?sort=BB_STK_QTY&dir=desc", "status": "live", "audience_roles": [],
            "tags": ["warehouse", "rdc", "bin", "bin-type"]}
    r = pulse.s.post(pulse.B + "/api/v1/admin/reports", json=link)
    print("link", r.status_code)
    if r.status_code == 200:
        print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": code}))


def serve_live():
    # Pulse may serve this dataset from its mart copy of the OLD view; serve live so the new source shows at once
    r = pulse.s.put(pulse.B + f"/api/v1/admin/bi/mart/datasets/{DS}", json={"serve": False})
    print("mart serve live", r.status_code, r.text[:200])


def test(body):
    for p in body["definition"]["pages"]:
        for v in p["visuals"]:
            q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": 3, "filters": p.get("filters", [])}
            if v.get("sort"):
                q["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
            ok = r.status_code == 200
            if p["id"] == PAGE_ID or not ok:
                print(p["id"], v["id"], r.status_code, r.text[:250])
        print("page", p["id"], p["name"], "checked")
    r = pulse.s.get(pulse.B + f"/api/v1/masters/{MASTER}/rows?limit=2")
    print("master", r.status_code, r.text[:300])


if __name__ == "__main__":
    dk = dataset()
    b = dashboard(dk)
    master()
    if "--live" in sys.argv:   # only if the new tab stays empty in the UI (mart still serving the old view)
        serve_live()
    test(b)
    print(f"\nOpen: {pulse.B}/reports/dynamic/{DASH}?page={len(b['definition']['pages']) - 1}")
