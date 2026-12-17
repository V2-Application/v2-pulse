"""VENDOR HU vs NORMAL HU - DO vs scanning achievement + vendor penalty (user 2026-11-06).
Snowflake: GOLD.VHU_SCAN_LINES (task GOLD.TASK_VHU_SCAN_REFRESH 06:50/08:50/13:50/17:50/21:50 IST, history kept)
 -> PULSE.V_SCM_VHU_LINES (dataset), V_SCM_VHU_VENDOR_PENALTY + V_SCM_VHU_HU (masters, full export).
Dashboard goes in the same folder as the existing DO vs Scanning dashboard d2e1c63e.
Run:  PE=<emp code> PP=<parivar password> python register_vhu_penalty_pulse.py"""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_DASH = "d2e1c63e-9cae-55c2-83ef-2df56bed86f1"   # existing DO vs Scanning dashboard
DS = "scm_vhu_scan"
SRC = "V2RETAIL.PULSE.V_SCM_VHU_LINES"
NAME = "VENDOR HU vs NORMAL HU - Scan ACH & Vendor Penalty"
NOTE = ("DO vs scanning achievement of VENDOR HU vs NORMAL HU (DH24/DW01), from the DO vs Scanning DONE lines. "
        "Each picked article is traced to the HU put away into that bin with that article (ZWM_ITEM_PUTWAY, same plant) = "
        "ARTICLE VERIFIED; vendor = PO of that putaway. Penalty basis = verified VENDOR HU short qty above the NORMAL HU "
        "short % of the same DC, cycle and division, valued at PO net price. Evidence: HUs short for 2+ different pickers. "
        "Refresh 06:50/08:50/13:50/17:50/21:50, history kept.")
TAGS = ["scm", "rdc", "do-vs-scan", "vendor-hu", "penalty"]
MASTERS = [("scm-vhu-vendor-penalty", "VENDOR HU - vendor penalty (vendor x DC x cycle)",
            "V2RETAIL.PULSE.V_SCM_VHU_VENDOR_PENALTY", "PENALTY_VALUE"),
           ("scm-vhu-hu-evidence", "VENDOR HU - HU-wise evidence (short by pickers)",
            "V2RETAIL.PULSE.V_SCM_VHU_HU", "PENALTY_VALUE")]


def D(col, key, label, group, typ="text", grain=None):
    d = {"col": col, "key": key, "type": typ, "group": group, "label": label}
    if grain:
        d["grain"] = grain
    return d


def M(key, label, agg, col=None, fmt="num", ta="sum", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": ta}
    m.update(kw)
    return m


DIMS = [D("DC", "dc", "DC", "Where"), D("CYCLE", "cycle", "Cycle", "Time"),
        D("DONE_MONTH", "done_month", "Pick month", "Time", "date", "month"),
        D("DONE_DAY", "done_day", "Pick date", "Time"),
        D("HU_TYPE", "hu_type", "HU type", "HU"), D("HU_CHECK", "hu_check", "HU check", "HU"),
        D("PENALTY_ELIGIBLE", "penalty_eligible", "Penalty eligible", "HU"),
        D("MSA_HU_TYPE", "msa_hu_type", "HU type (old MSA)", "HU"),
        D("HU_NO", "hu_no", "HU no", "HU"), D("HU_SERIES", "hu_series", "HU series", "HU"),
        D("PUTAWAY_DAY", "putaway_day", "Putaway date", "HU"), D("BIN", "bin", "Bin", "HU"),
        D("VENDOR", "vendor", "Vendor", "Vendor"), D("VENDOR_CODE", "vendor_code", "Vendor code", "Vendor"),
        D("PO", "po", "PO", "Vendor"),
        D("DIV", "div", "Division", "Article"), D("MC_DESC", "mc_desc", "MC", "Article"), D("ART", "art", "Article", "Article"),
        D("DO_NO", "do_no", "DO no", "DO"), D("STORE", "store", "Store", "DO"), D("PICKER", "picker", "Picker", "DO"),
        D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Time")]

MEAS = [M("do_qty", "DO qty", "sum", "DO_QTY"), M("scan_qty", "Scan qty", "sum", "SCAN_QTY"),
        M("ok_qty", "Picked OK qty", "sum", "PICKED_OK_QTY"), M("short_qty", "Short qty", "sum", "SHORT_QTY"),
        M("short_value", "Short value", "sum", "SHORT_VALUE", "inr"),
        M("lines", "Lines", "count", "DO_NO"), M("short_lines", "Short lines", "sum", "SHORT_LINE"),
        M("hus", "HUs", "count_distinct", "HU_NO"),
        M("ach", "ACH %", "ratio", None, "pct", num="ok_qty", den="do_qty"),
        M("short_pct", "Short %", "ratio", None, "pct", num="short_qty", den="do_qty"),
        # article-verified VENDOR HU (penalty basis)
        M("v_do", "Vendor HU DO qty", "sum", "V_DO"), M("v_ok", "Vendor HU picked OK", "sum", "V_OK"),
        M("v_short", "Vendor HU short qty", "sum", "V_SHORT"),
        M("v_short_value", "Vendor HU short value", "sum", "V_SHORT_VALUE", "inr"),
        M("v_do_value", "Vendor HU DO value", "sum", "V_DO_VALUE", "inr"),
        M("v_ach", "Vendor HU ACH %", "ratio", None, "pct", num="v_ok", den="v_do"),
        M("v_base_ok", "Expected OK at normal-HU rate", "sum", "V_BASE_OK"),
        M("v_base_ach", "Normal HU ACH % (same DC/cycle/div)", "ratio", None, "pct", num="v_base_ok", den="v_do"),
        M("v_allowed", "Allowed short qty", "sum", "V_ALLOWED_SHORT"),
        M("v_excess_qty", "Excess short qty (penalty)", "sum", "V_EXCESS_SHORT_QTY"),
        M("v_excess_value", "Penalty value (net)", "sum", "V_EXCESS_SHORT_VALUE", "inr"),
        M("v_hus", "Vendor HUs", "count_distinct", "V_HU_NO"),
        M("v_short_hus", "Vendor HUs short", "count_distinct", "V_SHORT_HU_NO"),
        M("v_short_pickers", "Pickers short", "count_distinct", "V_SHORT_PICKER"),
        M("vendors", "Vendors", "count_distinct", "VENDOR_CODE"),
        # article-verified NORMAL HU (baseline) and floor bin
        M("n_do", "Normal HU DO qty", "sum", "N_DO"), M("n_ok", "Normal HU picked OK", "sum", "N_OK"),
        M("n_short", "Normal HU short qty", "sum", "N_SHORT"),
        M("n_ach", "Normal HU ACH %", "ratio", None, "pct", num="n_ok", den="n_do"),
        M("n_hus", "Normal HUs", "count_distinct", "N_HU_NO"),
        M("f_do", "Floor bin DO qty", "sum", "F_DO"), M("f_ok", "Floor bin picked OK", "sum", "F_OK"),
        M("f_ach", "Floor bin ACH %", "ratio", None, "pct", num="f_ok", den="f_do"),
        M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED", "num", "last")]


def V(id, typ, title, dims, meas, x, y, w, h, limit=100, sort=None, **kw):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
         "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    v.update(kw)
    return v


def kpis(p, ks):
    """KPI row (h=3) + Last refreshed tile (1-cell table, KPI cannot show text)."""
    out, x = [], 0
    for i, (t, m) in enumerate(ks):
        out.append(V(f"{p}k{i}", "kpi", t, [], [m], x, 0, 2, 3))
        x += 2
    out.append(V(f"lastref{p}", "table", "Last refreshed", [], ["refreshed_at"], 10, 0, 2, 3, 1, totals=False))
    return out


def S(*keys):
    return [{"dim": k} for k in keys]


def dashboard():
    cmp_meas = ["v_ach", "n_ach", "f_ach", "v_do", "v_short", "n_do", "n_short", "v_short_value", "v_excess_value"]
    p1 = kpis("a", [("Vendor HU ACH %", "v_ach"), ("Normal HU ACH %", "n_ach"), ("Vendor HU short qty", "v_short"),
                    ("Vendor HU short value", "v_short_value"), ("Penalty value (net)", "v_excess_value")]) + [
        V("a_t1", "table", "DC x cycle - Vendor HU vs Normal HU vs Floor bin", ["dc", "cycle"], cmp_meas,
          0, 3, 12, 5, 50, ("cycle", "desc")),
        V("a_t2", "table", "HU type x HU check (all lines)", ["dc", "hu_type", "hu_check"],
          ["do_qty", "ok_qty", "short_qty", "ach", "short_pct", "lines", "hus"], 0, 8, 12, 6, 100, ("dc", "asc")),
        V("a_t3", "table", "Division - Vendor HU vs Normal HU", ["dc", "div"], cmp_meas, 0, 14, 12, 7, 200,
          ("v_short", "desc")),
        V("a_t4", "table", "Pick date trend", ["done_day"], ["v_ach", "n_ach", "f_ach", "v_do", "v_short", "n_do"],
          0, 21, 12, 7, 200, ("done_day", "desc"))]
    pen_meas = ["v_hus", "v_short_hus", "v_short_pickers", "v_do", "v_short", "v_ach", "v_base_ach", "v_allowed",
                "v_excess_qty", "v_short_value", "v_excess_value", "v_do_value"]
    p2 = kpis("b", [("Vendors", "vendors"), ("Vendor HUs", "v_hus"), ("Vendor HUs short", "v_short_hus"),
                    ("Excess short qty", "v_excess_qty"), ("Penalty value (net)", "v_excess_value")]) + [
        V("b_t1", "table", "Vendor penalty list (net excess short vs normal HU; negative = no penalty)",
          ["vendor"], pen_meas, 0, 3, 12, 10, 2000, ("v_excess_value", "desc")),
        V("b_t2", "table", "Vendor x DC x cycle", ["vendor", "dc", "cycle"], pen_meas, 0, 13, 12, 9, 5000,
          ("v_excess_value", "desc")),
        V("b_t3", "table", "Vendor x PO", ["vendor", "po", "dc"], ["v_hus", "v_short_hus", "v_do", "v_short", "v_ach",
          "v_base_ach", "v_short_value", "v_excess_value"], 0, 22, 12, 9, 5000, ("v_excess_value", "desc"))]
    p3 = kpis("c", [("Vendor HUs", "v_hus"), ("Vendor HUs short", "v_short_hus"), ("Pickers short", "v_short_pickers"),
                    ("Vendor HU short qty", "v_short"), ("Vendor HU short value", "v_short_value")]) + [
        V("c_t1", "table", "HU-wise evidence (Pickers short 2+ = strong case)", ["hu_no", "vendor", "po", "dc", "putaway_day"],
          ["v_short_pickers", "v_do", "v_short", "v_ach", "v_short_value", "v_excess_value"], 0, 3, 12, 11, 5000,
          ("v_short", "desc")),
        V("c_t2", "table", "HU x article short detail", ["hu_no", "art", "mc_desc", "vendor"],
          ["v_short_pickers", "v_do", "v_short", "v_ach", "v_short_value"], 0, 14, 12, 10, 5000, ("v_short", "desc"))]
    p4 = kpis("d", [("Vendor HU ACH %", "v_ach"), ("Normal HU ACH %", "n_ach"), ("Floor bin ACH %", "f_ach"),
                    ("Vendor HU DO qty", "v_do"), ("Normal HU DO qty", "n_do")]) + [
        V("d_t1", "table", "Picker check - same picker on Vendor HU vs Normal HU (low on both = picker issue)",
          ["picker", "dc"], ["v_ach", "n_ach", "f_ach", "v_do", "v_short", "n_do", "n_short"], 0, 3, 12, 12, 2000,
          ("v_short", "desc"))]
    p5 = [V("e_t1", "table", "Line detail", ["done_day", "dc", "do_no", "store", "picker", "hu_type", "hu_check", "hu_no",
                                             "art", "mc_desc", "vendor", "po"],
            ["do_qty", "scan_qty", "short_qty", "short_value", "v_excess_value"], 0, 0, 12, 16, 5000, ("short_qty", "desc"))]
    base = S("dc", "cycle", "done_month")
    pages = [{"id": "p1", "name": "Vendor HU vs Normal HU", "slicers": base + S("div"), "visuals": p1},
             {"id": "p2", "name": "Vendor penalty", "slicers": base + S("vendor", "div"), "visuals": p2},
             {"id": "p3", "name": "HU evidence", "slicers": base + S("vendor", "po", "hu_no"), "visuals": p3},
             {"id": "p4", "name": "Picker check", "slicers": base + S("picker", "div"), "visuals": p4},
             {"id": "p5", "name": "Line detail", "slicers": base + S("hu_type", "hu_check", "penalty_eligible", "vendor",
                                                                     "hu_no", "store", "picker"), "visuals": p5}]
    colors = {"v_short_pickers": {"good": "down", "at": [0, 1]}}
    rep = {"name": NAME, "category": "Warehouse", "visibility": "library", "status": "published", "dataset": DS,
           "audience_roles": [], "description": NOTE[:500],
           "definition": {"pages": pages, "filters": [], "colors": colors}}
    f = os.path.join(HERE, "pulse_vhu_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        r = pulse.s.put(f"{pulse.B}/api/v1/bi/reports/{did}", json=rep)
        print("PUT dashboard", r.status_code, r.text[:300])
        r.raise_for_status()
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def dataset():
    ds = {"code": DS, "name": NAME, "description": NOTE, "source_object": SRC, "dimensions": DIMS, "measures": MEAS,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    r = pulse.s.put(f"{pulse.B}/api/v1/admin/bi/datasets/{DS}", json=ds)
    print("PUT dataset", r.status_code, r.text[:300])
    r.raise_for_status()


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort in MASTERS:
        body = {"code": code, "name": name, "description": NOTE, "source_object": src, "layer": "department",
                "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh", "sensitivity": "internal", "status": "live",
                "tags": TAGS, "refresh_note": NOTE, "scope_column": None, "audience_roles": [], "cache_seconds": 900,
                "default_sort": None}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        body["columns"] = pulse.call("GET", f"/api/v1/masters/{code}")["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def find_src_folder():
    """(tree, folder_id) of the folder holding the existing DO vs Scanning dashboard."""
    trees = pulse.call("GET", "/api/v1/reports/trees")
    trees = trees.get("data", trees) if isinstance(trees, dict) else trees
    names = [t.get("tree") or t.get("code") or t.get("id") if isinstance(t, dict) else t for t in trees]
    for tn in names:
        tr = pulse.s.get(f"{pulse.B}/api/v1/reports/tree", params={"tree": tn})
        if tr.status_code != 200:
            continue
        data = tr.json().get("data", {})
        for it in data.get("items", []):
            blob = json.dumps(it)
            if SRC_DASH in blob:
                print("source dashboard found in tree", tn, "folder", it.get("folder_id"))
                return tn, it.get("folder_id"), data
    return None, None, None


SRC_FOLDER = ("dept:WAREHOUSE", "a8a16253-cdf9-4c81-bb4b-481438b5e93b")   # DO VS SCANNING (msa-do-pick-dashboard = d2e1c63e)


def folder(dash_id):
    tn, fid = SRC_FOLDER
    data = pulse.s.get(f"{pulse.B}/api/v1/reports/tree", params={"tree": tn}).json()["data"]
    if not fid:
        print("!! DO vs Scanning folder not found - dashboard created but not linked:", dash_id)
        return
    central = tn.startswith("central")
    links = [("SCM_VHU_PENALTY_DASHBOARD", NAME, f"{pulse.B}/reports/dynamic/{dash_id}")] + [
        (code.upper().replace("-", "_"), name, f"{pulse.B}/masters/view/{code}?sort={sort}&dir=desc")
        for code, name, _, sort in MASTERS]
    have = {(i.get("report") or {}).get("code") or i.get("report_code") for i in data.get("items", [])
            if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "central" if central else "department",
                "owner_dept": None if central else "WAREHOUSE", "kind": "link", "url": url, "status": "live",
                "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))


def test(did):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{did}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["dc"], "measures": [
        "v_ach", "n_ach", "f_ach", "v_short", "v_short_value", "v_excess_value", "refreshed_at"], "limit": 5})
    print("DC check:", r.text[:700])
    for code, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{code}/rows?limit=2")
        print("master", code, r.status_code, r.text[:200])
    print("visuals ok", ok, "fail", bad)


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    folder(d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
