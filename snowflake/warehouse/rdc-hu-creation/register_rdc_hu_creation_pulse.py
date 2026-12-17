"""Register RDC HU CREATION on V2Pulse (user 24-11-2026): new folder "RDC HU CREATION" inside
dept:WAREHOUSE > RDC-OPS > REPORTS (e097b223). Dataset wm_rdc_hu_creation over PULSE.V_WM_RDC_HU_CREATION
(build_rdc_hu_creation.py). Run with env PE / PP (Pulse login, never saved). Re-runnable."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = "e097b223-f961-4c07-b536-d869bc11247e"      # WAREHOUSE > RDC-OPS > REPORTS
TREE = "dept:WAREHOUSE"
FOLDER = "RDC HU CREATION"
DS = "wm_rdc_hu_creation"
CODE = "WM_RDC_HU_CREATION_DASHBOARD"
VIEW = "V2RETAIL.PULSE.V_WM_RDC_HU_CREATION"
NAME = "RDC HU CREATION - DATE WISE HU CREATED + BORA / CARTOON PACKING MATERIAL"
NOTE = ("HUs created per day at RDC DH24 / DW01 / DK04 (Snowflake BRONZE.VEKP, created-on date). Packing material: "
        "BORA = 11, CARTOON = 1512002250 and 22 (22 counted as carton). HU against delivery: RDC = delivery shipping point (LIKP.VSTEL), "
        "To store = receiving store. Non-assigned = HU packed without delivery. BORA % / CARTOON % = out of every 100 "
        "HUs created. Refresh hourly; a HU shows once its delivery reaches Snowflake (about 1 day lag).")


def D(col, key, label, group):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


DIMS = [D("HU_YEAR", "year", "Year", "Date"), D("HU_MONTH", "month", "Month", "Date"), D("HU_DAY", "day", "HU created date", "Date"),
        D("RDC", "rdc", "RDC", "RDC"), D("RDC_NM", "rdc_nm", "RDC name", "RDC"), D("HU_TYPE", "hu_type", "HU type", "HU"),
        D("PM_TYPE", "pm_type", "Packing material type", "HU"), D("PACKING_MATERIAL", "pm", "Packing material", "HU"),
        D("TO_STORE", "to_store", "To store", "Store"), D("TO_STORE_NM", "to_store_nm", "To store name", "Store"),
        # 26-11-2026 duplicate HU tab (ROW_SRC = 'DUP' rows; creation pages are fixed to ROW_SRC = 'CREATION')
        D("ROW_SRC", "row_src", "Row source", "Source"),
        D("EXT_HU", "ext_hu", "External HU", "Dup"), D("INT_HU", "int_hu", "Internal HU", "Dup"),
        D("DUP_REASON", "dup_reason", "Duplicate reason", "Dup"), D("DUP_PGI_STATUS", "dup_pgi_status", "PGI status (ext HU)", "Dup"),
        D("DUP_HU_PGI", "dup_hu_pgi", "HU PGI", "Dup"), D("DUP_DLV_STO", "dup_dlv_sto", "Delivery / STO", "Dup"),
        D("DUP_TO_PLANT", "dup_to_plant", "Delivery to plant", "Dup"), D("DUP_DLV_TIME", "dup_dlv_time", "Delivery created at", "Dup"),
        D("DUP_CREATED_BY", "dup_created_by", "Created by", "Dup"), D("DUP_HU_PLANT", "dup_hu_plant", "HU created at", "Dup"),
        D("DUP_REASON_DETAIL", "dup_reason_detail", "Reason detail", "Dup"), D("DUP_GAP", "dup_gap", "Time gap", "Dup"),
        D("DUP_CORR_STATUS", "dup_corr", "Correction status", "Dup"), D("DUP_STO_STATUS", "dup_sto", "STO status (deleted HU)", "Dup")]
MEAS = [M("hu", "TTL HU created", "sum", "HU_CNT"), M("bora", "BORA HU", "sum", "BORA_HU"),
        M("cartoon", "CARTOON HU", "sum", "CARTOON_HU"), M("vendor", "VENDOR HU", "sum", "VENDOR_HU"),
        M("bora_pct", "BORA % (of 100 HU)", "ratio", None, "pct", num="bora", den="hu"),
        M("cartoon_pct", "CARTOON % (of 100 HU)", "ratio", None, "pct", num="cartoon", den="hu"),
        M("vendor_pct", "VENDOR % (of 100 HU)", "ratio", None, "pct", num="vendor", den="hu"),
        M("qty", "Qty packed (pcs)", "sum", "QTY"), M("pcs_hu", "Pcs per HU", "ratio", None, "num", num="qty", den="hu"),
        M("bora_qty", "BORA qty", "sum", "BORA_QTY"), M("cartoon_qty", "CARTOON qty", "sum", "CARTOON_QTY"),
        M("stores", "Stores", "count_distinct", "TO_STORE"),
        M("dup_ext", "Duplicate external HU", "sum", "DUP_EXT_HU"), M("dup_int", "Internal HU on them", "sum", "DUP_INT_HU"),
        M("dup_extra", "Extra internal HU", "sum", "DUP_EXTRA_HU"), M("dup_open", "Open HU still in SAP (no PGI)", "sum", "DUP_OPEN_HU"),
        M("dup_open_qty", "Qty in open HU", "sum", "DUP_OPEN_QTY"), M("dup_qty", "HU qty (pcs)", "sum", "DUP_QTY"),
        M("dup_corr_done", "Correction done", "sum", "DUP_CORR_DONE"), M("dup_corr_pend", "Correction pending", "sum", "DUP_CORR_PEND"),
        M("dup_sto_open", "Done but STO still open", "sum", "DUP_STO_OPEN"), M("dup_del_hu", "Extra HU deleted", "sum", "DUP_DEL_HU"),
        M("dup_pend_row", "PENDING", "sum", "DUP_PEND_ROW"), M("dup_sto_row", "STO OPEN", "sum", "DUP_STO_ROW"),
        dict(REFRESHED_MEAS)]
CORE = ["hu", "bora", "bora_pct", "cartoon", "cartoon_pct", "qty", "pcs_hu"]


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None, typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p):
    ks = [("TTL HU created", "hu"), ("BORA HU", "bora"), ("BORA %", "bora_pct"), ("CARTOON HU", "cartoon"),
          ("CARTOON %", "cartoon_pct"), ("Qty packed (pcs)", "qty")]
    return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
            for i, (t, m) in enumerate(ks)]


SL = [{"dim": d} for d in ("year", "month", "day", "rdc", "hu_type", "pm_type", "to_store")]
SL_DUP = [{"dim": d} for d in ("year", "month", "day", "rdc", "dup_corr", "dup_reason", "dup_hu_pgi")]
CREATION = [{"dim": "row_src", "op": "in", "values": ["CREATION"]}]
DUPF = [{"dim": "row_src", "op": "in", "values": ["DUP"]}]
DM = ["dup_ext", "dup_int", "dup_extra", "dup_corr_done", "dup_corr_pend", "dup_sto_open", "dup_open", "dup_open_qty"]


# 30-11 user: correction pending in a different colour for focus. Pulse definition.colors -> KPI + table cells:
# good "down", at [0] -> 0 green, > 0 red; at [0, big] -> > 0 amber; good "up", at [0] -> done green.
RED, AMBER = {"good": "down", "at": [0]}, {"good": "down", "at": [0, 10 ** 12]}
DUP_COLORS = {"dup_corr_pend": RED, "dup_pend_row": RED, "dup_open": RED, "dup_open_qty": RED,
              "dup_sto_open": AMBER, "dup_sto_row": AMBER, "dup_corr_done": {"good": "up", "at": [0]}}


def dup_page():
    ks = [("Duplicate external HU", "dup_ext"), ("Extra internal HU", "dup_extra"), ("Correction done", "dup_corr_done"),
          ("Correction pending", "dup_corr_pend"), ("Done but STO still open", "dup_sto_open"), ("Open HU still in SAP", "dup_open")]
    v = [{"id": f"fk{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
         for i, (t, m) in enumerate(ks)]
    v += [T("fday", "Day wise duplicate HU (1 external HU -> 2+ internal HU)", ["day", "rdc"], DM, 0, 2, 12, 6, 400, ("day", "desc")),
          T("fcor", "Correction status (done = extra HU deleted in SAP; pending = 2+ internal HUs still on the label)",
            ["rdc", "dup_corr"], ["dup_ext", "dup_del_hu", "dup_open", "dup_open_qty"], 0, 8, 12, 4, 50, ("dup_ext", "desc")),
          T("frsn", "Reason wise", ["dup_reason", "dup_corr"], DM, 0, 12, 12, 4, 50, ("dup_ext", "desc")),
          T("fdet", "Duplicate HU detail (each internal HU of a duplicate external HU)",
            ["day", "rdc", "ext_hu", "int_hu", "dup_hu_plant", "dup_dlv_sto", "dup_to_plant", "dup_dlv_time", "dup_hu_pgi",
             "dup_corr", "dup_sto", "dup_reason", "dup_reason_detail"],
            ["dup_pend_row", "dup_sto_row", "dup_qty"], 0, 16, 12, 10, 5000, ("dup_pend_row", "desc"))]
    return v


def pages():
    p1 = kpis("a") + [
        T("aday", "Date wise HU created - BORA vs CARTOON", ["day"], CORE, 0, 2, 12, 7, 400, ("day", "desc")),
        T("ardc", "RDC wise", ["rdc", "rdc_nm"], CORE, 0, 9, 12, 3, 10, ("hu", "desc")),
        T("achart", "Date wise BORA / CARTOON HU", ["day"], ["bora", "cartoon"], 0, 12, 12, 6, 60,
          ("day", "asc"), "bar")]
    p2 = kpis("b") + [
        T("bdr", "Date x RDC wise", ["day", "rdc"], CORE, 0, 2, 12, 12, 2000, ("day", "desc"))]
    p3 = kpis("c") + [
        T("cmon", "Month x RDC wise", ["month", "rdc"], CORE, 0, 2, 12, 8, 500, ("month", "desc")),
        T("cyr", "Year x RDC wise", ["year", "rdc"], CORE, 0, 10, 12, 4, 50, ("year", "desc"))]
    p4 = kpis("d") + [
        T("dtyp", "HU type wise (against delivery / non-assigned)", ["rdc", "hu_type"], CORE, 0, 2, 12, 4, 20, ("hu", "desc")),
        T("dpm", "Date x RDC x packing material", ["day", "rdc", "hu_type", "pm"], ["hu", "qty", "pcs_hu"], 0, 6, 12, 10,
          5000, ("day", "desc"))]
    p5 = kpis("e") + [
        T("est", "To store wise (HU against delivery)", ["rdc", "to_store", "to_store_nm"], CORE, 0, 2, 12, 8,
          2000, ("hu", "desc")),
        T("estd", "Date x RDC x to store", ["day", "rdc", "to_store", "to_store_nm"], CORE, 0, 10, 12, 10, 5000, ("day", "desc"))]
    return [{"id": "p1", "name": "Summary (date wise)", "slicers": SL, "visuals": p1, "filters": CREATION},
            {"id": "p2", "name": "Date x RDC", "slicers": SL, "visuals": p2, "filters": CREATION},
            {"id": "p3", "name": "Month / year wise", "slicers": SL, "visuals": p3, "filters": CREATION},
            {"id": "p4", "name": "Packing material detail", "slicers": SL, "visuals": p4, "filters": CREATION},
            {"id": "p5", "name": "To store wise", "slicers": SL, "visuals": p5,
             "filters": CREATION + [{"dim": "hu_type", "op": "in", "values": ["AGAINST DELIVERY"]}]},
            {"id": "p6", "name": "Duplicate HU (day wise)", "slicers": SL_DUP, "visuals": dup_page(), "filters": DUPF}]


def folder_id():
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    for fo in tree.get("folders", []):
        if fo["name"] == FOLDER and fo.get("parent_id") == PARENT:
            return fo["id"], tree
    r = pulse.call("POST", "/api/v1/reports/folders", {"tree": TREE, "parent_id": PARENT, "name": FOLDER,
                                                         "description": NOTE[:500], "sort_order": 0, "audience_roles": []})
    print("folder", r)
    return r["data"]["id"], pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]


def main():
    ds = {"code": DS, "name": NAME, "description": NOTE[:500], "source_object": VIEW,
          "dimensions": DIMS, "measures": MEAS, "snapshot_dim": None, "scope_column": None, "status": "live",
          "audience_roles": [], "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))
    pg = pages()
    for p in pg:
        compact_page(p)
    rep = {"name": NAME, "category": "Warehouse", "visibility": "library", "status": "published", "dataset": DS,
           "audience_roles": [], "description": NOTE[:500], "definition": {"pages": pg, "colors": DUP_COLORS}}
    f = os.path.join(HERE, "pulse_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        print(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))
    else:
        r = pulse.call("POST", "/api/v1/bi/reports", rep)
        print(str(r)[:800])
        did = (r.get("data") or r)["id"]
        json.dump({"id": did}, open(f, "w"))
    body = {"code": CODE, "name": NAME, "description": NOTE[:500], "layer": "department", "owner_dept": "WAREHOUSE",
            "kind": "link", "url": f"{pulse.B}/reports/dynamic/{did}", "status": "live", "audience_roles": [],
            "tags": ["hu", "hu creation", "bora", "cartoon", "packing material", "rdc"]}
    print(pulse.call("POST", "/api/v1/admin/reports", body))
    fid, tree = folder_id()
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    if CODE not in have:
        print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": CODE}))
    bad = 0
    for p in pg:
        for v in p["visuals"]:
            q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 20),
                 "filters": p.get("filters", [])}
            if v.get("sort"):
                q["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
            bad += r.status_code != 200
            print(p["id"], v["id"], r.status_code, json.dumps(r.json()["data"]["rows"][:2], default=str)[:250] if r.ok else r.text[:300])
    print("dashboard", f"{pulse.B}/reports/dynamic/{did}", "BAD", bad)
    print("folder", f"{pulse.B}/reports?tree=dept%3AWAREHOUSE&folder={fid}")


if __name__ == "__main__":
    main()
