"""Register C-ARTICLE REPORT on V2Pulse (Reports > tree=central): SAP ZDISC_ARTL C-article / discount article list
per plant with discount %, campaign, version, status and current store stock. Masters, BI dataset, dashboard,
folder + link reports. Data: PULSE views over GOLD.DT_C_ARTICLE (c_article_pulse_views.sql).
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  (small Last refreshed tile)

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "central"
FOLDER = "C-ARTICLE REPORT"
DS = "co_c_article"
NOTE = ("C-articles (discounted / clearance articles) per plant from SAP table ZDISC_ARTL: article, EAN, discount (DISPER: % when type PERCENTAGE, Rs when FLAT MRP), "
        "campaign type, discount type, version, serial no, flag (Y = active), created by/on, update date. "
        "Store stock = SLOC 0001, 0002, 0003, 0004, 0006, 0017 individually + TTL store stock (sum of these 6) of that article at that plant (latest daily stock). "
        "Source SAP PROD ZDISC_ARTL, full reload daily into Snowflake BRONZE.ZDISC_ARTL.")
TAGS = ["central", "c-article", "discount", "zdisc_artl", "all plants"]
MASTERS = [
    ("co-c-article-plant", "C-ARTICLE - Plant wise", "V2RETAIL.PULSE.V_CO_C_ARTICLE_PLANT", "C_ARTICLES",
     "One row per plant: C-articles, active / inactive, generic articles, versions, articles in stock, stock qty and value."),
    ("co-c-article-version", "C-ARTICLE - Version / campaign wise", "V2RETAIL.PULSE.V_CO_C_ARTICLE_VERSION", "CREATED_ON",
     "One row per upload version x campaign x discount: plants, C-articles, active, stock."),
    ("co-c-article-detail", "C-ARTICLE - Detail (plant x article)", "V2RETAIL.PULSE.V_CO_C_ARTICLE_DETAIL", "UPDATED_ON",
     "Plant x article x EAN with hierarchy, MRP, discount %, campaign, version, flag, created by/on, stock."),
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
    dims = [D("PLANT", "plant_code", "Plant code", "Plant"), D("PLANT_DISP", "plant", "Plant", "Plant"),
            D("PLANT_TYPE", "plant_type", "Plant type", "Plant"), D("ZONE", "zone", "Zone", "Plant"),
            D("STATUS", "status", "Status (flag)", "C-article"), D("CAMPAIGN_TYPE", "campaign", "Campaign type", "C-article"),
            D("DISCOUNT_TYPE", "disc_type", "Discount type", "C-article"), D("DISC_LABEL", "disc_pct", "Discount", "C-article"),
            D("VERSION", "version", "Version", "C-article"), D("SERIAL_NO", "serial", "Serial no", "C-article"),
            D("CREATED_BY", "created_by", "Created by", "C-article"), D("CREATED_ON_TXT", "created_on", "Created on", "C-article"),
            D("UPDATED_ON_TXT", "updated_on", "Updated on", "C-article"),
            D("UPDATED_ON_SORT", "upd_date", "Discount update date", "C-article"),   # 19-11-2026 slicer (sortable)
            D("UPDATED_MONTH", "upd_month", "Discount update month", "C-article"),
            {"col": "CREATED_ON", "key": "created_month", "type": "date", "grain": "month", "group": "C-article",
             "label": "Created month"},
            D("STOCK_STATUS", "stock_status", "Stock status", "Stock"),
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"),
            D("MC_CODE", "mc", "MC code", "Article"), D("MC_DESC", "mc_desc", "MC description", "Article"),
            D("SEASON", "season", "Season", "Article"),
            D("GEN_ARTICLE", "gen_article", "Generic article", "Article"), D("GEN_ART_DESC", "gen_desc", "Generic description", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("EAN", "ean", "EAN", "Article"),
            D("ARTICLE_DESC", "article_desc", "Article description", "Article"), D("COLOR", "color", "Color", "Article"),
            D("SIZE", "size", "Size", "Article"),
            D("SALE_DAY", "sale_day", "Sale date", "Sale"), D("SALE_TAG", "sale_tag", "Sale before/after C-tag", "Sale")]   # 19-11-2026
    meas = [M("lines", "C-articles", "sum", "LINE_CNT"), M("active", "Active", "sum", "ACTIVE_CNT"),
            M("in_stock", "Articles in stock", "sum", "IN_STOCK_CNT"),
            M("arts", "Distinct articles", "count_distinct", "ARTICLE"), M("gens", "Generic articles", "count_distinct", "GEN_ARTICLE"),
            M("plants", "Plants", "count_distinct", "PLANT"), M("versions", "Versions", "count_distinct", "VERSION"),
            M("stk_0001", "0001", "sum", "STK_0001"), M("stk_0002", "0002", "sum", "STK_0002"),
            M("stk_0003", "0003", "sum", "STK_0003"), M("stk_0004", "0004", "sum", "STK_0004"),
            M("stk_0006", "0006", "sum", "STK_0006"), M("stk_0017", "0017", "sum", "STK_0017"),
            M("stock_qty", "TTL store stock", "sum", "STOCK_QTY"), M("stock_value", "TTL stock value", "sum", "STOCK_VALUE", "inr"),
            M("stock_mrp", "Stock value (MRP)", "sum", "STOCK_MRP_VALUE", "inr"),
            M("disc_max", "Discount value (max)", "max", "DISC_VALUE"), M("mrp", "MRP", "max", "MRP", "inr"),
            M("sale_qty", "Sale qty (30D)", "sum", "SALE_QTY"), M("sale_value", "Sale value (30D)", "sum", "SALE_VALUE", "inr"),
            M("sale_disc", "Sale discount", "sum", "SALE_DISC_V", "inr"), M("sold_arts", "Articles sold", "count_distinct", "SOLD_KEY"),
            dict(REFRESHED_MEAS)]   # sale measures 19-11-2026; after re-running this script run add_sale_day.py for the day-wise visuals
    ds = {"code": DS, "name": "C-ARTICLE REPORT (ZDISC_ARTL)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_CO_C_ARTICLE_BI", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


# store stock columns: each SLOC + TTL (sum of the 6)
STOCK_MEAS = ["stk_0001", "stk_0002", "stk_0003", "stk_0004", "stk_0006", "stk_0017", "stock_qty"]


def dashboard():
    SL = [{"dim": d} for d in ("plant_type", "zone", "plant_code", "status", "campaign", "disc_pct", "version",
                               "stock_status", "upd_month", "upd_date", "seg", "div", "sub_div", "maj_cat", "mc_desc", "season")]

    def kpis(p):
        ks = [("C-articles", "lines"), ("Active", "active"), ("Plants", "plants"), ("TTL Qty", "stock_qty"),
              ("TTL Value", "stock_value")]   # user 19-11-2026: TTL qty + TTL value KPIs
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("lines", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    p1 = kpis("s") + [
        T("sseason", "Season wise TTL Qty & Value", ["season"], ["lines", "active", "stock_qty", "stock_value", "stock_mrp"],
          0, 2, 12, 5, 50, ("stock_qty", "desc")),   # user 19-11-2026
        T("s4", "Plant wise C-articles", ["plant", "plant_type", "zone"],
          ["lines", "active", "gens", "in_stock", *STOCK_MEAS, "stock_value", "versions"], 0, 7, 12, 10, 1000),
        T("s5", "Discount x campaign", ["disc_pct", "campaign", "disc_type"], ["plants", "lines", "active", *STOCK_MEAS],
          0, 17, 12, 6, 100)]
    p2 = kpis("v") + [
        T("v1", "Version / upload wise", ["version", "campaign", "created_by", "created_on"],
          ["plants", "lines", "active", "arts", *STOCK_MEAS, "disc_max"], 0, 2, 12, 10, 500, ("lines", "desc")),
        T("v2", "Created month wise", ["created_month"], ["plants", "lines", "active", *STOCK_MEAS], 0, 12, 12, 6, 100)]
    p3 = kpis("a") + [
        T("a1", "Product hierarchy", ["seg", "div", "sub_div", "maj_cat"], ["plants", "lines", "active", "gens", *STOCK_MEAS, "stock_value"],
          0, 2, 12, 8, 500),
        T("a2", "Plant x Article", ["plant_code", "article", "article_desc", "disc_pct"], ["lines", *STOCK_MEAS, "stock_value", "mrp"],
          0, 10, 12, 12, 5000, ("stock_qty", "desc"))]
    pages = [{"id": "p1", "name": "Plant wise", "slicers": SL, "visuals": p1},
             {"id": "p3", "name": "Article wise", "slicers": SL, "visuals": p3}]
    for p in pages:
        compact_page(p)
    rep = {"name": "C-ARTICLE REPORT Dashboard", "category": "Central", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "C-articles per plant (SAP ZDISC_ARTL) with discount %, campaign, version, status and store stock (SLOC 0001/0002/0003/0004/0006/0017 + TTL).",
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_c_article_dash.json")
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
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 930, "audience_roles": [],
                        "description": "C-articles (SAP ZDISC_ARTL) per plant with discount, campaign, version and stock."})
        fid = (r.get("data") or r)["id"]
    links = [("CO_C_ARTICLE_DASHBOARD", "C-ARTICLE REPORT Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "central", "owner_dept": None,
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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["status"], "measures": ["lines", "stock_qty"],
                                                          "limit": 10})
    print("by status:", r.text[:600])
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
