"""DO PEND RPT on V2Pulse (WAREHOUSE > DO PEND RPT folder a5c75852), 11-Nov-2026, like DO VS SCANNING.

DO pending (user): DOs where no scan has started yet + DOs partially picked and not closed in SAP.
Source PULSE.V_WM_DO_PEND_LINES (= PULSE.DO_PEND_LINES, task PULSE.TASK_REFRESH_DO_PEND 06:55/08:55/13:55/17:55/21:55 IST).
Creates / updates: dataset wm_do_pend, dashboard 'DO PENDING - dashboard', 'DO PENDING - DH24', 'DO PENDING - DW01',
master wm-do-pend-lines (full export) and the folder links. Re-runnable (ids kept in pulse_ids.json). Env PE / PP.
"""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

S, B = pulse.s, pulse.B
HERE = os.path.dirname(os.path.abspath(__file__))
IDS = os.path.join(HERE, "pulse_ids.json")
FOLDER, TREE = "a5c75852-0cb9-45de-920b-e214c14ef2d9", "dept:WAREHOUSE"
DS, VIEW = "wm_do_pend", "V2RETAIL.PULSE.V_WM_DO_PEND_LINES"
MASTER = "wm-do-pend-lines"
ROLES = ["EXEC", "MIS_CENTRAL", "PLATFORM", "DEPT_MIS_OWNER", "HO_STAFF"]
DESC = ("DH24 / DW01 DOs pending: PICKING NOT STARTED (no picker scan yet, SAP shows DO pending) + PARTIALLY PICKED - DO OPEN "
        "(some scans, SAP still shows the DO pending, short qty not yet moved to V11). Pending qty = DO qty not picked. "
        "Ageing from DO date. Refresh 06:55, 08:55, 13:55, 17:55, 21:55 IST after DO vs Scanning.")


def D(col, key, label, typ="text", group="DO pending"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


DIMS = [D("DC", "dc", "DC"), D("PEND_TYPE", "pend_type", "Pending type"), D("DO_NO", "do_no", "DO no"),
        D("DO_DATE", "do_date", "DO date", "date", "Time"), D("DO_MONTH", "do_month", "DO month", group="Time"),
        D("AGEING", "ageing", "Ageing (DO date)"), D("SITE", "site", "Site"), D("STORE_STATUS", "store_status", "Store status (ACT / UPC)"), D("STORE", "store", "Store"),
        D("STO_NO", "sto_no", "STO no"), D("PICKER", "picker", "Picker"), D("ART", "article", "Article"),
        D("SEG", "seg", "Segment"), D("DIV", "div", "Division"), D("MC_DESC", "mc", "MC"), D("SECTION", "section", "Section", group="Location"),
        D("FLOOR", "floor", "Floor", group="Location"), D("SECTION_FLOOR", "section_floor", "Section + floor", group="Location"),
        D("BIN", "bin", "Bin", group="Location"), D("CRATE_NO", "crate", "Crate", group="Location"),
        D("MSA_HU_TYPE", "hu_type", "MSA HU type", group="Location"), D("LINE_KEY", "line_key", "Line"),
        D("LAST_REFRESHED", "last_refreshed", "Last refreshed")]
MEAS = [M("pend_dos", "Pending DOs", "count_distinct", "PEND_DO"),
        M("notstart_dos", "DOs - picking not started", "count_distinct", "NOTSTART_DO"),
        M("partial_dos", "DOs - partially picked, DO open", "count_distinct", "PARTIAL_DO"),
        M("lines", "Lines", "count", "DO_NO"),
        M("do_qty", "DO qty", "sum", "DO_QTY"), M("scan_qty", "Scanned qty", "sum", "SCAN_QTY"),
        M("pend_qty", "Pending qty", "sum", "PEND_QTY"),
        M("notstart_qty", "Pending qty - not started", "sum", "NOTSTART_QTY"),
        M("partial_qty", "Pending qty - partial DOs", "sum", "PARTIAL_PEND_QTY"),
        {"key": "pend_pct", "label": "Pending %", "agg": "ratio", "col": None, "num": "pend_qty", "den": "do_qty", "format": "pct"},
        M("max_age", "Max age (days)", "max", "AGE_DAYS"), M("stores", "Stores", "count_distinct", "SITE"),
        M("arts", "Articles", "count_distinct", "ART"), M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED")]
STD = ["pend_dos", "notstart_dos", "partial_dos", "lines", "do_qty", "scan_qty", "pend_qty", "notstart_qty", "partial_qty", "pend_pct"]


def ids():
    return json.load(open(IDS)) if os.path.exists(IDS) else {}


def save_ids(d):
    json.dump(d, open(IDS, "w"), indent=1)


def dataset():
    body = {"code": DS, "name": "DO pending (DH24 / DW01)", "description": DESC, "source_object": VIEW,
            "dimensions": DIMS, "measures": MEAS, "snapshot_dim": None, "scope_column": None,
            "refresh_note": "06:55, 08:55, 13:55, 17:55, 21:55 IST (after DO vs Scanning refresh).",
            "status": "live", "audience_roles": ROLES, "cache_seconds": 900}
    r = S.put(B + f"/api/v1/admin/bi/datasets/{DS}", json=body)
    print("dataset", r.status_code, r.text[:200])
    r.raise_for_status()


def K(vid, x, title, m, w=2):
    return {"id": vid, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": 3}


def LR(vid, x):
    return {"id": vid, "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"],
            "x": x, "y": 0, "w": 2, "h": 3, "totals": False, "limit": 1}


def T(vid, title, dims, meas, y, h=8, sort=None, limit=5000, w=12, x=0):
    v = {"id": vid, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p):
    return [K(p + "k1", 0, "Pending DOs", "pend_dos"), K(p + "k2", 2, "DOs - picking not started", "notstart_dos"),
            K(p + "k3", 4, "DOs - partially picked, DO open", "partial_dos"), K(p + "k4", 6, "Pending qty", "pend_qty"),
            K(p + "k5", 8, "Max age (days)", "max_age"), LR(p + "lr", 10)]


SL = [{"dim": d} for d in ("dc", "pend_type", "ageing", "do_month", "seg", "div", "store_status", "store")]


def summary_dash():
    pages = [
        {"id": "s1", "name": "Summary", "slicers": SL, "visuals": kpis("s1") + [
            {"id": "s1c1", "type": "donut", "title": "Pending qty by type (click to filter)", "dims": ["pend_type"], "measures": ["pend_qty"],
             "x": 0, "y": 3, "w": 4, "h": 6},
            {"id": "s1c2", "type": "column", "title": "Pending DOs by ageing", "dims": ["ageing"], "measures": ["notstart_dos", "partial_dos"],
             "x": 4, "y": 3, "w": 8, "h": 6},
            T("s1t1", "DC x pending type", ["dc", "pend_type"], STD + ["max_age", "stores"], 9, 5, ("dc", "asc"), 50),
            T("s1t2", "DC x ageing", ["dc", "ageing"], STD, 14, 7, ("ageing", "asc"), 100),
            T("s1t3", "DO date wise", ["do_date"], STD, 21, 8, ("do_date", "desc"), 500)]},
        {"id": "s2", "name": "Store wise", "slicers": SL, "visuals": kpis("s2") + [
            T("s2t1", "Store wise", ["dc", "store_status", "store"], STD + ["max_age"], 3, 14, ("pend_qty", "desc"), 2000)]},
        {"id": "s3", "name": "SEG / DIV wise", "slicers": SL, "visuals": kpis("s3") + [
            T("s3t0", "SEG wise", ["dc", "seg"], STD + ["arts"], 3, 5, ("pend_qty", "desc"), 100),
            T("s3t1", "SEG + DIV wise", ["dc", "seg", "div"], STD + ["arts"], 8, 7, ("pend_qty", "desc"), 500),
            T("s3t2", "MC wise", ["dc", "seg", "div", "mc"], STD + ["arts"], 15, 9, ("pend_qty", "desc"), 3000)]},
        {"id": "s4", "name": "Section & floor", "slicers": SL + [{"dim": "section"}, {"dim": "floor"}], "visuals": kpis("s4") + [
            T("s4t1", "Floor wise", ["dc", "floor"], STD, 3, 6, ("dc", "asc"), 200),
            T("s4t2", "Section + floor wise", ["dc", "section_floor"], STD, 9, 8, ("pend_qty", "desc"), 1000),
            {"id": "s4m1", "type": "matrix", "title": "Section x floor (pending qty)", "dims": ["section", "floor"], "measures": ["pend_qty"],
             "x": 0, "y": 17, "w": 12, "h": 7}]},
        {"id": "s5", "name": "DO wise", "slicers": SL + [{"dim": "do_no"}, {"dim": "picker"}], "visuals": kpis("s5") + [
            T("s5t1", "DO wise (export from the table menu)", ["dc", "do_no", "do_date", "ageing", "pend_type", "store", "picker"],
              ["lines", "do_qty", "scan_qty", "pend_qty", "pend_pct", "max_age"], 3, 15, ("max_age", "desc"))]},
    ]
    return "DO PENDING - dashboard", pages


def dc_dash(dc):
    f = [{"dim": "dc", "op": "in", "values": [dc]}]
    sl = [{"dim": d} for d in ("pend_type", "ageing", "do_month", "seg", "div", "store_status", "store", "section_floor", "hu_type", "do_no")]
    p = dc.lower()
    pages = [
        {"id": p + "a", "name": f"PENDING {dc} - lines", "filters": f, "slicers": sl, "visuals": kpis(p + "a") + [
            T(p + "at1", f"DO pending {dc} - DO x article x bin (top 5000 by age; full list: master 'DO PENDING - line detail')",
              ["do_no", "do_date", "pend_type", "store", "article", "seg", "div", "bin", "picker"],
              ["do_qty", "scan_qty", "pend_qty", "max_age"], 3, 16, ("max_age", "desc"))]},
        {"id": p + "b", "name": "SEG / DIV WISE", "filters": f, "slicers": sl, "visuals": kpis(p + "b") + [
            T(p + "bt1", "SEG + DIV wise", ["seg", "div"], STD + ["arts"], 3, 12, ("seg", "asc"), 200)]},
        {"id": p + "c", "name": "DO DATE WISE", "filters": f, "slicers": sl, "visuals": kpis(p + "c") + [
            T(p + "ct1", "DO date wise", ["do_date", "ageing"], STD, 3, 12, ("do_date", "desc"), 500)]},
        {"id": p + "d", "name": "STORE WISE", "filters": f, "slicers": sl, "visuals": kpis(p + "d") + [
            T(p + "dt1", "Store wise", ["store_status", "store"], STD + ["max_age"], 3, 12, ("pend_qty", "desc"), 2000)]},
        {"id": p + "e", "name": "SECTION FLOOR WISE", "filters": f, "slicers": sl, "visuals": kpis(p + "e") + [
            T(p + "et1", "Section + floor wise", ["section_floor"], STD, 3, 12, ("pend_qty", "desc"), 500)]},
    ]
    return f"DO PENDING - {dc}", pages


def upsert_dash(key, name, pages, known):
    body = {"name": name, "category": "SCM", "visibility": "library", "status": "published", "dataset": DS,
            "audience_roles": [], "description": DESC[:480], "definition": {"pages": pages}}
    if known.get(key):
        r = S.put(B + f"/api/v1/bi/reports/{known[key]}", json=body)
    else:
        r = S.post(B + "/api/v1/bi/reports", json=body)
    print(name, r.status_code, r.text[:200])
    r.raise_for_status()
    if not known.get(key):
        d = r.json().get("data", r.json())
        known[key] = d.get("id") or d.get("report_id")
    return known[key]


def master(known):
    have = [m for m in S.get(B + "/api/v1/admin/masters").json()["data"] if m["code"] == MASTER]
    body = {"code": MASTER, "name": "DO PENDING - line detail (DH24 / DW01, full export)", "description": DESC,
            "source_object": VIEW, "default_sort": None, "status": "live", "audience_roles": ROLES, "owner_dept": "WAREHOUSE"}
    if have:
        print("master exists")
    else:
        r = S.post(B + "/api/v1/admin/masters", json=body)
        print("master", r.status_code, r.text[:200])
        r.raise_for_status()
    r = S.post(B + f"/api/v1/admin/masters/{MASTER}/profile")
    print("profile", r.status_code, r.text[:120])


def folder_links(known):
    tree = S.get(B + "/api/v1/reports/tree", params={"tree": TREE}).json()["data"]
    have = {i.get("title") for i in tree["items"] if i.get("folder_id") == FOLDER}
    links = [("DO PENDING - dashboard", f"https://v2pulse.v2retail.com/reports/dynamic/{known['summary']}", 10),
             ("DO PENDING - DH24", f"https://v2pulse.v2retail.com/reports/dynamic/{known['DH24']}", 20),
             ("DO PENDING - DW01", f"https://v2pulse.v2retail.com/reports/dynamic/{known['DW01']}", 30),
             ("DO PENDING - line detail (full export)", f"https://v2pulse.v2retail.com/masters/view/{MASTER}", 40)]
    for title, url, so in links:
        if title in have:
            print("link exists", title)
            continue
        r = S.post(B + f"/api/v1/reports/folders/{FOLDER}/items", json={"kind": "link", "title": title, "url": url, "sort_order": so})
        print("link", title, r.status_code, r.text[:150])
        r.raise_for_status()


def test(known):
    ok = bad = 0
    for k in ("summary", "DH24", "DW01"):
        rep = S.get(B + f"/api/v1/bi/reports/{known[k]}").json()["data"]
        for p in rep["definition"]["pages"]:
            for v in p["visuals"]:
                body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": 5, "filters": p.get("filters") or []}
                q = S.post(B + "/api/v1/bi/query", json=body, timeout=180)
                ok += q.ok
                bad += not q.ok
                if not q.ok:
                    print(k, p["id"], v["id"], q.status_code, q.text[:200])
    print("visuals ok", ok, "fail", bad)
    q = S.post(B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["dc", "pend_type"], "measures": ["pend_dos", "pend_qty", "max_age", "refreshed_at"]})
    print(q.text[-700:])


if __name__ == "__main__":
    known = ids()
    dataset()
    n, p = summary_dash()
    upsert_dash("summary", n, p, known)
    for dc in ("DH24", "DW01"):
        n, p = dc_dash(dc)
        upsert_dash(dc, n, p, known)
    save_ids(known)
    master(known)
    folder_links(known)
    save_ids(known)
    test(known)
    print(known)
