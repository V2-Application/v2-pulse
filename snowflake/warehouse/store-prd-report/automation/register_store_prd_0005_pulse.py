"""Register STORE PRD-0005 on V2Pulse (Reports > dept:WAREHOUSE): masters, BI dataset, dashboard, folder + link reports.
Folder is created next to HUB INTRANSIT REPORT (same parent). Same pattern as register_hub_intransit_pulse.py; the compact
"Last refreshed" KPI tile is built in, so compact_last_refreshed.py is not needed afterwards.
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
FOLDER = "STORE PRD-0005"
REF_FOLDER_ID = "09fb5d77-a125-464c-ad9e-bc5f42f27050"   # HUB INTRANSIT REPORT: new folder goes under the same parent
DS = "wm_store_prd_0005"
NOTE = ("Store returns sloc 0005 closing stock, HU wise and HU x article (Snowflake only, as per closing). Closing = "
        "store stock in sloc 0005 on the latest stock date; HUs = store-packed HUs (items in sloc 0005). Per store x "
        "article the closing qty is allotted to HUs newest first; qty not covered by any HU shows as LOOSE. Value = "
        "closing stock value. Refreshed 07:00 and 13:00 IST.")
TAGS = ["warehouse", "store", "prd", "0005", "returns"]
MASTERS = [
    ("wm-store-prd-0005-summary", "STORE PRD-0005 - Store wise", "V2RETAIL.PULSE.V_WM_STORE_PRD_0005_SUMMARY",
     "CLOSING_VALUE", "One row per store: HUs, qty in HU, loose qty, closing qty and value, max aging."),
    ("wm-store-prd-0005-hu", "STORE PRD-0005 - HU wise", "V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU", "AGING_DAYS",
     "One row per HU (plus one LOOSE row per store): HU date, aging, articles, packed qty, closing qty, value."),
    ("wm-store-prd-0005-hu-art", "STORE PRD-0005 - HU x Article", "V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART",
     "AGING_DAYS", "HU x article detail with article hierarchy, closing qty and value."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
                "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": TAGS,
                "refresh_note": NOTE, "scope_column": None, "audience_roles": [], "cache_seconds": 900,
                "default_sort": None}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        full = pulse.call("GET", f"/api/v1/masters/{code}")
        body["columns"] = full["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def D(col, key, label, group, typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num", time_agg="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": time_agg}


def dataset():
    dims = [D("STORE_CODE", "store_code", "Store code", "Store"), D("STORE", "store", "Store", "Store"),
            D("STORE_NAME", "store_name", "Store name", "Store"),
            D("ZONE", "zone", "Zone", "Store"), D("REGION", "region", "Region", "Store"),
            D("STATE", "state", "State", "Store"), D("STORE_STATUS", "store_status", "Store status", "Store"),
            D("STOCK_TYPE", "stock_type", "Stock type", "HU"), D("HU", "hu", "HU", "HU"),
            D("HU_DATE_TXT", "hu_date", "HU date", "HU"), D("AGING_BUCKET", "aging", "Aging bucket", "HU"),
            D("PACK_OBJECT", "pack_object", "Packing object", "HU"),
            {"col": "HU_DATE", "key": "hu_month", "type": "date", "grain": "month", "group": "HU", "label": "HU month"},
            D("CLOSING_DATE_TXT", "closing_date", "Closing date", "HU"),
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"), D("SSN", "season", "Season", "Article"),
            D("MC_DESC", "mc_desc", "MC", "Article"), D("GEN_ART", "gen_art", "Generic article", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article description", "Article"),
            D("COLOR", "color", "Color", "Article"), D("SIZE", "size", "Size", "Article"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Info")]
    meas = [M("hus", "HUs", "count_distinct", "HU"), M("qty", "Closing qty", "sum", "QTY"),
            M("value", "Closing value", "sum", "VALUE", "inr"), M("packed", "HU packed qty", "sum", "HU_PACKED_QTY"),
            M("stores", "Stores", "count_distinct", "STORE_CODE"), M("arts", "Articles", "count_distinct", "ARTICLE"),
            M("max_age", "Max aging days", "max", "AGING_DAYS"),
            M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED", "num", "last")]
    ds = {"code": DS, "name": "STORE PRD-0005 (HU x article)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU_ART", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("store_code", "zone", "region", "store_status", "stock_type", "aging", "season")]

    def kpis(p):   # 4 KPIs (3,3,2,2) + compact Last refreshed tile (w=2)
        ks = [("Stores", "stores", 3), ("HUs", "hus", 3), ("Closing qty", "qty", 2), ("Closing value", "value", 2),
              ("Last refreshed", "refreshed_at", 2)]
        out, x = [], 0
        for i, (t, m, w) in enumerate(ks):
            vid = f"lastref_{p}" if m == "refreshed_at" else f"{p}k{i}"
            out.append({"id": vid, "type": "kpi", "title": t, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": 2})
            x += w
        return out

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("value", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    std = ["hus", "qty", "value", "max_age"]
    p1 = kpis("p1") + [
        T("sseason", "Season wise summary", ["season"], ["stores", "hus", "arts", "qty", "value", "max_age"], 0, 2, 12, 5, 50,
          ("qty", "desc")),   # 19-11-2026 (user)
        T("s5", "Hierarchy", ["seg", "div", "maj_cat"], std, 0, 7, 12, 8, 1000)]   # 19-11-2026 Zone > Region removed (user)
    p2 = kpis("p2") + [
        T("t1", "Store wise", ["store", "zone", "region", "store_status"], std, 0, 2, 12, 10, 1000),
        T("t2", "Store x stock type", ["store", "stock_type"], ["hus", "qty", "value"], 0, 12, 12, 9, 2000)]
    p3 = kpis("p3") + [
        T("h1", "HU wise", ["store", "hu", "hu_date", "aging"], ["arts", "packed", "qty", "value"], 0, 2, 12, 12, 5000,
          ("value", "desc"))]
    p4 = kpis("p4") + [
        T("a1", "HU x Article", ["store_code", "store_name", "hu", "article", "article_desc", "maj_cat"], ["packed", "qty", "value"], 0, 2, 12, 12,
          5000, ("qty", "desc")),
        T("a2", "Major category", ["div", "maj_cat"], ["hus", "arts", "qty", "value"], 0, 14, 12, 7, 500, ("qty", "desc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": [{"dim": "hu_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "Store wise", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "HU wise", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "HU x Article", "slicers": SL, "visuals": p4}]
    rep = {"name": "STORE PRD-0005 Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Store returns sloc 0005 closing, HU wise. " + NOTE, "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_store_prd_0005_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep)
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    ref = next((f for f in tree["folders"] if f["id"] == REF_FOLDER_ID), {})
    parent = ref.get("parent_id")
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": parent, "name": FOLDER, "sort_order": 965, "audience_roles": [],
                        "description": "Store returns sloc 0005 closing stock: store wise, HU wise, HU x article."})
        fid = (r.get("data") or r)["id"]
    links = [("WM_STORE_PRD_0005_DASHBOARD", "STORE PRD-0005 Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {i.get("report_code") for f in tree["folders"] if f["id"] == fid for i in f.get("items", [])}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))
    print("parent", parent, "folder", fid)
    return fid


def test(dash_id):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{dash_id}")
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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": [], "limit": 5,
                                                          "measures": ["stores", "hus", "qty", "value", "refreshed_at"]})
    print("totals:", r.text[:500])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=3")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    print("dashboard", d)
    print("folder", folder(d))
    test(d)
