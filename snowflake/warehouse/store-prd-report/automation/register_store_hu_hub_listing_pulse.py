"""Register STORE HU - HUB LISTING on V2Pulse: master, BI dataset, 4-page dashboard, link reports in both STORE PRD-0005
folders (HUB OPS 58dc4acc + central f21ca340). Run with env PE / PP."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDERS = ["58dc4acc-3086-4c6e-840f-adc13fcde558", "f21ca340-4972-4498-b3a1-750d3e695774"]
DS = "wm_store_hu_hub_listing"
SRC = "V2RETAIL.PULSE.V_WM_STORE_HU_HUB_LISTING"
MASTER = "wm-store-hu-hub-listing"
NOTE = ("HUs created at stores per day (TD = today) and whether each HU article is listed (extended) at the hub the store "
        "is tagged to (store-hub mapping ZWMHUB01). Store-created HU = HU items at a store plant with a storage location "
        "(mostly 0005). Completed days from Snowflake VEKP/VEPO, today from live SAP. Listing checked in SAP MARC at the "
        "tagged hub. Last 7 days, refreshed daily at 08:00 and 16:00.")
TAGS = ["warehouse", "store", "hu", "hub", "listing"]


def D(col, key, label, group, typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num", time_agg="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": time_agg}


def master():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    body = {"code": MASTER, "name": "STORE HU - HUB LISTING (HU x Article)", "description": NOTE, "source_object": SRC,
            "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh", "sensitivity": "internal",
            "status": "live", "tags": TAGS, "refresh_note": NOTE, "scope_column": None, "audience_roles": [],
            "cache_seconds": 900, "default_sort": None}
    if MASTER not in existing:
        pulse.call("POST", "/api/v1/admin/masters", body)
    pulse.call("POST", f"/api/v1/admin/masters/{MASTER}/profile")
    body["columns"] = pulse.call("GET", f"/api/v1/masters/{MASTER}")["data"]["columns"]
    body["default_sort"] = "HU_CREATED_DATE"
    pulse.call("PUT", f"/api/v1/admin/masters/{MASTER}", body)


def dataset():
    dims = [D("DAY_TAG", "day_tag", "TD / previous", "Date"), D("HU_CREATED_DATE_TXT", "hu_date", "HU created date", "Date"),
            {"col": "HU_CREATED_DATE", "key": "hu_day", "type": "date", "grain": "day", "group": "Date", "label": "HU created day"},
            D("STORE_CODE", "store_code", "Store code", "Store"), D("STORE_NAME", "store_name", "Store name", "Store"),
            D("HUB_CODE", "hub_code", "Tagged hub", "Hub"), D("HUB_NAME", "hub_name", "Hub name", "Hub"),
            D("HU", "hu", "HU", "HU"), D("SLOC", "sloc", "SLOC", "HU"), D("HU_STATUS", "hu_status", "HU listing status", "HU"),
            D("LISTING_STATUS", "listing_status", "Article listing status", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article description", "Article"),
            D("DIV", "div", "Division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"),
            D("SOURCE", "source", "Source", "Info"), D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Info")]
    meas = [M("hus", "HUs created", "count_distinct", "HU"),
            M("listed_hus", "HUs all listed", "count_distinct", "LISTED_HU"),
            M("nl_hus", "HUs with not-listed art", "count_distinct", "NL_HU"),
            M("lines", "HU-article lines", "sum", "LINE"), M("listed", "Lines listed", "sum", "LISTED_LINE"),
            M("not_listed", "Lines not listed", "sum", "NL_LINE"),
            M("nl_arts", "Not-listed articles", "count_distinct", "NL_ARTICLE"),
            M("qty", "Qty", "sum", "QTY"), M("stores", "Stores", "count_distinct", "STORE_CODE"),
            M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED", "num", "last")]
    ds = {"code": DS, "name": "STORE HU - HUB LISTING (HU x article)", "description": NOTE, "source_object": SRC,
          "dimensions": dims, "measures": meas, "snapshot_dim": None, "scope_column": None, "status": "live",
          "audience_roles": [], "cache_seconds": 900, "refresh_note": NOTE}
    pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds)


def dashboard():
    SL = [{"dim": d} for d in ("day_tag", "hu_date", "hub_code", "store_code", "listing_status", "hu_status")]

    def kpis(p):
        ks = [("HUs created", "hus"), ("HUs all listed", "listed_hus"), ("HUs with not-listed art", "nl_hus"),
              ("Lines listed", "listed"), ("Lines not listed", "not_listed")]
        out = [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 3}
               for i, (t, m) in enumerate(ks)]
        out.append({"id": f"lastref_{p}", "type": "table", "title": "Last refreshed", "dims": [], "totals": False,
                    "measures": ["refreshed_at"], "x": 10, "y": 0, "w": 2, "h": 3})
        return out

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=None, typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    std = ["hus", "listed_hus", "nl_hus", "lines", "listed", "not_listed"]
    p1 = kpis("p1") + [
        T("d1", "Date wise (TD on top)", ["hu_date", "day_tag"], ["stores"] + std, 0, 3, 8, 7, 50, ("hu_date", "desc")),
        T("d2", "Article listing status (lines)", ["listing_status"], ["lines"], 8, 3, 4, 7, 10, None, "donut"),
        T("d3", "Tagged hub wise", ["hub_code", "hub_name"], ["stores"] + std, 0, 10, 12, 9, 100, ("hus", "desc"))]
    p2 = kpis("p2") + [
        T("s1", "Store x tagged hub", ["hu_date", "store_code", "store_name", "hub_code", "hub_name"], std, 0, 3, 12, 14,
          5000, ("hus", "desc"))]
    p3 = kpis("p3") + [
        T("n1", "Not-listed articles at tagged hub", ["hub_code", "article", "article_desc", "maj_cat"],
          ["not_listed", "nl_hus", "qty"], 0, 3, 12, 8, 5000, ("not_listed", "desc")),
        T("n2", "HUs with not-listed articles", ["hu_date", "store_code", "hub_code", "hu"], ["not_listed", "lines"],
          0, 11, 12, 8, 5000, ("not_listed", "desc"))]
    p4 = kpis("p4") + [
        T("a1", "HU x Article", ["hu_date", "store_code", "store_name", "hub_code", "hu", "article", "article_desc",
                                 "listing_status"], ["qty"], 0, 3, 12, 14, 5000, ("qty", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Store x Hub", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Not listed", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "HU x Article", "slicers": SL, "visuals": p4}]
    rep = {"name": "STORE HU - HUB LISTING Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [], "description": NOTE, "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_store_hu_hub_listing_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep)
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folders(did):
    links = [("WM_STORE_HU_HUB_LISTING_DASHBOARD", "STORE HU - HUB LISTING Dashboard", f"{pulse.B}/reports/dynamic/{did}"),
             ("WM_STORE_HU_HUB_LISTING", "STORE HU - HUB LISTING (HU x Article)",
              f"{pulse.B}/masters/view/{MASTER}?sort=HU_CREATED_DATE&dir=desc")]
    for code, name, url in links:
        pulse.call("POST", "/api/v1/admin/reports", {"code": code, "name": name, "description": NOTE, "layer": "department",
                                                      "owner_dept": "WAREHOUSE", "kind": "link", "url": url,
                                                      "status": "live", "audience_roles": [], "tags": TAGS})
        for fid in FOLDERS:
            pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code})


def test(did):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{did}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200; bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["hu_date"], "limit": 10,
                                                          "sort": {"by": "hu_date", "dir": "desc"}, "measures": std_m})
    print("date wise:", json.dumps(r.json()["data"]["rows"]))
    print("visuals ok", ok, "fail", bad)
    r = pulse.s.get(pulse.B + f"/api/v1/masters/{MASTER}/rows?limit=2")
    print("master", r.status_code, r.text[:300])


std_m = ["hus", "listed_hus", "nl_hus", "lines", "listed", "not_listed", "refreshed_at"]

if __name__ == "__main__":
    master()
    dataset()
    d = dashboard()
    print("dashboard", d)
    folders(d)
    test(d)
