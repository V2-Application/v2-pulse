"""Register ARTICLE CREATION vs MAJ_CAT GRID on V2Pulse (Reports > dept:SOURCING > PO PEND): masters, BI dataset,
dashboard, link reports in the folder. Same pattern as GE GRC PENDING. Run with env PE / PP (password never stored)."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\GE GRC PENDING REPORT\automation")
import pulse  # noqa: E402

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:SOURCING"
FOLDER_ID = "fdeb1fea-e177-4634-a1fb-d3407c0c33b5"   # SOURCING > PO PEND
DS = "src_art_grid_check"
NOTE = ("GAP between the Article Creation portal FG major category grid value master (+ size master, sizes per MAJ_CAT) "
        "and the grid values given on generic articles created in SAP since 01-04-2026: a value not maintained in the "
        "MAJ_CAT's grid (e.g. grid has STP, article given V_STP), a grid with no values maintained, or no grid attribute "
        "given at all. Only gaps are shown. Created by = portal approver (else uploader), else SAP user. B- body MAJ_CATs "
        "use the grid of the base MAJ_CAT. Portal pulled 07:45/11:45/15:45/19:45, report rebuilt 08/12/16/20 IST.")
TAGS = ["sourcing", "article creation", "mdm", "grid", "gap"]
MASTERS = [
    ("src-art-grid-gap", "ARTICLE GRID GAP - Article details", "V2RETAIL.PULSE.V_SRC_ART_GRID_GAP", "CREATE_DATE",
     "Gen article x grid whose value is not in the portal FG MAJ_CAT grid master, with the grid values allowed."),
    ("src-majcat-grid-vs-actual", "ARTICLE GRID GAP - MAJ_CAT x grid x value", "V2RETAIL.PULSE.V_SRC_MAJCAT_GRID_VS_ACTUAL",
     "GEN_ARTICLES_FY", "MAJ_CAT x grid x value given that is not in the portal grid master: gen articles (FY, MTD, "
                        "last 30 days), first / last created, created by."),
    ("src-art-creation-daily", "ARTICLE CREATION - Day wise (creator x MAJ_CAT)", "V2RETAIL.PULSE.V_SRC_ART_CREATION_DAILY",
     "CREATE_DATE", "Create date x created by x MAJ_CAT: gen articles, variants, gen articles with a grid gap."),
    ("majcat-grid-master", "FG MAJ_CAT GRID MASTER - portal (reference)", "V2RETAIL.PULSE.V_MST_MAJCAT_GRID_MASTER", "MAJ_CAT",
     "Article Creation portal FG major category grid value master + size master (MJ_SZ): every MAJ_CAT x grid x allowed "
     "value, with hierarchy. Information only."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in MASTERS:
        body = {"code": code, "name": name, "description": (desc + " " + NOTE)[:1000], "source_object": src,
                "layer": "department", "owner_dept": "SOURCING", "steward_name": "Anupam Singh",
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


def M(key, label, agg, col, fmt="num", **kw):
    m = {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}
    m.update(kw)
    return m


def dataset():
    dims = [D("CREATE_DATE_TXT", "create_date", "Create date", "Article"),
            {"col": "CREATE_DATE", "key": "create_month", "type": "date", "grain": "month", "group": "Article",
             "label": "Create month"},
            D("CREATED_BY_NAME", "created_by", "Created by", "Article"),
            D("APPROVED_BY", "approved_by", "Approved by (portal)", "Article"),
            D("UPLOADED_BY", "uploaded_by", "Uploaded by (portal)", "Article"),
            D("CREATED_BY", "sap_user", "SAP user", "Article"), D("ARTICLE_KIND", "kind", "Article kind", "Article"),
            D("GEN_ARTICLE", "gen_article", "Gen article", "Article"),
            D("GEN_ARTICLE_DESC", "gen_desc", "Gen article desc", "Article"),
            D("VENDOR_CODE", "vendor", "Vendor code", "Article"), D("VENDOR_NAME", "vendor_name", "Vendor", "Article"),
            D("RANGE_SEGMENT", "rng_seg", "Range segment", "Article"),
            D("SEG", "seg", "Segment", "Hierarchy"), D("DIV", "div", "Division", "Hierarchy"),
            D("SUB_DIV", "sub_div", "Sub division", "Hierarchy"), D("MAJ_CAT", "maj_cat", "MAJ CAT", "Hierarchy"),
            D("GRID_GROUP", "grid_group", "Grid group", "Grid"), D("ATTRIBUTE", "attribute", "Grid / attribute", "Grid"),
            D("GIVEN_VALUE", "given_value", "Actual grid value (article)", "Grid"), D("STATUS", "status", "Grid status", "Grid"),
            D("GRID_VALUES", "grid_values", "Budget grid value (master)", "Grid"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Article")]
    meas = [M("gen_gap", "Gen articles with gap", "count_distinct", "GEN_ARTICLE"),
            M("gap_lines", "Gap lines", "sum", "GAP_F"),
            M("values", "Values not in grid", "count_distinct", "GIVEN_VALUE"),
            M("creators", "Creators", "count_distinct", "CREATED_BY_NAME"),
            M("majcats", "MAJ CATs", "count_distinct", "MAJ_CAT"),
            M("grids", "Grids", "count_distinct", "ATTRIBUTE"),
            dict(REFRESHED_MEAS)]
    ds = {"code": DS, "name": "ARTICLE GRID GAP (portal FG grid master vs created)", "description": NOTE,
          "source_object": "V2RETAIL.PULSE.V_BI_SRC_ART_GRID_CHECK", "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def dashboard():
    SL = [{"dim": d} for d in ("create_date", "created_by", "sap_user", "kind", "seg", "div", "sub_div", "maj_cat",
                               "grid_group", "attribute", "status")]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("gap_lines", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        ks = [("Gen articles with gap", "gen_gap"), ("Gap lines", "gap_lines"), ("MAJ CATs", "majcats"),
              ("Grids", "grids"), ("Creators", "creators")]
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0,
                 "w": 2, "h": 2} for i, (t, m) in enumerate(ks)]

    std = ["gen_gap", "gap_lines", "grids"]
    p1 = top("s") + [
        T("s1", "Gap by created by", ["created_by"], std, 0, 2, 4, 5, 200),
        T("s2", "Gap by grid", ["attribute"], ["gap_lines", "gen_gap"], 4, 2, 4, 5, 100),
        T("s3", "Gap type", ["status"], ["gap_lines", "gen_gap"], 8, 2, 4, 5, 10),
        T("s4", "Day wise x created by", ["create_date", "created_by"], std, 0, 7, 12, 6, 2000, ("create_date", "desc"))]
    p2 = top("g") + [
        T("g1", "MAJ CAT x grid - value given not in master", ["maj_cat", "attribute", "given_value", "grid_values"],
          ["gen_gap"], 0, 2, 12, 8, 5000, ("gen_gap", "desc")),
        T("g2", "MAJ CAT wise", ["div", "sub_div", "maj_cat"], std, 0, 10, 12, 6, 1000)]
    p3 = top("c") + [
        T("c1", "Created by x grid", ["created_by", "attribute", "status"], ["gap_lines", "gen_gap"], 0, 2, 12, 7, 3000),
        T("c2", "Created by x MAJ CAT", ["created_by", "maj_cat"], std, 0, 9, 12, 7, 3000)]
    p4 = top("a") + [
        T("a1", "Article gap details - budget vs actual grid value",
          ["create_date", "created_by", "gen_article", "maj_cat", "attribute", "given_value", "status", "grid_values"],
          ["gap_lines"], 0, 2, 12, 9, 5000, ("create_date", "desc")),
        T("a2", "Article - who created", ["create_date", "gen_article", "gen_desc", "approved_by", "uploaded_by",
                                          "sap_user", "vendor_name"], ["gap_lines"], 0, 11, 12, 7, 5000,
          ("create_date", "desc"))]
    pages = [{"id": "p1", "name": "Gap summary", "slicers": [{"dim": "create_month"}] + SL, "visuals": p1},
             {"id": "p2", "name": "MAJ CAT x grid gap", "slicers": [{"dim": "create_month"}] + SL +
              [{"dim": "given_value"}], "visuals": p2},
             {"id": "p3", "name": "Creator wise gap", "slicers": [{"dim": "create_month"}] + SL, "visuals": p3},
             {"id": "p4", "name": "Article gap details", "slicers": [{"dim": "create_month"}] + SL +
              [{"dim": "gen_article"}, {"dim": "vendor_name"}, {"dim": "given_value"}], "visuals": p4}]
    for pg in pages:
        compact_page(pg)
    rep = {"name": "ARTICLE GRID GAP Dashboard", "category": "Sourcing", "visibility": "library",
           "status": "published", "dataset": DS, "audience_roles": [],
           "description": ("Only gaps: grid values given on created articles that are not in the portal FG MAJ_CAT grid master. " + NOTE)[:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, "pulse_art_creation_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        r = pulse.s.put(f"{pulse.B}/api/v1/bi/reports/{did}", json=rep)
        print("PUT dashboard", r.status_code, r.text[:300])
        r.raise_for_status()
        return did
    r = pulse.s.post(f"{pulse.B}/api/v1/bi/reports", json=rep)
    print("POST dashboard", r.status_code, r.text[:300])
    r.raise_for_status()
    did = r.json()["data"]["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    links = [("SRC_ART_CREATION_GRID_DASHBOARD", "ARTICLE GRID GAP Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    links += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir={'asc' if s == 'MAJ_CAT' else 'desc'}")
              for c, n, _, s, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == FOLDER_ID}
    for n, (code, name, url) in enumerate(links):
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "SOURCING",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items",
                             {"kind": "report", "report_code": code, "sort_order": (n + 1) * 10}))


def test(dash_id):
    rep = pulse.s.get(f"{pulse.B}/api/v1/bi/reports/{dash_id}").json()["data"]
    ok = bad = 0
    for p in rep["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print("FAIL", p["name"], v["id"], r.text[:300])
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": ["created_by"],
                                                          "measures": ["gen_gap", "gap_lines", "grids"], "limit": 20})
    print("by creator:", r.json()["data"]["rows"])
    print("visuals ok", ok, "fail", bad)
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=2")
        print("master", c, r.status_code, r.text[:150])


if __name__ == "__main__":
    masters()
    dataset()
    d = dashboard()
    folder(d)
    print("dashboard", f"{pulse.B}/reports/dynamic/{d}")
    test(d)
