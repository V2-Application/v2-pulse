"""Register VND-GRT on V2Pulse (user 24-11-2026): new folder "VND-GRT" inside dept:WAREHOUSE > RDC-OPS > REPORTS (e097b223),
dataset wm_vnd_grt over PULSE.V_WM_VND_GRT (build_vnd_grt.py), dashboard + master wm-vnd-grt (full export).
Run with env PE / PP (Pulse login, never saved). Re-runnable."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
PARENT = "e097b223-f961-4c07-b536-d869bc11247e"      # WAREHOUSE > RDC-OPS > REPORTS; VND-GRT goes inside it
FOLDER = "VND-GRT"
DS = "wm_vnd_grt"
CODE = "WM_VND_GRT_DASHBOARD"
MASTER = "wm-vnd-grt"
MCODE = "WM_VND_GRT_MASTER"
VIEW = "V2RETAIL.PULSE.V_WM_VND_GRT"
NAME = "VND-GRT - LOCATION / DATE / PO / VENDOR WISE VENDOR GRT (MVT 122)"
NOTE = ("Vendor GRT = SAP goods return to vendor against PO, movement type 122 (Snowflake BRONZE.MATDOC, live SAP mirror). "
        "GRT qty/value = 122 lines; REV = 123 (reversal of a 122); NET = 122 - 123. Location = plant (WERKS), date = "
        "posting date; filter by year, month or day. Value = DMBTR (MAP value). History from Jan-2022. Dispatch tab: DISPATCHED = "
        "a gate exit exists in SAP ZGEHD with G_NO = GRT mat doc; REVERSED = doc fully cancelled by 123.")
TAGS = ["grt", "vendor", "return", "122", "po", "rtv"]


def D(col, key, label, group):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


DIMS = [D("POST_YEAR", "year", "Year", "Date"), D("POST_MONTH", "month", "Month", "Date"), D("POST_DAY", "day", "Date", "Date"),
        D("LOCATION_CD", "loc_cd", "Location code", "Location"), D("LOCATION_NM", "loc_nm", "Location name", "Location"),
        D("LOCATION", "loc", "Location", "Location"), D("SLOC", "sloc", "SLOC", "Location"),
        D("VENDOR_CD", "vnd_cd", "Vendor code", "Vendor"), D("VENDOR_NM", "vnd_nm", "Vendor name", "Vendor"),
        D("VENDOR", "vnd", "Vendor", "Vendor"), D("VENDOR_CITY", "vnd_city", "Vendor city", "Vendor"),
        D("PO_NO", "po", "PO no", "PO"), D("MAT_DOC", "doc", "Material doc", "PO"), D("MVT_TYPE", "mvt", "Mvt type", "PO"),
        D("REF_DOC", "ref", "Reference", "PO"), D("REASON_CD", "reason", "Reason code", "PO"),
        D("ITEM_TEXT", "text", "Item text", "PO"), D("POSTED_BY", "user", "Posted by", "PO"),
        D("ART_NO", "art", "Article no", "Article"), D("ART_DESC", "art_desc", "Article desc", "Article"),
        D("SEGMENT", "seg", "Segment", "Article"), D("DIVISION", "div", "Division", "Article"),
        D("MAJ_CAT", "maj", "Major category", "Article"), D("MC_CD", "mc", "MC code", "Article"),
        D("GRT_DOC", "grt_doc", "GRT mat doc", "Dispatch"), D("DISPATCH_STATUS", "disp", "Dispatch status", "Dispatch"),
        D("GATE_EXIT_NO", "gate_no", "Gate exit no", "Dispatch"), D("GATE_DT", "gate_dt", "Gate entry date", "Dispatch"),
        D("GATE_EXIT_DT", "exit_dt", "Gate exit date", "Dispatch"), D("GATE_EXIT_TM", "exit_tm", "Gate exit time", "Dispatch"),
        D("VEHICLE_NO", "vehicle", "Vehicle no", "Dispatch"), D("TRANSPORTER", "transporter", "Transporter", "Dispatch"),
        D("PEND_AGE", "age", "Not-dispatched age", "Dispatch")]
MEAS = [M("grt_qty", "GRT qty", "sum", "GRT_QTY"), M("rev_qty", "Reversed qty", "sum", "REV_QTY"),
        M("net_qty", "Net GRT qty", "sum", "NET_QTY"), M("grt_val", "GRT value", "sum", "GRT_VAL"),
        M("rev_val", "Reversed value", "sum", "REV_VAL"), M("net_val", "Net GRT value", "sum", "NET_VAL"),
        M("pos", "POs", "count_distinct", "PO_NO"), M("vendors", "Vendors", "count_distinct", "VENDOR_CD"),
        M("docs", "GRT docs", "count_distinct", "DOC_KEY"), M("arts", "Articles", "count_distinct", "ART_NO"),
        M("disp_docs", "Dispatched docs", "count_distinct", "DISP_DOC"),
        M("pend_docs", "Not dispatched docs", "count_distinct", "NOT_DISP_DOC"),
        M("disp_qty", "Dispatched qty", "sum", "DISP_QTY"), M("pend_qty", "Not dispatched qty", "sum", "NOT_DISP_QTY"),
        M("pend_val", "Not dispatched value", "sum", "NOT_DISP_VAL"), M("pend_days", "Max pending days", "max", "PEND_DAYS"),
        dict(REFRESHED_MEAS)]
CORE = ["grt_qty", "rev_qty", "net_qty", "net_val"]


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None):
    v = {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
         "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p):
    ks = [("Net GRT qty", "net_qty"), ("Net GRT value", "net_val"), ("POs", "pos"), ("Vendors", "vendors"), ("GRT docs", "docs")]
    return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
            for i, (t, m) in enumerate(ks)]


SL = [{"dim": d} for d in ("year", "month", "day", "loc", "vnd", "po", "mvt", "seg", "div", "maj", "mc")]
SL6 = [{"dim": d} for d in ("year", "month", "day", "loc", "vnd", "po", "disp", "age", "grt_doc", "seg", "div", "maj", "mc")]   # 25-11 hierarchy
DISP = ["disp_docs", "pend_docs", "disp_qty", "pend_qty", "pend_val"]


def kpis6():
    ks = [("Dispatched docs", "disp_docs"), ("Not dispatched docs", "pend_docs"), ("Dispatched qty", "disp_qty"),
          ("Not dispatched qty", "pend_qty"), ("Not dispatched value", "pend_val")]
    return [{"id": f"fk{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
            for i, (t, m) in enumerate(ks)]


def pages():
    p1 = kpis("a") + [
        T("ayr", "Year wise", ["year"], CORE + ["pos", "vendors"], 0, 2, 6, 5, 20, ("year", "desc")),
        T("aloc", "Location wise", ["loc_cd", "loc_nm"], CORE + ["pos", "vendors"], 6, 2, 6, 5, 50, ("net_qty", "desc")),
        T("amon", "Month wise", ["month"], CORE + ["pos", "vendors", "docs"], 0, 7, 12, 6, 120, ("month", "desc"))]
    p2 = kpis("b") + [
        T("bday", "Location - date wise", ["day", "loc_cd", "loc_nm"], CORE + ["pos", "vendors", "docs"], 0, 2, 12, 12,
          3000, ("day", "desc"))]
    p3 = kpis("c") + [
        T("cvnd", "Vendor wise", ["vnd_cd", "vnd_nm", "vnd_city"], CORE + ["grt_val", "pos", "docs", "arts"], 0, 2, 12, 12,
          3000, ("net_qty", "desc"))]
    p4 = kpis("d") + [
        T("dpo", "Location - date - PO - vendor wise", ["day", "loc_cd", "loc_nm", "po", "vnd_cd", "vnd_nm", "doc", "ref"],
          CORE + ["grt_val", "arts"], 0, 2, 12, 14, 5000, ("day", "desc"))]
    p5 = kpis("e") + [
        T("eart", "Article detail (full list: master Export)",
          ["day", "loc_cd", "po", "vnd_cd", "vnd_nm", "doc", "mvt", "art", "art_desc", "maj", "reason", "text", "user"],
          ["grt_qty", "rev_qty", "net_qty", "net_val"], 0, 2, 12, 14, 5000, ("day", "desc"))]
    p6 = kpis6() + [
        T("floc", "Location wise dispatch status", ["loc_cd", "loc_nm"], DISP, 0, 2, 6, 5, 50, ("pend_docs", "desc")),
        T("fage", "Not dispatched - age", ["age"], ["pend_docs", "pend_qty", "pend_val"], 6, 2, 6, 5, 10, ("age", "asc")),
        T("fdoc", "GRT doc wise - physically dispatched to vendor or not (gate exit ZGEHD.G_NO = GRT mat doc)",
          ["grt_doc", "day", "loc_cd", "po", "vnd_cd", "vnd_nm", "disp", "gate_no", "exit_dt", "exit_tm", "vehicle",
           "transporter"], ["net_qty", "net_val", "pend_days"], 0, 7, 12, 14, 5000, ("day", "desc"))]
    return [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
            {"id": "p2", "name": "Location - date wise", "slicers": SL, "visuals": p2},
            {"id": "p3", "name": "Vendor wise", "slicers": SL, "visuals": p3},
            {"id": "p4", "name": "Location - date - PO - vendor", "slicers": SL, "visuals": p4},
            {"id": "p5", "name": "Article detail", "slicers": SL, "visuals": p5},
            {"id": "p6", "name": "Dispatched to vendor (gate exit)", "slicers": SL6, "visuals": p6,
             "filters": [{"dim": "disp", "op": "in", "values": ["DISPATCHED", "NOT DISPATCHED"]}]}]   # 25-11 user: no reversed docs


def folder_id():
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fos = tree.get("folders", [])
    parent = PARENT
    for fo in fos:
        if fo["name"] == FOLDER and fo.get("parent_id") == parent:
            return fo["id"], tree
    r = pulse.call("POST", "/api/v1/reports/folders", {"tree": TREE, "parent_id": parent, "name": FOLDER,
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
           "audience_roles": [], "description": NOTE[:500], "definition": {"pages": pg}}
    f = os.path.join(HERE, "pulse_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        print(str(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))[:300])
    else:
        r = pulse.call("POST", "/api/v1/bi/reports", rep)
        print(str(r)[:500])
        did = (r.get("data") or r)["id"]
        json.dump({"id": did}, open(f, "w"))
    body = {"code": CODE, "name": NAME, "description": NOTE[:500], "layer": "department", "owner_dept": "WAREHOUSE",
            "kind": "link", "url": f"{pulse.B}/reports/dynamic/{did}", "status": "live", "audience_roles": [], "tags": TAGS}
    print(pulse.call("POST", "/api/v1/admin/reports", body))
    mb = {"code": MASTER, "name": "VND-GRT (article detail)", "description": NOTE[:500], "source_object": VIEW,
          "status": "live", "audience_roles": [], "default_sort": None, "owner_dept": "WAREHOUSE"}
    r = pulse.s.post(pulse.B + "/api/v1/admin/masters", json=mb)
    print("master", r.status_code, r.text[:200])
    print("profile", str(pulse.call("POST", f"/api/v1/admin/masters/{MASTER}/profile", {}))[:200])
    print(pulse.call("POST", "/api/v1/admin/reports", {
        "code": MCODE, "name": "VND-GRT - full download (master)", "description": "All VND-GRT rows, Export button = full CSV",
        "layer": "department", "owner_dept": "WAREHOUSE", "kind": "link", "url": f"{pulse.B}/masters/view/{MASTER}",
        "status": "live", "audience_roles": [], "tags": TAGS}))
    fid, tree = folder_id()
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for c in (CODE, MCODE):
        if c not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": c}))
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
    print("folder", f"{pulse.B}/reports?tree=dept%3AWAREHOUSE&folder={fid}")
    print("dashboard", f"{pulse.B}/reports/dynamic/{did}", "BAD", bad)


if __name__ == "__main__":
    main()
