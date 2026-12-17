"""Add tab "GEN SIZE COUNT AND STOCK" to the RDC bin movement dashboard (user 2026-10-28): generic article, no of sizes
in stock, generic qty / value with product hierarchy. Dataset wm_rdc_bin_mvmt gets measures gen_count / gen_size_count
(view columns STOCK_GEN_KEY / STOCK_GEN_SIZE_KEY); full list as master wm-rdc-gen-size-stock (PULSE.V_WM_RDC_GEN_SIZE_STOCK)
linked in the folder. Patches the live definitions, re-runnable. Run with env PE / PP."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DASH = "52bab60b-6c3a-4ebb-8fc1-b52b9aea15ce"
DS = "wm_rdc_bin_mvmt"
FOLDER_ID = "1022dfd3-04dc-4d31-ad0b-1b663cf803d0"
MASTER = "wm-rdc-gen-size-stock"
PAGE = "GEN SIZE COUNT AND STOCK"
NOTE = ("Generic article wise stock in RDC pick bins (DH24 E01 / DW01 E03, excl. BLK / BLF): no of sizes in stock, "
        "variant articles, qty and value at closing, with product hierarchy. Size count = distinct sizes with closing "
        "stock (blank size counted as NA). Only generics with a vendor GRC this FY (from 01-04-2026); last GRC date, no of sizes and sizes received in that GRC shown. Refreshed 07:30 / 10:30 IST.")
NEW_DIMS = [("GEN_ONE_SIZE", "one_size", "Size (one-size generic)"),   # size when the generic has only one size
            # last current-FY vendor GRC of the generic (GOLD.RDC_GEN_LAST_GRC, user 28-10)
            ("CY_GRC", "cy_grc", "GRC this FY"), ("LAST_GRC_DATE", "last_grc_date", "Last GRC date"),
            ("LAST_GRC_DOC", "last_grc_doc", "Last GRC doc"), ("LAST_GRC_VENDOR", "last_grc_vendor", "Last GRC vendor"),
            ("LAST_GRC_SIZE_COUNT", "last_grc_size_count", "Last GRC no of sizes"),
            ("LAST_GRC_SIZES", "last_grc_sizes", "Last GRC sizes")]
NEW_MEAS = [{"key": "gen_count", "label": "Generics", "agg": "count_distinct", "col": "STOCK_GEN_KEY", "format": "num",
             "time_agg": "sum"},
            {"key": "gen_size_count", "label": "No of sizes", "agg": "count_distinct", "col": "STOCK_GEN_SIZE_KEY",
             "format": "num", "time_agg": "sum"},
            {"key": "gen_qty", "label": "Generic qty", "agg": "sum", "col": "GEN_CL_STK_QTY", "format": "num",
             "time_agg": "sum"},
            {"key": "gen_val", "label": "Generic value", "agg": "sum", "col": "GEN_CL_STK_VAL", "format": "inr",
             "time_agg": "sum"},
            # Pulse renders a 'link' measure as a View button -> Open in new tab
            {"key": "gen_full_list", "label": "Full list (all rows)", "agg": "max", "col": "GEN_FULL_LIST_URL",
             "format": "link", "time_agg": "last"}]


def dataset():
    ds = next(d for d in pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"] if d["code"] == DS)
    have = {m["key"] for m in ds["measures"]}
    ds["measures"] += [m for m in NEW_MEAS if m["key"] not in have]
    have_d = {d["key"] for d in ds["dimensions"]}
    for col, key, label in NEW_DIMS:
        if key not in have_d:
            ds["dimensions"].append({"col": col, "key": key, "type": "text", "group": "Article", "label": label})
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", body))


def dashboard():
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    body = {k: rep[k] for k in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
    body["definition"] = rep["definition"]
    pages = [p for p in body["definition"]["pages"] if p["id"] != "p5"]

    def K(i, title, m, x, w):
        return {"id": f"zk{i}", "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": 0, "w": w, "h": 3}

    def T(id, title, dims, meas, y, h, limit, sort):
        return {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": 0, "y": y, "w": 12,
                "h": h, "limit": limit, "sort": {"by": sort, "dir": "desc"}}

    vis = [K(0, "Generics", "gen_count", 0, 2), K(1, "No of sizes (gen x size)", "gen_size_count", 2, 2),
           K(2, "Generic qty", "gen_qty", 4, 2), K(3, "Generic value", "gen_val", 6, 2),
           {"id": "zlink", "type": "table", "title": "Full list download", "dims": [], "measures": ["gen_full_list"],
            "totals": False, "x": 8, "y": 0, "w": 2, "h": 3},
           {"id": "lastref_p5", "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"],
            "totals": False, "x": 10, "y": 0, "w": 2, "h": 3},
           T("z1", "Major category wise (seg > div > sub div > maj cat)",
             ["rdc_code", "segment", "division", "sub_division", "maj_cat"],
             ["gen_count", "gen_size_count", "articles", "gen_qty", "gen_val"], 3, 6, 3000, "gen_qty"),
           T("z2", "Generic article wise: no of sizes, qty, value (top 5000 by qty - all rows: Full list download card above)",
             ["rdc_code", "segment", "division", "sub_division", "maj_cat", "gen_art", "gen_art_desc", "one_size",
              "last_grc_date", "last_grc_size_count", "last_grc_sizes"],
             ["gen_size_count", "articles", "gen_qty", "gen_val"], 9, 10, 5000, "gen_qty")]
    sl = [{"dim": d} for d in ("rdc_code", "segment", "division", "sub_division", "maj_cat", "season", "mc", "gen_art", "one_size")]
    pages.append({"id": "p5", "name": PAGE, "slicers": sl, "visuals": vis})
    body["definition"]["pages"] = pages
    print(pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body))


def master():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    body = {"code": MASTER, "name": "RDC BIN MVMT - Generic size count & stock (full list)", "description": NOTE,
            "source_object": "V2RETAIL.PULSE.V_WM_RDC_GEN_SIZE_STOCK", "layer": "department", "owner_dept": "WAREHOUSE",
            "steward_name": "Anupam Singh", "sensitivity": "internal", "status": "live",
            "tags": ["warehouse", "rdc", "bin", "generic"], "refresh_note": NOTE, "scope_column": None,
            "audience_roles": [], "cache_seconds": 900, "default_sort": None}
    if MASTER not in existing:
        print(pulse.call("POST", "/api/v1/admin/masters", body))
    print(pulse.call("POST", f"/api/v1/admin/masters/{MASTER}/profile"))
    body["columns"] = pulse.call("GET", f"/api/v1/masters/{MASTER}")["data"]["columns"]
    body["default_sort"] = "GEN_QTY"
    print(pulse.call("PUT", f"/api/v1/admin/masters/{MASTER}", body))
    code = "WM_RDC_GEN_SIZE_STOCK"
    link = {"code": code, "name": "RDC BIN MVMT - Generic size count & stock (full list)", "description": NOTE,
            "layer": "department", "owner_dept": "WAREHOUSE", "kind": "link",
            "url": f"{pulse.B}/masters/view/{MASTER}?sort=GEN_QTY&dir=desc", "status": "live", "audience_roles": [],
            "tags": ["warehouse", "rdc", "bin", "generic"]}
    r = pulse.s.post(pulse.B + "/api/v1/admin/reports", json=link)
    print("link", r.status_code)
    if r.status_code == 200:
        print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": code}))


def test():
    rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
    p = next(p for p in rep["definition"]["pages"] if p["id"] == "p5")
    for v in p["visuals"]:
        b = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
        if v.get("sort"):
            b["sort"] = v["sort"]
        r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=b)
        print(v["id"], r.status_code, r.text[:300])
    print("pages:", [p["name"] for p in rep["definition"]["pages"]])
    r = pulse.s.get(pulse.B + f"/api/v1/masters/{MASTER}/rows?limit=2")
    print("master", r.status_code, r.text[:300])


if __name__ == "__main__":
    dataset()
    dashboard()
    master()
    test()
