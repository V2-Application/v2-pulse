"""Register 'DO vs Scanning - picking dashboard - PTL' on V2Pulse (user 30-11-2026):
dept:WAREHOUSE folder a8a16253 (DO VS SCANNING). Dataset wm_ptl_wave_status over PULSE.V_WM_PTL_WAVE_STATUS
(setup_ptl_status.py, Snowflake only). Parameter filter PTL type = PTL-FRESH / PTL-GRT / PTL-BIN TO BIN.
Run with env PE / PP (Pulse login, never saved). Re-runnable."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER_ID = "a8a16253-cdf9-4c81-bb4b-481438b5e93b"
TREE = "dept:WAREHOUSE"
DS = "wm_ptl_wave_status"
CODE = "WM_PTL_WAVE_STATUS_DASHBOARD"
MASTER = "wm-ptl-wave-status"
MCODE = "WM_PTL_WAVE_STATUS_MASTER"
VIEW = "V2RETAIL.PULSE.V_WM_PTL_WAVE_STATUS"
NAME = "DO vs Scanning - picking dashboard - PTL"
NOTE = ("PTL picking status from Snowflake, refreshed 06:30 / 12:30. PTL-FRESH / PTL-GRT = SAP ZWM_WAVE_ZONE "
        "(ETYPE PTL / GRT, open waves; DONE = picked with TO or GRT bin-close DC_BINC). PTL-BIN TO BIN: DONE = picked "
        "ZGRT_BINPICK lines at the source bin; PENDING = LQUA storage type V06 stock (VERME) whose bin = picklist / TO "
        "no in ZGRT_BINPICK (shown as storage type V06, bin = picklist no). Location = bin prefix. Filter by wave "
        "year / month / date for recent work.")


def D(col, key, label, group, typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


DIMS = [D("PTL_TYPE", "ptl_type", "PTL type", "Parameter"), D("DC", "dc", "RDC", "Parameter"),
        D("STORAGE_TYPE_NM", "stype", "Storage type", "Parameter"), D("LOCATION", "loc", "Location", "Parameter"),
        D("ZONE", "zone", "Zone", "Parameter"), D("BIN_STATUS", "status", "Bin status", "Parameter"),
        D("BIN", "bin", "Bin", "Bin"), D("WAVE", "wave", "Wave / picklist no", "Wave"),
        D("WAVE_DAY", "wave_day", "Wave date", "Time"), D("WAVE_YEAR", "wave_year", "Wave year", "Time"), D("WAVE_MONTH", "wave_month", "Wave month", "Time")]
MEAS = [M("bgt", "Qty BGT", "sum", "QTY_BGT"), M("done", "Qty DONE", "sum", "QTY_DONE"),
        M("pend", "Qty PENDING", "sum", "QTY_PENDING"), M("sht", "Qty SHORT", "sum", "QTY_SHORT"),
        M("donep", "DONE %", "ratio", None, "pct", num="done", den="bgt"),
        M("pendp", "PENDING %", "ratio", None, "pct", num="pend", den="bgt"),
        M("bins", "Bins", "count_distinct", "BIN"), M("waves", "Waves / picklists", "count_distinct", "WAVE"),
        M("arts", "Article lines", "sum", "ARTICLES"),
        M("bins_done", "Bins DONE", "count_distinct", "BIN_DONE_KEY"), M("bins_pend", "Bins PENDING", "count_distinct", "BIN_PEND_KEY"),
        dict(REFRESHED_MEAS)]  # bins_* KPIs/cols added on the live dashboard by add_bin_counts.py (run after this)
CORE = ["bgt", "done", "pend", "sht", "donep", "pendp"]


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None, typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p):
    ks = [("Qty BGT", "bgt"), ("Qty DONE", "done"), ("Qty PENDING", "pend"), ("DONE %", "donep"), ("Qty SHORT", "sht")]
    return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
            for i, (t, m) in enumerate(ks)]


SL = [{"dim": d} for d in ("ptl_type", "dc", "stype", "loc", "zone", "status", "wave_year", "wave_month", "wave_day")]


def pages():
    p1 = kpis("a") + [
        T("atype", "PTL type x storage type wise", ["ptl_type", "dc", "stype"], CORE + ["bins", "waves"], 0, 2, 12, 4, 50,
          ("ptl_type", "asc")),
        T("aloc", "Location wise (pending first)", ["ptl_type", "dc", "stype", "loc"], CORE + ["bins"], 0, 6, 7, 8, 1000,
          ("pend", "desc")),
        T("azone", "Zone wise", ["ptl_type", "dc", "zone"], CORE, 7, 6, 5, 8, 200, ("pend", "desc")),
        T("aday", "Wave date wise", ["wave_day", "ptl_type", "dc"], CORE + ["waves"], 0, 14, 12, 5, 500,
          ("wave_day", "desc"))]
    p2 = kpis("b") + [
        T("bloc", "Storage type x location x zone wise", ["ptl_type", "dc", "stype", "loc", "zone"], CORE + ["bins"],
          0, 2, 12, 12, 5000, ("pend", "desc"))]
    p3 = kpis("c") + [
        T("cbin", "Bin wise pending vs done (full list: master Export)",
          ["ptl_type", "dc", "stype", "loc", "zone", "bin", "status"], ["bgt", "done", "pend", "sht", "waves", "arts"],
          0, 2, 12, 14, 5000, ("pend", "desc"))]
    p4 = kpis("d") + [
        T("dwave", "Wave / picklist wise", ["wave_day", "wave", "ptl_type", "dc", "zone"], CORE + ["bins"], 0, 2, 12, 12, 5000,
          ("pend", "desc"))]
    return [{"id": "p1", "name": "Storage type summary", "slicers": SL, "visuals": p1},
            {"id": "p2", "name": "Location wise", "slicers": SL, "visuals": p2},
            {"id": "p3", "name": "Bin wise", "slicers": SL, "visuals": p3},
            {"id": "p4", "name": "Wave / picklist wise", "slicers": SL, "visuals": p4}]


def master():
    body = {"code": MASTER, "name": "PTL picking status (bin detail)", "description": NOTE[:500], "source_object": VIEW,
            "status": "live", "audience_roles": [], "default_sort": None, "owner_dept": "WAREHOUSE"}
    r = pulse.s.post(pulse.B + "/api/v1/admin/masters", json=body)
    print("master", r.status_code, r.text[:200])
    print("profile", pulse.call("POST", f"/api/v1/admin/masters/{MASTER}/profile", {}))


def main():
    ds = {"code": DS, "name": NAME, "description": NOTE[:500], "source_object": VIEW,
          "dimensions": DIMS, "measures": MEAS, "snapshot_dim": None, "scope_column": None, "status": "live",
          "audience_roles": [], "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))
    pg = pages()
    for p in pg:
        compact_page(p)
    rep = {"name": NAME, "category": "Warehouse", "visibility": "library", "status": "published", "dataset": DS,
           "audience_roles": [], "description": NOTE[:500], "definition": {"pages": pg}}
    f = os.path.join(HERE, "pulse_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        print(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))
    else:
        r = pulse.call("POST", "/api/v1/bi/reports", rep)
        print(str(r)[:1500])
        did = (r.get("data") or r)["id"]
        json.dump({"id": did}, open(f, "w"))
    print(pulse.call("POST", "/api/v1/admin/reports", {
        "code": CODE, "name": NAME, "description": NOTE[:500], "layer": "department", "owner_dept": "WAREHOUSE",
        "kind": "link", "url": f"{pulse.B}/reports/dynamic/{did}", "status": "live", "audience_roles": [],
        "tags": ["ptl", "picking", "do vs scanning", "grt", "fresh", "bin to bin", "storage type"]}))
    master()
    print(pulse.call("POST", "/api/v1/admin/reports", {
        "code": MCODE, "name": "PTL picking status - full download (master)",
        "description": "All bin-level PTL status rows, Export button = full CSV", "layer": "department",
        "owner_dept": "WAREHOUSE", "kind": "link", "url": f"{pulse.B}/masters/view/{MASTER}", "status": "live",
        "audience_roles": [], "tags": ["ptl", "download"]}))
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == FOLDER_ID}
    for c in (CODE, MCODE):
        if c not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": c}))
    bad = 0
    for p in pg:
        for v in p["visuals"]:
            q = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": min(v.get("limit", 100), 20),
                 "filters": p.get("filters", [])}
            if v.get("sort"):
                q["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q)
            bad += r.status_code != 200
            print(p["id"], v["id"], r.status_code,
                  json.dumps(r.json()["data"]["rows"][:2], default=str)[:250] if r.ok else r.text[:300])
    vals = pulse.s.get(pulse.B + f"/api/v1/bi/datasets/{DS}/values?dim=ptl_type")
    print("ptl_type values", vals.status_code, vals.text[:300])
    print("dashboard", f"{pulse.B}/reports/dynamic/{did}", "BAD", bad)


if __name__ == "__main__":
    main()
