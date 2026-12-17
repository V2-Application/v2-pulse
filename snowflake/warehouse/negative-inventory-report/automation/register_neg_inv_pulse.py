"""Register NEGATIVE INVENTORY REPORT on V2Pulse (Reports > tree=custom:inventory): store x article negative stock in
SLOC 0001 (sales area) and 0006 (discounted sale) from SAP ET stock (Snowflake BRONZE.ET_STOCK_DATA, latest stock date),
TD (today's new negative vs previous stock date) and TTL negative qty / value, with product and plant hierarchy.
Masters, BI dataset, dashboard, folder + link reports. Data: PULSE views over GOLD.STORE_NEG_INV (neg_inv_pulse_views.sql),
rebuilt by Snowflake task GOLD.TASK_STORE_NEG_INV 06:30 / 09:30 / 12:30 IST.
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  (small Last refreshed tile)

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "custom:inventory"
FOLDER = "Negative inventory report"
DS = "co_neg_inv"
NOTE = ("Store negative inventory: store x article with negative stock in SLOC 0001 (sales area) and 0006 (discounted sale) "
        "on the latest SAP ET stock date. TTL NEG = total negative balance (qty / value at stock value). "
        "TD NEG = today's new negative = negative added since the previous stock date (LEAST(today,0) - LEAST(previous,0)). "
        "Product hierarchy SEG > DIV > SUB DIV > MAJ CAT > MC > generic > article; plant hierarchy ZONE > REGION > RDC > STATE > STORE. "
        "Source Snowflake BRONZE.ET_STOCK_DATA, refreshed 06:30 / 09:30 / 12:30 IST.")
TAGS = ["inventory", "negative stock", "store", "et stock", "0001", "0006"]
MASTERS = [
    ("co-neg-inv-store", "NEGATIVE INVENTORY - Store wise", "V2RETAIL.PULSE.V_CO_NEG_INV_STORE", "NEG_ARTICLES",
     "One row per store: negative articles, new negative today, 0001 / 0006 / TTL negative qty and value, TD negative qty and value."),
    ("co-neg-inv-store-majcat", "NEGATIVE INVENTORY - Store x MAJ CAT", "V2RETAIL.PULSE.V_CO_NEG_INV_STORE_MAJCAT", "NEG_ARTICLES",
     "Store x SEG / DIV / SUB DIV / MAJ CAT: negative articles, 0001 / 0006 / TTL negative qty, value, TD negative."),
    ("co-neg-inv-detail", "NEGATIVE INVENTORY - Detail (store x article x SLOC)", "V2RETAIL.PULSE.V_CO_NEG_INV_DETAIL", "PREV_QTY",
     "Store x article x SLOC with plant and product hierarchy, MRP, negative qty / value, previous-day qty, TD negative, new-today flag, positive stock of the article in SLOC 0002/0003/0004/0005/0006/0017/0009 and in-transit qty to the store."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
                "layer": "central", "owner_dept": None, "steward_name": "Anupam Singh",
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


def M(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


def dataset():
    dims = [D("ZONE", "zone", "Zone", "Plant"), D("REGION", "region", "Region", "Plant"), D("RDC", "rdc", "RDC", "Plant"),
            D("STATE", "state", "State", "Plant"), D("PLANT", "plant_code", "Store code", "Plant"),
            D("PLANT_DISP", "plant", "Store", "Plant"), D("STORE_STATUS", "store_status", "Store status", "Plant"),
            D("SLOC_DESC", "sloc", "SLOC", "Stock"), D("NEG_STATUS", "neg_status", "Negative status", "Stock"),
            D("STOCK_DATE_TXT", "stock_date", "Stock date", "Stock"),
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"),
            D("MC_CODE", "mc", "MC code", "Article"), D("MC_DESC", "mc_desc", "MC description", "Article"),
            D("SEASON", "season", "Season", "Article"),
            D("GEN_ARTICLE", "gen_article", "Generic article", "Article"), D("GEN_ART_DESC", "gen_desc", "Generic description", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article description", "Article"),
            D("COLOR", "color", "Color", "Article"), D("SIZE", "size", "Size", "Article"),
            D("VENDOR_NAME", "vendor", "Vendor", "Article")]
    meas = [M("lines", "Negative lines", "sum", "NEG_LINE"), M("arts", "Negative articles", "count_distinct", "ARTICLE"),
            M("new_neg", "New negative today (lines)", "sum", "NEW_NEG"), M("td_lines", "TD negative lines", "sum", "TD_NEG_LINE"),
            M("stores", "Stores", "count_distinct", "PLANT"),
            M("neg_0001", "0001 neg qty", "sum", "NEG_0001_QTY"), M("neg_0006", "0006 neg qty", "sum", "NEG_0006_QTY"),
            M("ttl_neg", "TTL neg qty", "sum", "TTL_NEG_QTY"),
            M("val_0001", "0001 neg value", "sum", "NEG_0001_VALUE", "inr"), M("val_0006", "0006 neg value", "sum", "NEG_0006_VALUE", "inr"),
            M("ttl_val", "TTL neg value", "sum", "TTL_NEG_VALUE", "inr"), M("ttl_mrp", "TTL neg value (MRP)", "sum", "TTL_NEG_MRP_VALUE", "inr"),
            M("td_0001", "TD 0001 neg qty", "sum", "TD_NEG_0001_QTY"), M("td_0006", "TD 0006 neg qty", "sum", "TD_NEG_0006_QTY"),
            M("td_neg", "TD neg qty", "sum", "TD_NEG_QTY"), M("td_val", "TD neg value", "sum", "TD_NEG_VALUE", "inr"),
            M("prev_qty", "Previous day qty", "sum", "PREV_QTY"),
            # positive stock of the negative article in other SLOCs + in-transit to the store
            M("stk_0002", "0002 stk", "sum", "STK_0002"), M("stk_0003", "0003 stk", "sum", "STK_0003"),
            M("stk_0004", "0004 stk", "sum", "STK_0004"), M("stk_0005", "0005 stk", "sum", "STK_0005"),
            M("stk_0006", "0006 stk (+ve)", "sum", "STK_0006"), M("stk_0017", "0017 stk", "sum", "STK_0017"),
            M("stk_0009", "0009 stk", "sum", "STK_0009"), M("oth_stk", "TTL other SLOC stk", "sum", "OTH_SLOC_STK"),
            M("intransit", "In-transit qty", "sum", "INTRANSIT_QTY"),
            M("it_hub", "In-transit via hub", "sum", "INTRANSIT_VIA_HUB_QTY"),
            M("it_store", "In-transit to store", "sum", "INTRANSIT_TO_STORE_QTY"),
            M("it_hus", "In-transit HUs", "sum", "INTRANSIT_HUS"), M("mrp", "MRP", "max", "MRP", "inr"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "NEGATIVE INVENTORY REPORT (store 0001 / 0006)", "description": NOTE[:500],
          "source_object": "V2RETAIL.PULSE.V_CO_NEG_INV_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


OTH = ["stk_0002", "stk_0003", "stk_0004", "stk_0005", "stk_0006", "stk_0017", "stk_0009", "oth_stk",
       "intransit", "it_hub", "it_store"]
QTY = ["neg_0001", "neg_0006", "ttl_neg", "ttl_val", "td_0001", "td_0006", "td_neg", "td_val"]
NEG_FIRST = ("ttl_neg", "asc")   # most negative first


def dashboard():
    SL = [{"dim": d} for d in ("zone", "region", "rdc", "state", "plant_code", "sloc", "neg_status",
                               "seg", "div", "sub_div", "maj_cat", "mc_desc")]

    def kpis(p):
        ks = [("TTL neg qty", "ttl_neg"), ("TTL neg value", "ttl_val"), ("TD neg qty", "td_neg"), ("Stores", "stores")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=NEG_FIRST, typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    p1 = kpis("s") + [
        T("s1", "Zone wise negative lines", ["zone"], ["lines"], 0, 2, 4, 6, 10, None, "donut"),
        T("s2", "RDC wise negative lines", ["rdc"], ["lines"], 4, 2, 4, 6, 10, None, "donut"),
        T("s3", "SLOC wise negative lines", ["sloc"], ["lines"], 8, 2, 4, 6, 10, None, "donut"),
        T("s4", "Plant hierarchy (zone > region > RDC > state)", ["zone", "region", "rdc", "state"],
          ["stores", "arts", "new_neg", *QTY], 0, 8, 12, 8, 500),
        T("s5", "Store wise negative inventory", ["plant", "zone", "region", "rdc", "state"],
          ["arts", "new_neg", *QTY], 0, 16, 12, 12, 1000)]
    p2 = kpis("h") + [
        T("h1", "Product hierarchy (seg > div > sub div > maj cat)", ["seg", "div", "sub_div", "maj_cat"],
          ["stores", "arts", "new_neg", *QTY], 0, 2, 12, 10, 1000),
        T("h2", "MC wise", ["seg", "div", "mc", "mc_desc"], ["stores", "arts", "new_neg", *QTY], 0, 12, 12, 10, 2000),
        T("h3", "Store x MAJ CAT", ["plant_code", "rdc", "maj_cat"], ["arts", *QTY], 0, 22, 12, 10, 5000)]
    p3 = kpis("t") + [
        T("t1", "TD (today's new negative) - store wise", ["plant", "zone", "rdc"],
          ["td_lines", "new_neg", "td_0001", "td_0006", "td_neg", "td_val", "ttl_neg"], 0, 2, 12, 10, 1000, ("td_neg", "asc")),
        T("t2", "TD - store x article", ["plant_code", "sloc", "article", "article_desc", "maj_cat", "neg_status"],
          ["prev_qty", "td_neg", "td_val", "ttl_neg"], 0, 12, 12, 12, 5000, ("td_neg", "asc"))]
    p4 = kpis("a") + [
        T("a1", "Store x article negative (top 5000, full list in master export)",
          ["plant_code", "sloc", "article", "article_desc", "maj_cat", "neg_status"],
          ["mrp", "prev_qty", "ttl_neg", "ttl_val", "td_neg", *OTH], 0, 2, 12, 14, 5000)]
    pages = [{"id": "p1", "name": "Store wise", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Product hierarchy", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "TD new negative", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "Article wise", "slicers": SL, "visuals": p4}]
    for p in pages:
        compact_page(p)
    rep = {"name": "Negative inventory report", "category": "Inventory", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Store negative stock in SLOC 0001 / 0006 (SAP ET stock): TD (today's new) and TTL negative qty and value, product and plant hierarchy.",
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_neg_inv_dash.json")
    if os.path.exists(f):   # re-run: update the existing dashboard
        did = json.load(open(f))["id"]
        pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep)
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 900, "audience_roles": [],
                        "description": "Store negative stock (SLOC 0001 / 0006): TD and TTL negative qty and value with product and plant hierarchy."})
        print(r)
        fid = (r.get("data") or r)["id"]
    links = [("CO_NEG_INV_DASHBOARD", "Negative inventory report - Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE[:500], "layer": "central", "owner_dept": None,
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))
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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["sloc"], "measures": ["ttl_neg", "td_neg", "stores"],
                                                          "limit": 10})
    print("by sloc:", r.text[:600])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=3")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    print("folder", folder(d))
    test(d)
