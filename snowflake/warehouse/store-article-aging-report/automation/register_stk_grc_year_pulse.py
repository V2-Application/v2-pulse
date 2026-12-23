"""Register STORE STOCK x SEASON x GRC YEAR on V2Pulse, in the existing central folder "Store Article Aging (Non-Selling)".
Data: PULSE.V_CO_STK_GRC_YEAR / _STORE_SSN over GOLD.STORE_STK_SSN_GRC_YEAR (stk_grc_year_build.sql),
rebuilt by Snowflake task GOLD.TASK_STORE_STK_GRC_YEAR daily 07:45 IST. Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "central"
FOLDER_ID = "ff5ebedd-eb02-4f98-bf4a-036ca4ea14d0"
DS = "co_stk_grc_year"
NOTE = ("Store stock by season and GRC year: all trading articles in store SLOC 0001 (sales area; consumables/packaging/scrap excluded). "
        "Year = year of the FIRST GRC of the article at the store (MATDOC 101/305 receipt into SLOC 0001/0002; history from 25-12-2021, "
        "so 'NO GRC / BEFORE 2022' = older or no receipt). Stock-age year = current stock allotted to receipts newest first. "
        "Season from article master (Annual / Summer / Winter / Pre-Winter / Occasion / Seasonal). Snowflake only, refreshed daily 07:45 IST.")
TAGS = ["central", "aging", "season", "grc year", "store", "0001", "stock"]
MASTERS = [
    ("co-stk-grc-year-store-ssn", "STORE STOCK - Season x GRC year (store wise)", "V2RETAIL.PULSE.V_CO_STK_GRC_YEAR_STORE_SSN",
     "TOTAL_QTY", "One row per store x season: total 0001 stock and qty by first-GRC year 2026 / 2025 / 2024 / 2023 / 2022 / no GRC, plus stock-age years."),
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


def D(col, key, label, group):
    return {"col": col, "key": key, "type": "text", "group": group, "label": label}


def M(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


def dataset():
    dims = [D("ZONE", "zone", "Zone", "Plant"), D("REGION", "region", "Region", "Plant"), D("RDC", "rdc", "RDC", "Plant"),
            D("STATE", "state", "State", "Plant"), D("PLANT", "plant_code", "Store code", "Plant"),
            D("PLANT_DISP", "plant", "Store", "Plant"), D("STORE_STATUS", "store_status", "Store status", "Plant"),
            D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
            D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"),
            D("SEASON", "season", "Season", "Article"),
            D("FIRST_GRC_YEAR", "grc_year", "First GRC year (at store)", "GRC"),
            D("STOCK_AGE_YEAR", "age_year", "Stock age year (newest first)", "GRC")]
    meas = [M("stores", "Stores", "count_distinct", "PLANT"),
            M("stk", "Total stock qty (0001)", "sum", "STOCK_QTY"),
            M("y26", "2026", "sum", "Q_2026"), M("y25", "2025", "sum", "Q_2025"), M("y24", "2024", "sum", "Q_2024"),
            M("y23", "2023", "sum", "Q_2023"), M("y22", "2022", "sum", "Q_2022"), M("ynog", "No GRC / before 2022", "sum", "Q_NO_GRC"),
            M("a26", "Age 2026", "sum", "A_2026"), M("a25", "Age 2025", "sum", "A_2025"), M("a24", "Age 2024", "sum", "A_2024"),
            M("a2223", "Age 2022-23", "sum", "A_2022_23"), M("anog", "Age no GRC / before 2022", "sum", "A_NO_GRC"),
            M("val", "Stock value", "sum", "STOCK_VALUE", "inr"), M("mrp_val", "Stock MRP value", "sum", "STOCK_MRP_VALUE", "inr"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "STORE STOCK - season x GRC year", "description": NOTE[:500],
          "source_object": "V2RETAIL.PULSE.V_CO_STK_GRC_YEAR", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


YRS = ["stk", "y26", "y25", "y24", "y23", "y22", "ynog"]
AGE = ["stk", "a26", "a25", "a24", "a2223", "anog"]
TOP = ("stk", "desc")


def dashboard():
    SL = [{"dim": d} for d in ("zone", "region", "rdc", "state", "plant_code", "seg", "div", "maj_cat", "season", "grc_year")]

    def kpis(p):
        ks = [("Total stock qty", "stk"), ("First GRC 2026", "y26"), ("First GRC 2025", "y25"), ("First GRC 2024", "y24")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
                for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=TOP, typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    p1 = kpis("s") + [
        T("s1", "Season x first GRC year (pcs)", ["season"], YRS + ["val", "mrp_val"], 0, 2, 8, 6, 20),
        T("s2", "First GRC year (stock qty)", ["grc_year"], ["stk"], 8, 2, 4, 6, 10, None, "donut"),
        T("s3", "Store x season x first GRC year (pcs) - full list in master export", ["plant", "rdc", "season"],
          YRS + ["val"], 0, 8, 12, 14, 5000)]
    p2 = kpis("h") + [
        T("h1", "Plant hierarchy x season", ["zone", "region", "rdc", "season"], ["stores"] + YRS, 0, 2, 12, 10, 1000),
        T("h2", "Product hierarchy x season", ["seg", "div", "maj_cat", "season"], YRS + ["val"], 0, 12, 12, 10, 3000),
        T("h3", "Store x MAJ CAT x season", ["plant_code", "seg", "maj_cat", "season"], YRS, 0, 22, 12, 12, 5000)]
    p3 = kpis("a") + [
        T("a1", "Season x stock age year (stock allotted to receipts newest first)", ["season"], AGE, 0, 2, 12, 6, 20),
        T("a2", "Store x season x stock age year", ["plant", "rdc", "season"], AGE, 0, 8, 12, 14, 5000)]
    pages = [{"id": "p1", "name": "Store x Season x GRC year", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Hierarchy", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Stock age (newest first)", "slicers": SL, "visuals": p3}]
    for p in pages:
        compact_page(p)
    rep = {"name": "Store stock - season x GRC year", "category": "Inventory", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": "Store 0001 stock by season and year of first GRC at the store (2026 / 2025 / 2024 / ...).",
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_stk_grc_year_dash.json")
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
    links = [("CO_STK_GRC_YEAR_DASHBOARD", "Store stock - Season x GRC year (Dashboard)", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc") for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == FOLDER_ID}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE[:500], "layer": "central", "owner_dept": None,
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": code}))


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
    folder(d)
    test(d)
