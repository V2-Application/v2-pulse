"""Register PUT01 CRATE SCANNING (user 20-11-2026) - same folder as MANPOWER PRODUCTIVITY SUMMARY.
Register MANPOWER PRODUCTIVITY SUMMARY on V2Pulse (user 20-11-2026): dept:WAREHOUSE > REPORTS > CENTRAL REPORTS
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
DS = "wm_put01_crate_scan"
CODE = "WM_PUT01_CRATE_SCAN_DASHBOARD"
NAME = "PUT01 CRATE SCANNING - HHT ID WISE"
NOTE = ("PUT01 (ZWM_PUT01) crate scanning at DH24 (FRK) / DW01 (KOL) by HHT login per day, last 35 days, from SAP "
        "ZWM_ITEM_PUTWAY (refreshed daily 06:40). Crates = distinct crates scanned, Qty = pcs. HHT login = emp code "
        "(name from the manpower card master) or an HHT number that SAP does not map to a person.")


def D(col, key, label, group):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


DIMS = [D("SCAN_MONTH", "month", "Month", "Date"), D("SCAN_DAY", "day", "Scan date", "Date"), D("RDC", "rdc", "RDC", "RDC"),
        D("HHT_ID", "hht_id", "HHT ID", "Scanner"), D("EMP_NAME", "emp_name", "Emp name", "Scanner"),
        D("SCANNER", "scanner", "Scanner (ID - name)", "Scanner"), D("DESIG", "desig", "Designation", "Scanner"),
        D("DEPT", "dept", "Department", "Scanner"), D("NAME_MAPPED", "mapped", "Name mapped", "Scanner"), D("PO", "po", "PO", "PO")]
MEAS = [M("ids", "HHT IDs scanning (ID x day)", "count_distinct", "ID_DAY_KEY"), M("crates", "Crates scanned", "count_distinct", "CRATE_KEY"),
        M("qty", "Qty scanned (pcs)", "sum", "QTY"), M("pos", "POs", "count_distinct", "PO_KEY"), M("lines", "Scan lines", "count", "CRATE"),
        M("cpi", "Crates per ID per day", "ratio", None, "num", num="crates", den="ids"),
        M("qpi", "Qty per ID per day", "ratio", None, "num", num="qty", den="ids"),
        dict(REFRESHED_MEAS)]
CORE = ["ids", "crates", "qty", "pos", "cpi", "qpi"]


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None, typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p):
    ks = [("HHT IDs scanning", "ids"), ("Crates scanned", "crates"), ("Qty scanned (pcs)", "qty"), ("POs", "pos"),
          ("Crates / ID / day", "cpi")]
    return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
            for i, (t, m) in enumerate(ks)]


SL = [{"dim": d} for d in ("month", "day", "rdc", "hht_id", "emp_name", "mapped", "dept", "po")]


def pages():
    p1 = kpis("a") + [
        T("aday", "Day wise - RDC wise", ["day", "rdc"], CORE, 0, 2, 12, 8, 100, ("day", "desc")),
        T("ardc", "RDC wise", ["rdc"], CORE, 0, 10, 12, 4, 10)]
    p2 = kpis("b") + [
        T("bid", "HHT ID wise (pick a date above for one day)", ["rdc", "hht_id", "emp_name", "desig", "dept"],
          ["crates", "qty", "pos", "lines", "ids", "cpi"], 0, 2, 12, 14, 1000, ("crates", "desc"))]
    p3 = kpis("c") + [
        T("cidd", "HHT ID x day", ["day", "rdc", "hht_id", "emp_name"], ["crates", "qty", "pos", "lines"],
          0, 2, 12, 14, 5000, ("crates", "desc")),
        ]
    return [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
            {"id": "p2", "name": "HHT ID wise", "slicers": SL, "visuals": p2},
            {"id": "p3", "name": "HHT ID x day", "slicers": SL, "visuals": p3}]


def main():
    ds = {"code": DS, "name": NAME, "description": NOTE[:500], "source_object": "V2RETAIL.PULSE.V_WM_PUT01_CRATE_SCAN",
          "dimensions": DIMS, "measures": MEAS, "snapshot_dim": None, "scope_column": None, "status": "live",
          "audience_roles": [], "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))
    pg = pages()
    for p in pg:
        compact_page(p)
    rep = {"name": NAME, "category": "Warehouse", "visibility": "library", "status": "published", "dataset": DS,
           "audience_roles": [], "description": NOTE, "definition": {"pages": pg}}
    f = os.path.join(HERE, "pulse_put01_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        print(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))
    else:
        r = pulse.call("POST", "/api/v1/bi/reports", rep)
        did = (r.get("data") or r)["id"]
        json.dump({"id": did}, open(f, "w"))
    body = {"code": CODE, "name": NAME, "description": NOTE[:500], "layer": "department", "owner_dept": "WAREHOUSE",
            "kind": "link", "url": f"{pulse.B}/reports/dynamic/{did}", "status": "live", "audience_roles": [],
            "tags": ["put01", "crate", "scanning", "hht", "productivity", "grc"]}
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
