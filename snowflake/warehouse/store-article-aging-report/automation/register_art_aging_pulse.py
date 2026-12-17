"""Register STORE ARTICLE AGING (non-selling) REPORT on V2Pulse (Reports > tree=central).
Top 500 APP + GM trading articles per store with the highest SLOC 0001 stock and NO sale in the last 30 days
(at store >= 30 days since last GRC), C-article flag (GOLD.C_ARTICLE), with aging (days since last GRC), last sale date / no-sale days, product and plant hierarchy.
Data: PULSE views over GOLD.STORE_ART_AGING_NOSALE (art_aging_pulse_views.sql), rebuilt by Snowflake task
GOLD.TASK_STORE_ART_AGING daily 07:30 IST. Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "central"
FOLDER = "Store Article Aging (Non-Selling)"
DS = "co_art_aging"
NOTE = ("Store article aging - non-selling: per store, the top 500 APP + GM trading articles with the highest stock in SLOC 0001 "
        "(sales area) that had NO sale in the last 30 days and have been at the store for at least 30 days (since last GRC). "
        "Rank 1 = highest stock qty. AGE DAYS = days since last GRC at the store (MATDOC 101/305 receipt into SLOC 0001/0002); NO SALE DAYS = days since last sale "
        "(never sold = since first GRC; sale history from 01-04-2025). Source Snowflake BRONZE.DAY_WISE_ST_VAR_STOCK / "
        "DAY_WISE_ST_VAR_SALE, refreshed daily 07:30 IST.")
TAGS = ["central", "aging", "non-selling", "store", "article", "0001", "slow moving"]
MASTERS = [
    ("co-art-aging-store", "STORE ARTICLE AGING - Store wise", "V2RETAIL.PULSE.V_CO_ART_AGING_STORE", "NOSALE_STOCK_QTY",
     "One row per store: total non-selling articles in store, top-500 stock qty / value / MRP value, APP / GM qty, never-sold qty, weighted age."),
    ("co-art-aging-detail", "STORE ARTICLE AGING - Top 500 article per store", "V2RETAIL.PULSE.V_CO_ART_AGING_DETAIL", "STOCK_QTY",
     "Store x article (top 500 per store by 0001 stock, no sale in last 30 days) with rank, hierarchy, MRP, stock, GRC dates, age, last sale, no-sale days, L90/L180 sale."),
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
            D("RANK_BAND", "rank_band", "Rank band", "Aging"), D("STORE_RANK", "rank", "Rank in store", "Aging"),
            D("AGING_SLAB", "aging_slab", "Aging slab (since last GRC)", "Aging"),
            D("NO_SALE_SLAB", "nosale_slab", "No-sale slab", "Aging"),
            D("FIRST_GRC_DATE", "first_grc", "First GRC (101/305)", "Aging"), D("LAST_GRC_DATE", "last_grc", "Last GRC (101/305)", "Aging"), D("GRC_SRC", "grc_src", "GRC date source", "Aging"),
            D("LAST_SALE_DATE", "last_sale", "Last sale", "Aging"), D("STOCK_DATE_TXT", "stock_date", "Stock date", "Aging"),
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"),
            D("MC_CODE", "mc", "MC code", "Article"), D("MC_DESC", "mc_desc", "MC description", "Article"),
            D("SEASON", "season", "Season", "Article"),
            D("GEN_ARTICLE", "gen_article", "Generic article", "Article"), D("GEN_ART_DESC", "gen_desc", "Generic description", "Article"),
            D("ARTICLE", "article", "Article", "Article"), D("ARTICLE_DESC", "article_desc", "Article description", "Article"),
            D("COLOR", "color", "Color", "Article"), D("SIZE", "size", "Size", "Article"),
            D("VENDOR_NAME", "vendor", "Vendor", "Article"),
            D("C_ARTICLE", "c_article", "C-article (as per C-article master)", "C-article"),
            D("C_ART_DISCOUNT", "c_disc", "C-article discount", "C-article"),
            D("C_ART_CAMPAIGN", "c_camp", "C-article campaign", "C-article"),
            D("C_ART_CREATED_ON", "c_created", "C-article created on", "C-article")]
    meas = [M("arts", "Articles", "sum", "ART_LINE"), M("stores", "Stores", "count_distinct", "PLANT"),
            M("stk", "Stock qty (0001)", "sum", "STOCK_QTY"), M("val", "Stock value", "sum", "STOCK_VALUE", "inr"),
            M("mrp_val", "Stock MRP value", "sum", "STOCK_MRP_VALUE", "inr"),
            M("age", "Age days (since last GRC)", "max", "AGE_DAYS"), M("avg_age", "Avg age days (since last GRC)", "avg", "AGE_DAYS"),
            M("nosale", "No-sale days (since last sale)", "max", "NO_SALE_DAYS"), M("avg_nosale", "Avg no-sale days (since last sale)", "avg", "NO_SALE_DAYS"),
            M("l90", "Sale L90 qty", "sum", "SALE_L90_QTY"), M("l180", "Sale L180 qty", "sum", "SALE_L180_QTY"),
            M("ltd", "Sale since Apr-25 qty", "sum", "SALE_SINCE_APR25_QTY"),
            M("st_nosale", "TTL non-selling articles in store", "max", "STORE_NOSALE_ARTICLES"),
            M("mrp", "MRP", "max", "MRP", "inr"), M("rank_m", "Rank", "min", "STORE_RANK"),
            M("c_arts", "C-articles", "sum", "C_ART_LINE"), M("c_stk", "C-article stock qty", "sum", "C_ART_STOCK_QTY"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "STORE ARTICLE AGING - non-selling top 500 per store", "description": NOTE[:500],
          "source_object": "V2RETAIL.PULSE.V_CO_ART_AGING_DETAIL", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


QTY = ["arts", "stk", "val", "mrp_val", "avg_age", "avg_nosale"]
TOP = ("stk", "desc")


def dashboard():
    SL = [{"dim": d} for d in ("zone", "region", "rdc", "state", "plant_code", "seg", "div", "sub_div", "maj_cat",
                               "aging_slab", "nosale_slab", "rank_band", "c_article")]

    def kpis(p):
        ks = [("Non-selling stock qty", "stk"), ("Stock value", "val"), ("Articles", "arts"), ("Stores", "stores")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=TOP, typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    p1 = kpis("s") + [
        T("s1", "No-sale slab (stock qty)", ["nosale_slab"], ["stk"], 0, 2, 4, 6, 10, None, "donut"),
        T("s2", "Aging slab since last GRC (stock qty)", ["aging_slab"], ["stk"], 4, 2, 4, 6, 10, None, "donut"),
        T("s3", "Segment (stock qty)", ["seg"], ["stk"], 8, 2, 4, 6, 10, None, "donut"),
        T("s4", "Plant hierarchy (zone > region > RDC > state)", ["zone", "region", "rdc", "state"],
          ["stores", *QTY], 0, 8, 12, 8, 500),
        T("s5", "Store wise non-selling stock", ["plant", "zone", "region", "rdc", "state"],
          ["st_nosale", *QTY, "c_arts", "c_stk"], 0, 16, 12, 12, 1000)]
    p2 = kpis("h") + [
        T("h1", "Product hierarchy (seg > div > sub div > maj cat)", ["seg", "div", "sub_div", "maj_cat"],
          ["stores", *QTY], 0, 2, 12, 10, 1000),
        T("h2", "MAJ CAT x no-sale slab", ["seg", "maj_cat", "nosale_slab"], ["stores", *QTY], 0, 12, 12, 10, 3000),
        T("h3", "Store x MAJ CAT", ["plant_code", "rdc", "seg", "maj_cat"], QTY, 0, 22, 12, 10, 5000)]
    p3 = kpis("a") + [
        T("a1", "Top 500 non-selling articles per store (pick a store; full list in master export)",
          ["plant_code", "rank", "seg", "maj_cat", "article", "article_desc", "color", "size", "last_grc", "last_sale",
           "nosale_slab", "c_article", "c_disc"],
          ["mrp", "stk", "val", "age", "nosale", "l90", "l180", "ltd"], 0, 2, 12, 14, 5000, ("rank_m", "asc"))]
    pages = [{"id": "p1", "name": "Store wise", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Product hierarchy", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Top 500 article per store", "slicers": SL, "visuals": p3}]
    for p in pages:
        compact_page(p)
    rep = {"name": "Store article aging (non-selling top 500)", "category": "Inventory", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Top 500 APP/GM articles per store with highest 0001 stock and no sale in the last 30 days, with aging and last sale.",
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_art_aging_dash.json")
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
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 940, "audience_roles": [],
                        "description": "Top 500 APP/GM articles per store with high 0001 stock and no sale in last 30 days, with aging."})
        print(r)
        fid = (r.get("data") or r)["id"]
    links = [("CO_ART_AGING_DASHBOARD", "Store article aging - Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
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
