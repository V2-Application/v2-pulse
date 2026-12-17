"""Register INTER STORE TRANSFER on V2Pulse (Reports > tree=central): masters, BI dataset, dashboard (slicers from / to
store, major category, division, zone, small Last refreshed tile), folder + link reports. Data: PULSE.V_CO_IST_* over
PULSE.SIM_REBALANCING_LIST (Pulse team's store-to-store rebalancing engine, planned /simulation chip "Stock rebalancing";
the /simulation page itself is server-coded and cannot take a new tab through the API). Views: ist_pulse_views.sql.
Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "central"
FOLDER = "Inter Store Transfer"
DS = "co_inter_store_transfer"
NOTE = ("Suggested store-to-store transfers by major category, from stores with stock above MBQ (excess) to the "
        "nearest stores below MBQ (short). MBQ = budget display qty (BRONZE.BUDGET_SALE_BGT_A_DISP_RAM_SIR "
        "FINAL_AUTO_DISP_Q). Rules: same major category, max 150 km, sending store keeps MBQ + next 30 days plan "
        "sale, short store = MBQ - stock - pipeline (in transit, RDC/hub pending, PTL), nearest short store filled "
        "completely before the next, operating stores only, transfers of 10 pcs or "
        "more. Stock = SLoc 0001+0002+0006+0017 (split shown). Built by ist_nearest_first.py.")
TAGS = ["central", "inter store transfer", "rebalancing", "mbq", "excess", "short"]
MASTERS = [
    ("co-ist-transfer", "INTER STORE TRANSFER - Transfer list", "V2RETAIL.PULSE.V_CO_IST_TRANSFER", "QTY",
     "One row per suggested transfer: from store, to store, major category, km, qty, both stores' MBQ / stock, "
     "value, extra sale."),
    ("co-ist-donor", "INTER STORE TRANSFER - Excess stores (donor)", "V2RETAIL.PULSE.V_CO_IST_DONOR", "QTY_OUT",
     "One row per excess store x major category: MBQ, stock, excess over MBQ, qty to send, excess left, receiving "
     "stores with km."),
    ("co-ist-receiver", "INTER STORE TRANSFER - Short stores (receiver)", "V2RETAIL.PULSE.V_CO_IST_RECEIVER", "QTY_IN",
     "One row per short store x major category: MBQ, stock, short to MBQ, qty to receive, short left, donor stores "
     "with km."),
    ("co-ist-article", "INTER STORE TRANSFER - Article list", "V2RETAIL.PULSE.V_CO_IST_ARTICLE", "QTY",
     "One row per transfer line x article (ist_article_split.py, 14:30 IST): the sending store's articles to pick. "
     "Per sending store x category the nearest line picks first: 1) generic article not sold at the sending store in "
     "30 days but sold at the receiving store, 2) not sold at the sending store, 3) slowest at the sending store; then "
     "receiving store's best seller, biggest stock; article sent whole unless the line needs less."),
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
    dims = [D("FROM_ST_CD", "from_cd", "From store code", "From (excess)"),
            D("FROM_STORE", "from_store", "From store", "From (excess)"),
            D("FROM_ZONE", "from_zone", "From zone", "From (excess)"),
            D("FROM_REGION", "from_region", "From region", "From (excess)"),
            D("TO_ST_CD", "to_cd", "To store code", "To (short)"), D("TO_STORE", "to_store", "To store", "To (short)"),
            D("TO_ZONE", "to_zone", "To zone", "To (short)"), D("TO_REGION", "to_region", "To region", "To (short)"),
            D("ZONE_MATCH", "zone_match", "Same / cross zone", "Route"),
            D("CLUSTER_MATCH", "cluster_match", "Same / other cluster", "Route"),
            D("KM_BAND", "km_band", "Distance band", "Route"), D("KM", "km", "KM", "Route"),
            D("SEG", "seg", "Segment", "Category"), D("DIV", "div", "Division", "Category"),
            D("SUB_DIV", "sub_div", "Sub division", "Category"), D("MAJ_CAT", "maj_cat", "Major category", "Category"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Refresh")]
    meas = [M("units", "Qty", "sum", "QTY"), M("value", "Stock value", "sum", "STOCK_VALUE", "inr"),
            M("extra", "Extra sale 30D", "sum", "EXTRA_SALE_30D", "inr"), M("transfers", "Transfers", "count", "QTY"),
            M("donors", "Excess stores", "count_distinct", "FROM_ST_CD"),
            M("receivers", "Short stores", "count_distinct", "TO_ST_CD"),
            M("cats", "Major categories", "count_distinct", "MAJ_CAT"), M("avg_km", "Avg km", "avg", "KM"),
            M("from_excess", "From excess", "max", "FROM_EXCESS"), M("to_short", "To short", "max", "TO_SHORT"),
            M("from_stock", "From stock", "max", "FROM_STOCK"), M("from_mbq", "From MBQ", "max", "FROM_MBQ"),
            M("to_stock", "To stock", "max", "TO_STOCK"), M("to_mbq", "To MBQ", "max", "TO_MBQ"),
            M("from_s1", "From stock 0001", "max", "FROM_STOCK_0001"), M("from_s2", "From stock 0002", "max", "FROM_STOCK_0002"),
            M("from_s6", "From stock 0006", "max", "FROM_STOCK_0006"), M("from_s17", "From stock 0017", "max", "FROM_STOCK_0017"),
            M("to_s1", "To stock 0001", "max", "TO_STOCK_0001"), M("to_s2", "To stock 0002", "max", "TO_STOCK_0002"),
            M("to_s6", "To stock 0006", "max", "TO_STOCK_0006"), M("to_s17", "To stock 0017", "max", "TO_STOCK_0017"),
            M("to_pipe", "To pipeline", "max", "TO_PIPELINE"), M("to_pit", "To in transit", "max", "TO_PIPE_INTRANSIT"),
            M("to_prdc", "To RDC pending", "max", "TO_PIPE_RDC_PRD"), M("to_phub", "To hub pending", "max", "TO_PIPE_HUB_PRD"),
            M("to_pptl", "To PTL", "max", "TO_PIPE_PTL"),
            M("from_sale30", "From 30D plan sale", "max", "FROM_SALE_30D"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "INTER STORE TRANSFER (transfer lines)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_CO_IST_TRANSFER", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("from_cd", "to_cd", "maj_cat", "div", "from_zone", "from_region")]

    def kpis(p):
        ks = [("Qty to transfer", "units"), ("Stock value", "value"), ("Extra sale 30D", "extra"),
              ("Transfers", "transfers")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3,
                 "h": 2} for i, (t, m) in enumerate(ks)]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("units", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    std = ["units", "value", "extra", "transfers", "donors", "receivers"]
    p1 = kpis("s") + [
        T("s1", "Distance band (qty)", ["km_band"], ["units"], 0, 2, 4, 6, 10, None, "donut"),
        T("s2", "Segment (qty)", ["seg"], ["units"], 4, 2, 4, 6, 10, None, "donut"),
        T("s3", "Same / cross zone (qty)", ["zone_match"], ["units"], 8, 2, 4, 6, 10, None, "donut"),
        T("s4", "Division wise", ["seg", "div"], std + ["cats", "avg_km"], 0, 8, 12, 7, 200),
        T("s5", "Major category wise", ["div", "maj_cat"], std + ["avg_km"], 0, 15, 12, 9, 1000),
        T("s6", "Zone to zone", ["from_zone", "to_zone"], std, 0, 24, 12, 5, 100)]
    p2 = kpis("t") + [
        T("t1", "Transfer list - nearest first (excess store > short store)", ["from_store", "maj_cat", "to_store", "km"],
          ["units", "from_stock", "from_s1", "from_s2", "from_s6", "from_s17", "from_mbq", "from_sale30", "from_excess", "to_stock", "to_s1", "to_s2", "to_s6", "to_s17", "to_pipe",
           "to_pit", "to_prdc", "to_phub", "to_mbq", "to_short"],   # portal max 20 measures per visual (PTL on Short stores tab)
          0, 2, 12, 14, 5000, ("km", "asc"))]
    p3 = kpis("d") + [
        T("d1", "Excess stores - what each store sends", ["from_store", "maj_cat"],
          ["from_stock", "from_s1", "from_s2", "from_s6", "from_s17", "from_mbq", "from_sale30", "from_excess", "units",
           "receivers", "avg_km", "value"],
          0, 2, 12, 8, 5000),
        T("d2", "Excess store x major category > receiving stores", ["from_cd", "maj_cat", "to_store", "km"],
          ["units", "to_stock", "to_pipe", "to_mbq", "to_short"], 0, 10, 12, 10, 5000, ("km", "asc"))]
    p4 = kpis("r") + [
        T("r1", "Short stores - what each store gets", ["to_store", "maj_cat"],
          ["to_stock", "to_s1", "to_s2", "to_s6", "to_s17", "to_pipe", "to_pit", "to_prdc", "to_phub", "to_pptl", "to_mbq",
           "to_short", "units", "donors", "avg_km", "extra"], 0, 2, 12, 8, 5000),
        T("r2", "Short store x major category < donor stores", ["to_cd", "maj_cat", "from_store", "km"],
          ["units", "from_stock", "from_mbq", "from_sale30", "from_excess"], 0, 10, 12, 10, 5000, ("km", "asc"))]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL, "visuals": p1},
             {"id": "p2", "name": "Transfer list", "slicers": SL, "visuals": p2},
             {"id": "p3", "name": "Excess stores (send)", "slicers": SL, "visuals": p3},
             {"id": "p4", "name": "Short stores (receive)", "slicers": SL, "visuals": p4}]
    for p in pages:
        compact_page(p)
    rep = {"name": "INTER STORE TRANSFER Dashboard", "category": "Central", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("Excess to short store transfers by major category, nearest store first. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_ist_dash.json")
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
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 920, "audience_roles": [],
                        "description": "Store-to-store stock transfer suggestions: excess stores (above MBQ) to the "
                                       "nearest short stores (below MBQ), major category wise."})
        fid = (r.get("data") or r)["id"]
    links = [("CO_IST_DASHBOARD", "INTER STORE TRANSFER Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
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
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={
        "dataset": DS, "dims": ["from_cd", "to_store", "km"], "measures": ["units", "from_excess"], "limit": 20,
        "filters": [{"op": "in", "dim": "maj_cat", "values": ["M_JEANS"]}], "sort": {"by": "units", "dir": "desc"}})
    print("M_JEANS sample:", r.text[:700])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    if sys.argv[1:] == ["--masters-folder"]:   # masters + folder links only, dashboard untouched
        masters()
        print("folder", folder(json.load(open(os.path.join(HERE, "pulse_ist_dash.json")))["id"]))
        sys.exit()
    masters()
    dataset()
    d = dashboard()
    print("folder", folder(d))
    print("dashboard", d)
    test(d)
