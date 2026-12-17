"""Register MANPOWER PRODUCTIVITY SUMMARY on V2Pulse (user 20-11-2026): dept:WAREHOUSE > REPORTS > CENTRAL REPORTS
(folder d0fbc69d). Dataset wm_manpower_prod over PULSE.V_WM_MANPOWER_PROD (load_manpower_prod.py).
Process wise / sub process wise / employee wise (emp code, name, department, sub department) done qty vs benchmark per day.
Run with env PE / PP (Pulse login, never saved). Re-runnable."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER_ID = "d0fbc69d-c6cd-4090-b358-ab3f489bedaa"
DS = "wm_manpower_prod"
CODE = "WM_MANPOWER_PROD_DASHBOARD"
NAME = "MANPOWER PRODUCTIVITY SUMMARY"
NOTE = ("Central DC manpower productivity per day from the daily CENTRAL PROCESS WISE-MANPOWER Excel. "
        "Benchmark = qty per 8 h day for the sub process (BECHMARK sheet); BGT qty = benchmark x hours worked / 8; "
        "Done qty = TD done (scanning / barcoding / sorting ...). Productivity % = done / BGT qty, only rows with a benchmark "
        "(TL / management / support rows have none).")


def D(col, key, label, group):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


DIMS = [D("WORK_MONTH", "month", "Month", "Date"), D("WORK_DAY", "day", "Date", "Date"),
        D("DEPARTMENT", "dept", "Department", "Org"), D("SUB_DEPARTMENT", "sub_dept", "Sub department", "Org"),
        D("GOODS_DIV", "goods_div", "Goods div", "Org"), D("PROCESS", "process", "Process", "Process"),
        D("SUB_PROCESS", "sub_process", "Sub process", "Process"), D("EMP_CODE", "emp_code", "Emp code", "Employee"),
        D("EMP_NAME", "emp_name", "Emp name", "Employee"), D("EMP", "emp", "Employee (code - name)", "Employee"),
        D("DESIG", "desig", "Designation", "Employee"), D("EMP_TYPE", "emp_type", "Employee type", "Employee"),
        D("OLD_NEW", "old_new", "Old / new emp", "Employee"), D("REPORTING_PERSON", "rep_person", "Reporting person", "Employee"),
        D("SHIFT", "shift", "Shift", "Employee"), D("PROD_BAND", "band", "Productivity band", "Productivity"),
        D("HAS_BENCHMARK", "has_bm", "Has benchmark", "Productivity"), D("REMARKS", "remarks", "Remarks", "Employee")]
MEAS = [M("mandays", "Manpower (emp x day)", "count_distinct", "MP_KEY"), M("emps", "Employees", "count_distinct", "EMP_CODE"),
        M("bm_mp", "Manpower with benchmark", "count_distinct", "BM_KEY"),
        M("below", "Below benchmark (emp x day)", "count_distinct", "BELOW_KEY"),
        M("hrs", "Hours worked", "sum", "WORK_HRS"), M("bm", "Benchmark (qty / 8 h)", "max", "BENCHMARK"),
        M("bgt", "BGT qty (benchmark x hrs / 8)", "sum", "BGT_QTY_BM"), M("done", "Done qty", "sum", "DONE_QTY_BM"),
        M("done_all", "Done qty (all rows)", "sum", "TD_DONE_QTY"), M("gap", "Done - BGT qty", "sum", "GAP_QTY"),
        M("prod", "Productivity % (done / BGT)", "ratio", None, "pct", num="done", den="bgt"),
        M("hrs_pp", "Avg hours / person", "ratio", None, "num", num="hrs", den="mandays"),
        dict(REFRESHED_MEAS)]
CORE = ["mandays", "bm_mp", "hrs", "bgt", "done", "gap", "prod", "below"]


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None, typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p):
    ks = [("Manpower", "mandays"), ("With benchmark", "bm_mp"), ("BGT qty", "bgt"), ("Done qty", "done"),
          ("Productivity %", "prod"), ("Below benchmark", "below")]
    return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
            for i, (t, m) in enumerate(ks)]


SL = [{"dim": d} for d in ("month", "day", "dept", "sub_dept", "process", "sub_process", "desig", "emp_type", "band", "emp")]


def pages():
    p1 = kpis("a") + [
        T("aproc", "Process wise", ["dept", "process"], CORE, 0, 2, 8, 7, 200, ("bgt", "desc")),
        T("aband", "Productivity band (manpower)", ["band"], ["mandays"], 8, 2, 4, 7, 10, None, "donut"),
        T("asub", "Sub process wise (benchmark per 8 h day)", ["dept", "process", "sub_process"], ["bm"] + CORE,
          0, 9, 12, 10, 1000, ("bgt", "desc")),
        T("aday", "Day wise", ["day"], CORE, 0, 19, 12, 5, 62, ("day", "desc"))]
    p2 = kpis("b") + [
        T("bemp", "Employee wise - done vs benchmark per day",
          ["day", "emp_code", "emp_name", "desig", "dept", "sub_dept", "process", "sub_process"],
          ["hrs", "bm", "bgt", "done", "gap", "prod"], 0, 2, 12, 16, 5000, ("prod", "asc"))]
    p3 = kpis("c") + [
        T("cdept", "Department wise", ["dept"], CORE, 0, 2, 12, 5, 50, ("bgt", "desc")),
        T("csub", "Department > sub department wise", ["dept", "sub_dept"], CORE, 0, 7, 12, 7, 200, ("bgt", "desc")),
        T("cdesig", "Designation wise", ["desig"], CORE, 0, 14, 12, 5, 50, ("mandays", "desc"))]
    return [{"id": "p1", "name": "Process / sub process", "slicers": SL, "visuals": p1},
            {"id": "p2", "name": "Employee wise", "slicers": SL, "visuals": p2},
            {"id": "p3", "name": "Department wise", "slicers": SL, "visuals": p3}]


def main():
    ds = {"code": DS, "name": NAME, "description": NOTE[:500], "source_object": "V2RETAIL.PULSE.V_WM_MANPOWER_PROD",
          "dimensions": DIMS, "measures": MEAS, "snapshot_dim": None, "scope_column": None, "status": "live",
          "audience_roles": [], "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))
    pg = pages()
    for p in pg:
        compact_page(p)
    rep = {"name": NAME, "category": "Warehouse", "visibility": "library", "status": "published", "dataset": DS,
           "audience_roles": [], "description": NOTE, "definition": {"pages": pg}}
    f = os.path.join(HERE, "pulse_manpower_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        print(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))
    else:
        r = pulse.call("POST", "/api/v1/bi/reports", rep)
        did = (r.get("data") or r)["id"]
        json.dump({"id": did}, open(f, "w"))
    body = {"code": CODE, "name": NAME, "description": NOTE[:500], "layer": "department", "owner_dept": "WAREHOUSE",
            "kind": "link", "url": f"{pulse.B}/reports/dynamic/{did}", "status": "live", "audience_roles": [],
            "tags": ["manpower", "productivity", "benchmark", "dc", "process"]}
    print(pulse.call("POST", "/api/v1/admin/reports", body))
    tree = pulse.call("GET", "/api/v1/reports/tree?tree=dept:WAREHOUSE")["data"]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == FOLDER_ID}
    if CODE not in have:
        print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": CODE}))
    bad = 0
    for p in pg:
        for v in p["visuals"]:
            q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 20)}
            if v.get("sort"):
                q["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
            bad += r.status_code != 200
            print(p["id"], v["id"], r.status_code, json.dumps(r.json()["data"]["rows"][:3], default=str)[:300] if r.ok else r.text[:300])
    print("dashboard", f"{pulse.B}/reports/dynamic/{did}", "BAD", bad)


if __name__ == "__main__":
    main()
