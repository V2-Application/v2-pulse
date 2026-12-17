"""Register EXCESS STOCK (all stores) on V2Pulse, Reports tree=central, folder "Excess Stock" (user 18-11-2026).
Same numbers as the /ist "Excess (all stores)" tab (ZSTODO5 portal) at MAJ CAT level and MAJ CAT x SIZE level.
Data: PULSE.V_CO_EXCESS_MAJCAT / V_CO_EXCESS_MAJCAT_SZ (excess_stock_pulse_views.sql) over the daily IST tables
(IST_BGT_INPUT 14:00 IST, IST_EXCESS_GRID 14:45 IST). Run with env PE (emp code) / PP (V2 Parivar password)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "central"
FOLDER = "Excess Stock"
NOTE = ("Excess stock, all stores (SEG APP / GM / MKT), same rules as the IST portal Excess tab. Stock = SLoc 0001 + 0002; "
        "pipeline (in transit + RDC / hub pending + PTL) counts as own stock. Kept = MBQ + next 30 days sale plan "
        "(MBQ 0 category: higher of plan and last 30D actual; W/PW season: MBQ 0, keeps the plan). "
        "Excess (pickable) = MAX(MIN(stock + pipeline - kept, stock), 0). Size level: kept x budget size contribution; "
        "a size not in the grid = whole stock excess. MBQ 0 with no sale in 30D = dead stock, shown separately. Refreshed daily ~14:00 / 14:45 IST.")
TAGS = ["central", "excess", "stock", "store", "maj cat", "size", "ist"]
MASTERS = [
    ("co-excess-majcat", "EXCESS STOCK - Store x MAJ CAT", "V2RETAIL.PULSE.V_CO_EXCESS_MAJCAT", "EXCESS",
     "One row per store x major category in excess (or dead): stock 0001/0002, pipeline, MBQ, sale kept, excess, value, planned out in IST list."),
    ("co-excess-majcat-sz", "EXCESS STOCK - Store x MAJ CAT x SIZE", "V2RETAIL.PULSE.V_CO_EXCESS_MAJCAT_SZ", "EXCESS",
     "One row per store x major category x size in excess (or dead): size contribution, stock, pipeline, size target, excess, value, NOT IN GRID flag."),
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


COMMON_DIMS = [D("ZONE", "zone", "Zone", "Store"), D("REGION", "region", "Region", "Store"),
               D("ST_CD", "st_cd", "Store code", "Store"), D("STORE", "store", "Store", "Store"),
               D("SEG", "seg", "Segment", "Article"), D("DIV", "div", "Division", "Article"),
               D("SUB_DIV", "sub_div", "Sub division", "Article"), D("MAJ_CAT", "maj_cat", "Major category", "Article"),
               D("SEASON", "season", "Season", "Article"), D("NOTE", "note", "Note", "Excess")]
COMMON_MEAS = [M("stores", "Stores", "count_distinct", "ST_CD"), M("lines", "Lines in excess", "sum", "EXCESS_LINE"),
               M("s1", "0001", "sum", "S0001"), M("s2", "0002", "sum", "S0002"), M("stk", "Store stock (0001+0002)", "sum", "STOCK"),
               M("p_it", "In transit", "sum", "P_IT"), M("p_rdc", "RDC pending", "sum", "P_RDC"), M("p_hub", "Hub pending", "sum", "P_HUB"),
               M("p_ptl", "PTL", "sum", "P_PTL"), M("pipe", "Pipeline", "sum", "PIPE"), M("stk_pipe", "Stock + pipeline", "sum", "STK_PIPE"),
               M("ex_tot", "Total excess incl. pipeline", "sum", "EXCESS_TOTAL"), M("ex", "Excess in store (pickable)", "sum", "EXCESS"),
               M("ex_pipe", "Excess in pipeline", "sum", "EXCESS_IN_PIPE"), M("ex_val", "Excess value", "sum", "EXCESS_VALUE", "inr"),
               M("ex_ns", "Excess before 30D sale", "sum", "EXCESS_BEFORE_SALE"),
               M("dead", "Dead stock (MBQ 0, no sale 30D)", "sum", "DEAD_STOCK"), M("dead_val", "Dead stock value", "sum", "DEAD_VALUE", "inr"),
               dict(REFRESHED_MEAS)]

LEVELS = {
    "cat": dict(ds="co_excess_majcat", view="V2RETAIL.PULSE.V_CO_EXCESS_MAJCAT", file="pulse_excess_majcat_dash.json",
                name="Excess stock - MAJ CAT level", code="CO_EXCESS_MAJCAT_DASHBOARD",
                dims=COMMON_DIMS + [D("PLAN_SEASON", "plan_season", "Plan season", "Article"),
                                    D("EXCESS_SLAB", "slab", "Excess slab (pc)", "Excess")],
                meas=COMMON_MEAS + [M("mbq", "MBQ", "sum", "MBQ"), M("keep", "30D sale kept", "sum", "KEEP_SALE"),
                                    M("s30", "Sale last 30D", "sum", "SALE_L30D"), M("out", "Planned out (IST list)", "sum", "PLANNED_OUT"),
                                    M("left", "Excess left after IST", "sum", "EXCESS_LEFT")]),
    "sz": dict(ds="co_excess_majcat_sz", view="V2RETAIL.PULSE.V_CO_EXCESS_MAJCAT_SZ", file="pulse_excess_majcat_sz_dash.json",
               name="Excess stock - MAJ CAT x SIZE level", code="CO_EXCESS_MAJCAT_SZ_DASHBOARD",
               dims=COMMON_DIMS + [D("SZ", "sz", "Size", "Article"), D("MAJ_CAT_SZ", "maj_cat_sz", "Maj cat | size", "Article")],
               meas=COMMON_MEAS + [M("mbq_cont", "MBQ x size cont", "sum", "MBQ_X_CONT"), M("sz_keep", "Size sale kept", "sum", "SZ_SALE_KEPT"),
                                   M("sz_tgt", "Size target", "sum", "SZ_TARGET"), M("nig", "Excess not in grid", "sum", "EXCESS_NOT_IN_GRID"),
                                   M("cont", "Size contribution", "max", "SZ_CONT")]),
}


def dataset(L):
    ds = {"code": L["ds"], "name": L["name"], "description": NOTE[:500], "source_object": L["view"],
          "dimensions": L["dims"], "measures": L["meas"], "snapshot_dim": None, "scope_column": None, "status": "live",
          "audience_roles": [], "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{L['ds']}", ds))


def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("ex", "desc"), typ="table"):
    v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h, "limit": limit}
    if sort:
        v["sort"] = {"by": sort[0], "dir": sort[1]}
    return v


def kpis(p):
    ks = [("Excess in store (pickable)", "ex"), ("Excess value", "ex_val"), ("Total excess incl. pipeline", "ex_tot"),
          ("Dead stock (MBQ 0, no sale)", "dead")]
    return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0, "w": 3, "h": 2}
            for i, (t, m) in enumerate(ks)]


STOCK = ["stk", "pipe", "stk_pipe"]
EXC = ["ex_tot", "ex", "ex_pipe", "ex_val", "ex_ns", "dead"]


def pages(lvl):
    SL = [{"dim": d} for d in ("zone", "region", "st_cd", "seg", "div", "sub_div", "maj_cat", "season", "note")]
    if lvl == "cat":
        SL.append({"dim": "slab"})
        p1 = kpis("a") + [
            T("aseason", "Season wise summary", ["season"], ["stores", "lines", "stk", "pipe", "stk_pipe", "mbq", "keep", "ex_tot", "ex",
              "ex_pipe", "ex_val", "ex_ns", "dead", "dead_val", "out", "left"], 0, 2, 12, 5, 50),   # user 19-11-2026
            T("a4", "Store wise excess", ["store", "zone", "region"],
              ["lines", *STOCK, "mbq", *EXC, "out", "left"], 0, 7, 12, 12, 1000)]
        p2 = kpis("b") + [
            T("b1", "Product hierarchy (seg > div > sub div > maj cat)", ["seg", "div", "sub_div", "maj_cat", "season"],
              ["stores", "lines", *STOCK, "mbq", "keep", *EXC, "out", "left"], 0, 2, 12, 12, 1000)]
        p3 = kpis("c") + [
            T("c1", "Store x MAJ CAT (pick a store / maj cat; full list in master export)",
              ["st_cd", "zone", "seg", "div", "maj_cat", "season", "note"],
              ["s1", "s2", "stk", "p_it", "p_rdc", "p_hub", "p_ptl", "pipe", "mbq", "keep", "s30", "ex_tot", "ex", "ex_val",
               "ex_ns", "dead", "out", "left"], 0, 2, 12, 14, 5000)]
        return [{"id": "p1", "name": "Store wise", "slicers": SL, "visuals": p1},
                {"id": "p2", "name": "MAJ CAT wise", "slicers": SL, "visuals": p2},
                {"id": "p3", "name": "Store x MAJ CAT", "slicers": SL, "visuals": p3}]
    SL.insert(7, {"dim": "sz"})
    p1 = kpis("a") + [
        T("a1", "Size (excess qty)", ["sz"], ["ex"], 0, 2, 6, 6, 15, None, "donut"),
        T("a2", "In grid vs not in grid (excess qty)", ["note"], ["ex"], 6, 2, 6, 6, 10, None, "donut"),
        T("a3", "Store wise excess (size level)", ["store", "zone", "region"],
          ["lines", *STOCK, *EXC, "nig"], 0, 8, 12, 12, 1000)]
    p2 = kpis("b") + [
        T("b1", "MAJ CAT x SIZE", ["seg", "maj_cat", "season", "sz"],
          ["stores", "lines", *STOCK, "mbq_cont", "sz_keep", "sz_tgt", *EXC, "nig"], 0, 2, 12, 14, 5000)]
    p3 = kpis("c") + [
        T("c1", "Store x MAJ CAT x SIZE (pick a store / maj cat; full list in master export)",
          ["st_cd", "zone", "seg", "maj_cat", "sz", "note"],
          ["cont", "s1", "s2", "stk", "pipe", "stk_pipe", "mbq_cont", "sz_keep", "sz_tgt", "ex_tot", "ex", "ex_val", "ex_ns", "dead"],
          0, 2, 12, 14, 5000)]
    return [{"id": "p1", "name": "Store wise", "slicers": SL, "visuals": p1},
            {"id": "p2", "name": "MAJ CAT x SIZE", "slicers": SL, "visuals": p2},
            {"id": "p3", "name": "Store x MAJ CAT x SIZE", "slicers": SL, "visuals": p3}]


def dashboard(lvl):
    L = LEVELS[lvl]
    pg = pages(lvl)
    for p in pg:
        compact_page(p)
    rep = {"name": L["name"], "category": "Inventory", "visibility": "library", "status": "published", "dataset": L["ds"],
           "audience_roles": [], "description": "All-store excess stock (IST rules) at " + ("major category" if lvl == "cat" else "major category x size") + " level.",
           "definition": {"pages": pg}}
    f = os.path.join(HERE, L["file"])
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep)
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 945, "audience_roles": [],
                        "description": "All-store excess stock at major category and major category x size level (IST rules)."})
        print(r)
        fid = (r.get("data") or r)["id"]
    links = [(LEVELS[k]["code"], LEVELS[k]["name"] + " - Dashboard", f"{pulse.B}/reports/dynamic/{d}") for k, d in dash.items()]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc") for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE[:500], "layer": "central", "owner_dept": None,
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))
    return fid


def test(lvl, did):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{did}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": LEVELS[lvl]["ds"], "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    print(lvl, "visuals ok", ok, "fail", bad)


if __name__ == "__main__":
    masters()
    dash = {}
    for lvl, L in LEVELS.items():
        dataset(L)
        dash[lvl] = dashboard(lvl)
        print("dashboard", lvl, dash[lvl])
    print("folder", folder(dash))
    for lvl, d in dash.items():
        test(lvl, d)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=3")
        print("master", c, r.status_code, r.text[:150])
