"""Register PTL-REP on V2Pulse (user 23-11-2026): dept:WAREHOUSE folder e097b223 (PTL-REP).
Dataset wm_ptl_rep over PULSE.V_WM_PTL_REP (build_ptl_rep.py), dashboard + master wm-ptl-rep (full export).
Run with env PE / PP (Pulse login, never saved). Re-runnable."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER_ID = "e097b223-f961-4c07-b536-d869bc11247e"
TREE = "dept:WAREHOUSE"
DS = "wm_ptl_rep"
CODE = "WM_PTL_REP_DASHBOARD"
MASTER = "wm-ptl-rep"
VIEW = "V2RETAIL.PULSE.V_WM_PTL_REP"
NAME = "PTL-REP - PICKER-PICKLIST-ZONE-ART WISE BGT VS ACT PICKING"
NOTE = ("DH24 PTL 4.0 picking (SAP ZWM_WAVE_ZONE, ETYPE PTL): BGT = units on the picklist (wave), ACT = units picked "
        "into an empty V09 crate with a pick TO; SHORT = short-closed / short; PENDING = not picked yet. BIN / MSA crate "
        "ACT = the planned bin / MSA crate of units actually picked (the HHT validates the scan against the plan; SAP "
        "keeps no separate scanned value). HHT ID = numeric HHT login (no name master); PICKER CD = DC emp-code login. "
        "Live SAP merged twice a day (14:00, 23:00); waves older than Nov-2026 come from a mid-shift Snowflake snapshot (ACT under-reported).")


def D(col, key, label, group):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


DIMS = [D("PICKLIST_MONTH", "month", "Picklist month", "Date"), D("PICKLIST_DAY", "day", "Picklist date", "Date"),
        D("DC", "dc", "RDC", "Date"),
        D("HHT_ID", "hht_id", "HHT ID", "Picker"), D("PICKER_CD", "picker_cd", "Picker code", "Picker"),
        D("PICKER_NAME", "picker_name", "Picker name", "Picker"), D("PICKER", "picker", "Picker (code - name)", "Picker"),
        D("PICKLIST_NO", "picklist", "Picklist no", "Picklist"), D("ZONE", "zone", "Zone", "Picklist"),
        D("ZONE_NM", "zone_nm", "Zone name", "Picklist"),
        D("HUB_CD", "hub", "Hub code", "Hub"), D("HUB_NM", "hub_nm", "Hub name", "Hub"),
        D("EMPTY_CRT_NO_V09", "empty_crt", "Empty crate no (V09)", "Crate"),
        D("BIN_NO_BGT", "bin_bgt", "Bin no BGT", "Bin"), D("BIN_NO_ACT", "bin_act", "Bin no ACT", "Bin"),
        D("MSA_CRT_NO_BGT", "msa_bgt", "MSA crate no BGT", "Crate"), D("MSA_CRT_NO_ACT", "msa_act", "MSA crate no ACT", "Crate"),
        D("ART_NO", "art", "Article no", "Article"), D("PICK_STATUS", "status", "Pick status", "Status")]
MEAS = [M("bgt", "Qty BGT", "sum", "QTY_BGT"), M("act", "Qty ACT", "sum", "QTY_ACT"),
        M("sht", "Qty short", "sum", "QTY_SHORT"), M("pend", "Qty pending", "sum", "QTY_PENDING"),
        M("diff", "Diff (BGT - ACT)", "sum", "QTY_DIFF"),
        M("ach", "ACH % (ACT / BGT)", "ratio", None, "pct", num="act", den="bgt"),
        M("pickers", "Pickers", "count_distinct", "PICKER_KEY"), M("waves", "Picklists", "count_distinct", "PICKLIST_NO"),
        M("arts", "Articles", "count_distinct", "ART_NO"), M("bins", "Bins", "count_distinct", "BIN_NO_BGT"),
        M("crates", "Empty crates used", "count_distinct", "EMPTY_CRT_NO_V09"),
        dict(REFRESHED_MEAS)]
CORE = ["bgt", "act", "sht", "pend", "diff", "ach"]


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None, typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p):
    ks = [("Qty BGT", "bgt"), ("Qty ACT", "act"), ("ACH %", "ach"), ("Qty short", "sht"), ("Qty pending", "pend")]
    return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
            for i, (t, m) in enumerate(ks)]


SL = [{"dim": d} for d in ("day", "dc", "picker", "hht_id", "picklist", "zone", "hub", "status")]
DETAIL = ["hht_id", "picker_cd", "picker_name", "day", "picklist", "zone", "hub", "hub_nm", "empty_crt",
          "bin_bgt", "bin_act", "msa_bgt", "msa_act", "art"]


def pages():
    p1 = kpis("a") + [
        T("aday", "Picklist date wise", ["day"], CORE + ["pickers", "waves"], 0, 2, 12, 5, 100, ("day", "desc")),
        T("azone", "Zone wise", ["zone", "zone_nm"], CORE, 0, 7, 6, 5, 20, ("zone", "asc")),
        T("ahub", "Hub wise", ["hub", "hub_nm"], CORE, 6, 7, 6, 5, 50, ("bgt", "desc"))]
    p2 = kpis("b") + [
        T("bpk", "Picker wise (pick a date above for one day)", ["hht_id", "picker_cd", "picker_name"],
          ["act", "sht", "waves", "arts", "bins", "crates"], 0, 2, 12, 12, 1000, ("act", "desc"))]
    p3 = kpis("c") + [
        T("cpl", "Picker - picklist - zone wise", ["day", "hht_id", "picker_cd", "picker_name", "picklist", "zone", "hub"],
          CORE, 0, 2, 12, 12, 5000, ("picklist", "asc"))]
    p4 = kpis("d") + [
        T("ddet", "PICKER-PICKLIST-ZONE-ART WISE BGT VS ACT (full list: master Export)", DETAIL,
          ["bgt", "act", "sht", "pend"], 0, 2, 12, 14, 5000, ("picklist", "asc"))]
    p5 = kpis("e") + [
        T("egap", "Gap lines - ACT less than BGT", DETAIL, ["bgt", "act", "sht", "pend", "diff"], 0, 2, 12, 14, 5000,
          ("diff", "desc"))]
    return [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
            {"id": "p2", "name": "Picker wise", "slicers": SL, "visuals": p2},
            {"id": "p3", "name": "Picker x picklist x zone", "slicers": SL, "visuals": p3},
            {"id": "p4", "name": "Article detail (PTL-REP)", "slicers": SL, "visuals": p4},
            {"id": "p5", "name": "Gap lines", "slicers": SL, "visuals": p5,
             "filters": [{"dim": "status", "op": "in", "values": ["PARTIAL", "SHORT", "PENDING"]}]}]


def master():
    body = {"code": MASTER, "name": "PTL-REP (article detail)", "description": NOTE[:500], "source_object": VIEW,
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
    body = {"code": CODE, "name": NAME, "description": NOTE[:500], "layer": "department", "owner_dept": "WAREHOUSE",
            "kind": "link", "url": f"{pulse.B}/reports/dynamic/{did}", "status": "live", "audience_roles": [],
            "tags": ["ptl", "picking", "picker", "picklist", "zone", "bgt", "act"]}
    print(pulse.call("POST", "/api/v1/admin/reports", body))
    master()
    mcode = "WM_PTL_REP_MASTER"
    print(pulse.call("POST", "/api/v1/admin/reports", {
        "code": mcode, "name": "PTL-REP - full download (master)", "description": "All PTL-REP rows, Export button = full CSV",
        "layer": "department", "owner_dept": "WAREHOUSE", "kind": "link", "url": f"{pulse.B}/masters/view/{MASTER}",
        "status": "live", "audience_roles": [], "tags": ["ptl", "download"]}))
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == FOLDER_ID}
    for c in (CODE, mcode):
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
            print(p["id"], v["id"], r.status_code, json.dumps(r.json()["data"]["rows"][:2], default=str)[:250] if r.ok else r.text[:300])
    print("dashboard", f"{pulse.B}/reports/dynamic/{did}", "BAD", bad)


if __name__ == "__main__":
    main()
