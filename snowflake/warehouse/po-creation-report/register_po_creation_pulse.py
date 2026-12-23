"""DAILY PO CREATION + GAP dashboard on V2Pulse (user 2026-11-10, Snowflake only).
GOLD.PO_CREATION_DAILY (task GOLD.TASK_PO_CREATION_DAILY 08/11/14/17/20 IST) -> PULSE.V_MDM_PO_CREATION_DAILY
(po_creation_pulse_view.sql). Master + BI dataset + 6-page dashboard, linked in custom:mdm > GAP REPORT > PO Raising.
Run with env PE / PP. Re-runnable (updates the same dashboard)."""
import json, os
import pulse

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER_ID, TREE = "bfa4bf75-e7bc-45ee-a4ef-e36235ce0e73", "custom:mdm"
DS, MASTER, SRC = "mdm_po_creation_daily", "mdm-po-creation-daily", "V2RETAIL.PULSE.V_MDM_PO_CREATION_DAILY"
NOTE = ("Vendor merchandise POs (ZMNB/ZMNT) created since 01-04-2026 (SAP creation date), deleted POs/lines excluded, "
        "from the Snowflake SAP copy. MD % = 1 - per pc cost (net price) / MRP. Gaps: MD <20%, MD >50%; DUPLICATE = same "
        "generic article + same colour + same site + same delivery month in more than one PO; BACK DATE = delivery date earlier than "
        "PO creation date (Back date page: open POs, pending qty > 0, whose delivery date has passed). VV article PO tab = open PO lines (pending qty > 0) of articles tagged VV (villain: sale PSF 26-50% of MAJ CAT) in the MRDC report today. Vendor AARKEY RETAIL PRIVATE LIMITED excluded. TD = today (IST). Refreshes 08/11/14/17/20 IST.")
TAGS = ["mdm", "po", "gap", "markdown", "sourcing"]


def D(col, key, label, group="PO", typ="text", grain=None):
    d = {"col": col, "key": key, "type": typ, "group": group, "label": label}
    if grain:
        d["grain"] = grain
    return d


def M(key, label, agg, col, fmt="num", ta="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": ta}


DIMS = [D("PO_DAY", "po_day", "PO date"), D("PO_DATE", "po_month", "PO month", typ="date", grain="month"),
        D("PO_MONTH", "po_mon", "PO month (list)"),
        D("DAY_FLAG", "day_flag", "Day (TD/YD/MTD)"), D("PO_NUMBER", "po_number", "PO number"),
        D("PO_TYPE", "po_type", "PO type"), D("PO_RELEASE", "po_release", "Release"),
        D("VENDOR_CODE", "vendor_code", "Vendor code", "Vendor"), D("VENDOR_NAME", "vendor_name", "Vendor name", "Vendor"),
        D("VENDOR_CITY", "vendor_city", "Vendor city", "Vendor"), D("PLANT", "plant", "Site"),
        D("SEG", "seg", "SEG", "Hierarchy"), D("DIV", "div", "DIV", "Hierarchy"),
        D("SUB_DIV", "sub_div", "SUB DIV", "Hierarchy"), D("MAJ_CAT", "maj_cat", "MAJ CAT", "Hierarchy"),
        D("GEN_ART", "gen_art", "Generic article", "Article"), D("GEN_ART_DESC", "gen_art_desc", "Generic desc", "Article"),
        D("COLOR", "color", "Colour", "Article"),
        D("ARTICLE", "article", "Variant article", "Article"), D("DELIVERY_DAY", "delivery_date", "Delivery date"),
        D("DELIVERY_MONTH", "delivery_month", "Delivery month"), D("MRP_TXT", "mrp", "MRP", "Article"),
        D("COST_TXT", "cost", "Per pc cost", "Article"), D("MD_PCT_TXT", "md_pct", "MD %", "Gap"),
        D("MD_BUCKET", "md_bucket", "MD bucket", "Gap"), D("DUP_FLAG", "dup_flag", "Duplicate", "Gap"),
        D("DUP_PO_LIST", "dup_po_list", "Duplicate POs", "Gap"), D("BACKDATE_FLAG", "backdate_flag", "Back date", "Gap"),
        D("ARTICLE_HV", "article_hv", "MRDC H/V tag", "Gap"),
        D("PO_OPEN", "po_open", "Open / closed", "Gap"), D("OVERDUE_FLAG", "overdue_flag", "Overdue", "Gap"),
        D("LAST_REFRESHED", "last_refreshed", "Last refreshed")]
MEAS = [M("pos", "POs", "count_distinct", "PO_NUMBER"), M("qty", "PO qty", "sum", "QTY"),
        M("val", "PO value", "sum", "PO_VALUE", "inr"), M("mrp_val", "PO MRP value", "sum", "PO_MRP_VALUE", "inr"),
        M("lines", "Lines", "count", "PO_ITEM"), M("vendors", "Vendors", "count_distinct", "VENDOR_CODE"),
        M("pos_lt20", "POs MD <20%", "count_distinct", "PO_LT20"), M("qty_lt20", "Qty MD <20%", "sum", "QTY_LT20"),
        M("val_lt20", "Value MD <20%", "sum", "VAL_LT20", "inr"),
        M("pos_gt50", "POs MD >50%", "count_distinct", "PO_GT50"), M("qty_gt50", "Qty MD >50%", "sum", "QTY_GT50"),
        M("val_gt50", "Value MD >50%", "sum", "VAL_GT50", "inr"),
        M("pos_dup", "Duplicate POs", "count_distinct", "PO_DUP"), M("qty_dup", "Duplicate qty", "sum", "QTY_DUP"),
        M("val_dup", "Duplicate value", "sum", "VAL_DUP", "inr"),
        M("pos_bd", "Back-date POs", "count_distinct", "PO_BACKDT"), M("qty_bd", "Back-date qty", "sum", "QTY_BACKDT"),
        M("val_bd", "Back-date value", "sum", "VAL_BACKDT", "inr"),
        M("pos_td", "TD POs", "count_distinct", "PO_TD"), M("qty_td", "TD qty", "sum", "QTY_TD"),
        M("val_td", "TD value", "sum", "VAL_TD", "inr"),
        M("pos_vv", "POs with VV article", "count_distinct", "PO_VV"), M("qty_vv", "VV qty", "sum", "QTY_VV"),
        M("val_vv", "VV value", "sum", "VAL_VV", "inr"), M("arts_vv", "VV articles", "count_distinct", "ARTICLE"),
        M("pend_qty", "Pending qty", "sum", "PENDING_QTY"), M("pend_val", "Pending value", "sum", "PENDING_VALUE", "inr"),
        M("pos_od", "Open POs overdue", "count_distinct", "PO_OVERDUE"),
        M("qty_od", "Pending qty overdue", "sum", "QTY_OVERDUE"), M("val_od", "Pending value overdue", "sum", "VAL_OVERDUE", "inr"),
        M("od_days", "Days overdue", "max", "OVERDUE_DAYS"),
        M("dup_cnt", "POs in group", "max", "DUP_PO_COUNT"), M("bd_days", "Back-date days", "max", "BACKDATE_DAYS"),
        M("md_gap", "MD gap vs band", "max", "MD_GAP_SORT"),
        M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED", "num", "last")]
BAD = {"good": "down", "at": [-1]}


def master():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    body = {"code": MASTER, "name": "DAILY PO CREATION - line detail with gaps", "description": NOTE, "source_object": SRC,
            "layer": "department", "owner_dept": "SOURCING", "steward_name": "Anupam Singh", "sensitivity": "internal",
            "status": "live", "tags": TAGS, "refresh_note": NOTE, "scope_column": None, "audience_roles": [],
            "cache_seconds": 900, "default_sort": None}
    if MASTER not in existing:
        print(pulse.call("POST", "/api/v1/admin/masters", body))
    print(pulse.call("POST", f"/api/v1/admin/masters/{MASTER}/profile"))
    body["columns"] = pulse.call("GET", f"/api/v1/masters/{MASTER}")["data"]["columns"]
    body["default_sort"] = "PO_DAY"
    print(pulse.call("PUT", f"/api/v1/admin/masters/{MASTER}", body))


def dataset():
    ds = {"code": DS, "name": "DAILY PO CREATION + GAP", "description": NOTE, "source_object": SRC, "dimensions": DIMS,
          "measures": MEAS, "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [],
          "cache_seconds": 900, "refresh_note": NOTE}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{DS}", ds))


def K(id, x, w, title, m, y=0):
    return {"id": id, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": y, "w": w, "h": 3}


def LR(p):
    return {"id": f"lastref{p}", "type": "table", "title": "Last refreshed", "dims": [], "measures": ["refreshed_at"],
            "totals": False, "x": 10, "y": 0, "w": 2, "h": 3}


def T(id, title, dims, meas, y, h, sort, limit=500, x=0, w=12):
    return {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
            "limit": limit, "sort": {"by": sort, "dir": "desc"}}


GAPM = ["pos", "qty", "val", "pos_lt20", "qty_lt20", "val_lt20", "pos_gt50", "qty_gt50", "val_gt50",
        "pos_dup", "qty_dup", "val_dup", "pos_bd", "qty_bd", "val_bd"]
SL = [{"dim": "po_mon"}, {"dim": "day_flag"}, {"dim": "po_day"}, {"dim": "seg"}, {"dim": "div"},
      {"dim": "vendor_name"}, {"dim": "plant"}]


def dashboard():
    p1 = [K("k1", 0, 2, "TD POs", "pos_td"), K("k2", 2, 2, "TD qty", "qty_td"), K("k3", 4, 2, "TD value", "val_td"),
          K("k4", 6, 3, "POs (selection)", "pos"), K("k5", 9, 3, "PO value (selection)", "val"),
          K("k6", 0, 3, "POs MD <20%", "pos_lt20", 3), K("k7", 3, 3, "POs MD >50%", "pos_gt50", 3),
          K("k8", 6, 3, "Duplicate POs", "pos_dup", 3), K("k9", 9, 3, "Back-date POs", "pos_bd", 3),
          T("t1", "Day-wise PO creation with gaps", ["po_day"], GAPM + ["vendors"], 6, 9, "po_day"),
          T("t2", "MD bucket summary", ["md_bucket"], ["pos", "qty", "val", "mrp_val", "lines"], 15, 5, "pos")]
    p2 = [T("h1", "Product hierarchy (SEG > DIV > SUB DIV > MAJ CAT)", ["seg", "div", "sub_div", "maj_cat"],
                     GAPM, 0, 14, "val")]
    p3 = [T("v1", "Vendor-wise PO creation with gaps", ["vendor_code", "vendor_name", "vendor_city"],
                     GAPM, 0, 14, "val")]
    p4 = [T("m1", "MD gap lines (MD <20% / >50% first)",
                     ["po_day", "po_number", "vendor_name", "plant", "maj_cat", "article", "mrp", "cost", "md_pct",
                      "md_bucket"], ["md_gap", "qty", "val"], 0, 14, "md_gap", 5000)]
    p5 = [T("d1", "Duplicate PO line items - same generic article + colour + site + delivery month",
                     ["gen_art", "gen_art_desc", "color", "plant", "delivery_month", "po_number", "po_day", "vendor_name",
                      "article", "delivery_date", "dup_po_list"], ["dup_cnt", "qty", "val"], 0, 14, "dup_cnt", 5000)]
    p6 = [K("o1", 0, 3, "Open POs overdue", "pos_od"), K("o2", 3, 3, "Pending qty overdue", "qty_od"),
          K("o3", 6, 6, "Pending value overdue", "val_od"),
          T("b1", "Open POs with delivery date passed (pending qty > 0, delivery date before today)",
            ["po_day", "delivery_date", "po_number", "vendor_name", "plant", "maj_cat", "gen_art", "article"],
            ["od_days", "qty_od", "val_od"], 3, 14, "od_days", 5000)]
    p7 = [K("w1", 0, 3, "POs with VV article", "pos_vv"), K("w2", 3, 3, "VV articles", "arts_vv"),
          K("w3", 6, 3, "Pending qty", "pend_qty"), K("w4", 9, 3, "Pending value", "pend_val"),
          T("w5", "Open VV (villain) article POs - MAJ CAT summary", ["seg", "div", "maj_cat"], ["pos", "arts_vv", "qty", "val", "pend_qty", "pend_val"],
            3, 6, "val"),
          T("w6", "Open VV (villain) article PO lines (pending qty > 0)", ["po_day", "po_number", "vendor_name", "plant", "maj_cat", "gen_art",
            "color", "article", "delivery_date", "mrp", "md_pct"], ["qty", "val", "pend_qty", "pend_val"], 9, 14, "pend_val", 5000)]
    pages = [{"id": "p1", "name": "Summary", "slicers": SL + [{"dim": "md_bucket"}], "visuals": p1},
             {"id": "p2", "name": "Hierarchy", "slicers": SL + [{"dim": "md_bucket"}], "visuals": p2},
             {"id": "p3", "name": "Vendor wise", "slicers": SL + [{"dim": "md_bucket"}], "visuals": p3},
             {"id": "p4", "name": "MD gap", "slicers": SL + [{"dim": "md_bucket"}], "visuals": p4},
             {"id": "p5", "name": "Duplicate PO", "slicers": SL + [{"dim": "delivery_month"}], "visuals": p5,
              "filters": [{"dim": "dup_flag", "op": "in", "values": ["DUPLICATE"]}]},
             {"id": "p6", "name": "Back date (open POs)", "slicers": SL + [{"dim": "delivery_month"}], "visuals": p6,
              "filters": [{"dim": "overdue_flag", "op": "in", "values": ["OVERDUE"]}]},
             {"id": "p7", "name": "VV article PO (open)", "slicers": SL, "visuals": p7,
              "filters": [{"dim": "article_hv", "op": "in", "values": ["VV"]}, {"dim": "po_open", "op": "in", "values": ["OPEN"]}]}]
    rep = {"name": "DAILY PO CREATION + GAP", "category": "Sourcing", "visibility": "library", "status": "published",
           "dataset": DS, "audience_roles": [], "description": NOTE[:500],
           "definition": {"pages": pages, "colors": {m: BAD for m in ["pos_lt20", "pos_gt50", "pos_dup", "pos_bd"]}}}
    f = os.path.join(HERE, "pulse_po_creation_dash.json")
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        print(pulse.call("PUT", f"/api/v1/bi/reports/{did}", rep))
        return did
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    print(r)
    did = (r.get("data") or r)["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def folder(did):
    links = [("MDM_PO_CREATION_DASHBOARD", "DAILY PO CREATION + GAP (dashboard)", f"{pulse.B}/reports/dynamic/{did}"),
             ("MDM_PO_CREATION_LINES", "DAILY PO CREATION - line detail (Excel export)",
              f"{pulse.B}/masters/view/{MASTER}?sort=PO_DAY&dir=desc")]
    d = pulse.s.get(pulse.B + "/api/v1/reports/tree", params={"tree": TREE}).json()["data"]
    have = json.dumps([i for i in d["items"] if i.get("folder_id") == FOLDER_ID])
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "department", "owner_dept": "SOURCING",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": code}))


def test(did):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{did}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": DS, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print(p["id"], v["id"], r.status_code, r.text[:300])
    print("visuals ok", ok, "fail", bad)
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": [], "measures":
                     ["pos_td", "qty_td", "val_td", "pos_lt20", "pos_gt50", "pos_dup", "pos_bd", "refreshed_at"], "limit": 5})
    print("totals", r.text[:300])


if __name__ == "__main__":
    master()
    dataset()
    did = dashboard()
    folder(did)
    test(did)
    print("DASHBOARD", f"{pulse.B}/reports/dynamic/{did}")
