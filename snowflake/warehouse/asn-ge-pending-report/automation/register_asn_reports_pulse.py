"""Register the two ASN reports on V2Pulse (Reports > dept:WAREHOUSE > RDC-OPS), user 2026-10-21:
  1. ASN DONE - HANDOVER TO TRANSPORTER PENDING   (folder ASN DONE HANDOVER PEND, aging since ASN)
  2. HANDOVER DONE (IN TRANSPORT) - GE PENDING    (folder HANDOVER DONE GE PEND, aging since handover)
Each: folder, masters (day / PO / article), BI dataset, dashboard, link reports. Both read GOLD.ASN_GE_PENDING through
the PULSE views in asn_ge_pending_pulse_views.sql. Replaces the single ASN DONE GE PEND report of the same day (its
folder and dashboard are reused for report 1, its masters retired). Run with env PE / PP (password never stored)."""
import json
import os
import sys

import pulse

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
from compact_last_refreshed import MEAS as REFRESHED_MEAS, compact_page  # noqa: E402  small Last refreshed tile

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = "dept:WAREHOUSE"
PARENT_ID = "64ca299b-132b-49ff-8313-a332121f2583"   # RDC-OPS
OLD_FOLDER_ID = "318fa357-b73d-4065-a1e2-6fa017e13a45"   # first-day ASN DONE GE PEND folder -> report 1
OLD_MASTERS = ["wm-asn-ge-pending-date", "wm-asn-ge-pending-po", "wm-asn-ge-pending-detail"]
OLD_LINKS = ["WM_ASN_GE_PENDING_DASHBOARD", "WM_ASN_GE_PENDING_DATE", "WM_ASN_GE_PENDING_PO", "WM_ASN_GE_PENDING_DETAIL"]
COMMON = ("ASN done = ASN approved. PO x generic article per RDC (DH24 / DW01 / DK04): pending PO qty / value, vendor, hierarchy. ASN and handover "
          "(dispatch) data from the SRM portal T&A feed (once a day ~07:45), RDC gate entries live SAP ZGENHD + "
          "Snowflake, refreshed every 2 hours.")
TAGS = ["warehouse", "rdc", "asn", "gate entry", "transporter"]
AGING = [("AGING_BUCKET", "aging", "Aging")]
COL_LABELS = {"HU_BGT_QTY": "HU BGT PACK-Q", "HU_SR_NO": "HU Sr. No", "ART_PC_WT_G": "ART PER PC WT (G)", "HU_WT_KG": "HU WT (KG)"}   # master column labels (user 26-10)

REPORTS = [
    {"key": "handover", "folder": "ASN DONE HANDOVER PEND", "folder_id": OLD_FOLDER_ID,
     "title": "ASN DONE - HANDOVER TO TRANSPORTER PENDING", "ds": "wm_asn_handover_pend",
     "view": "V_WM_ASN_HANDOVER_PEND", "code": "wm-asn-handover-pend", "dash_file": "pulse_asn_handover_pend_dash.json",
     "aging_label": "Days since ASN",
     "note": ("Vendor POs whose ASN is approved on the SRM portal (ASN done = approved) but the goods are not yet handed over to the "
              "transporter (no dispatch) and have no RDC gate entry. Aging = days since the ASN. Once handed over the "
              "line moves to HANDOVER DONE GE PEND. " + COMMON),
     "date_dim": ("ASN_DATE", "asn_date", "ASN date"), "month_col": "ASN_DATE_D", "date_sort": "ASN_DATE",
     "kpis": [("POs handover pending", "pos"), ("Vendors", "vendors"), ("Articles", "articles"),
              ("Pending qty", "pend_qty"), ("Pending value", "pend_value")]},
    {"key": "intransit", "folder": "HANDOVER DONE GE PEND", "folder_id": None,
     "title": "HANDOVER DONE (IN TRANSPORT) - GATE ENTRY PENDING", "ds": "wm_asn_intransit_ge_pend",
     "view": "V_WM_ASN_INTRANSIT_GE_PEND", "code": "wm-asn-intransit-ge-pend",
     "dash_file": "pulse_asn_intransit_ge_pend_dash.json", "aging_label": "Days since handover",
     "note": ("Vendor POs handed over to the transporter (SRM dispatch done, LR / vehicle) with no gate entry at the RDC "
              "yet. Aging = days since handover. Once the truck is gate-entered the line moves to GATE ENTRY DONE GRC "
              "PEND. " + COMMON),
     "date_dim": ("HANDOVER_DATE", "handover_date", "Handover date"), "month_col": "HANDOVER_DATE_D",
     "date_sort": "HANDOVER_DATE",
     "kpis": [("POs in transport", "pos"), ("Vehicles", "vehicles"), ("LRs", "lrs"), ("Pending qty", "pend_qty"),
              ("Pending value", "pend_value")]},
]


def masters_of(r):
    v, c = r["view"], r["code"]
    return [(f"{c}-date", f"{r['title']} - Day wise", f"V2RETAIL.PULSE.{v}_DATE", "AGING_DAYS",
             f"RDC x {r['date_dim'][2].lower()}: POs, vendors, articles, qty, value, aging."),
            (f"{c}-po", f"{r['title']} - PO wise", f"V2RETAIL.PULSE.{v}_PO", "AGING_DAYS",
             "One row per RDC x PO: vendor, ASN / handover dates, aging, articles, qty, value."),
            (f"{c}-detail", f"{r['title']} - Article details", f"V2RETAIL.PULSE.{v}_DETAIL", "AGING_DAYS",
             "PO x generic article x RDC with hierarchy, design, colour, dates, aging, pending qty / value.")] + (
        [("wm-asn-ge-plan-date", "RDC GATE ENTRY PLAN - Day wise (as per TAT)", "V2RETAIL.PULSE.V_WM_ASN_GE_PLAN_DATE",
          "EXPECTED_GE_DATE", "RDC x expected gate entry date (handover date + source city -> RDC TAT): POs, vehicles, "
          "LRs, source cities, qty, value, plan status (overdue / due today / tomorrow / upcoming)."),
         ("wm-asn-city-rdc-tat", "SOURCE CITY -> RDC TAT DAYS", "V2RETAIL.PULSE.V_WM_ASN_CITY_RDC_TAT", "TAT_DAYS",
          "Transit TAT days per source (vendor) city and RDC used for the gate entry plan; ACTUAL = 120-day median "
          "handover -> gate entry (>= 3 POs), STANDARD = road estimate, * = RDC default.")]
        if r["key"] == "intransit" else []) + (
        [(f"{c}-hu", f"{r['title']} - PO x HU x article", f"V2RETAIL.PULSE.{v}_HU",
          "AGING_DAYS", "PO x vendor HU (SAP ZVND_HU) x article with product hierarchy: HU qty / value, pending PO qty / "
          "value and gap (pending - HU packed) on the first row of each PO x generic article; NO HU PACKING rows for "
          "lines without HU.")])


def folder_id(r):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    if r["folder_id"]:
        f = next(f for f in tree["folders"] if f["id"] == r["folder_id"])
        if f["name"] != r["folder"] or f.get("description") != r["note"][:500]:
            print(pulse.call("PUT", f"/api/v1/reports/folders/{f['id']}",
                             {"name": r["folder"], "description": r["note"][:500], "audience_roles": []}))
        return f["id"]
    f = next((f for f in tree["folders"] if f.get("parent_id") == PARENT_ID and f["name"] == r["folder"]), None)
    if f:
        return f["id"]
    return pulse.call("POST", "/api/v1/reports/folders", {"tree": TREE, "parent_id": PARENT_ID, "name": r["folder"],
                                                          "description": r["note"][:500], "sort_order": 0,
                                                          "audience_roles": []})["data"]["id"]


def master_body(code, name, src, desc, note, status="live"):
    return {"code": code, "name": name, "description": (desc + " " + note)[:1000], "source_object": src,
            "layer": "department", "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh", "sensitivity": "internal",
            "status": status, "tags": TAGS, "refresh_note": note, "scope_column": None, "audience_roles": [],
            "cache_seconds": 900, "default_sort": None}


def masters(r):
    existing = {m["code"]: m for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, desc in masters_of(r):
        body = master_body(code, name, src, desc, r["note"])
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        body["columns"] = pulse.call("GET", f"/api/v1/masters/{code}")["data"]["columns"]
        for col in body["columns"]:   # field names set by the user
            col["label"] = COL_LABELS.get(col["name"], col["label"])
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def retire_old():
    """First-day single report: masters -> deprecated, its link items out of the folder."""
    existing = {m["code"]: m for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code in OLD_MASTERS:
        m = existing.get(code)
        if m and m.get("status") != "deprecated":
            body = master_body(code, m["name"], m["source_object"], "", "Replaced 21-10 by the two ASN reports.",
                               "deprecated")
            body["columns"] = pulse.call("GET", f"/api/v1/masters/{code}")["data"]["columns"]
            print("retire", code, pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    for it in tree["items"]:
        if (it.get("report") or {}).get("code") in OLD_LINKS:
            print("remove item", it["report"]["code"], pulse.call("DELETE", f"/api/v1/reports/items/{it['id']}"))


def D(col, key, label, group, typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": "sum"}


def dataset(r):
    dc, dk, dl = r["date_dim"]
    dims = [D("RDC_CODE", "rdc_code", "RDC", "Status"), D("RDC", "rdc", "RDC name", "Status"),
            D(dc, dk, dl, "Status"),
            {"col": r["month_col"], "key": "month", "type": "date", "grain": "month", "group": "Status",
             "label": dl.replace("date", "month")},
            D("AGING_BUCKET", "aging", "Aging", "Status"),
            D("ASN_STATUS", "asn_status", "ASN status", "Status"),
            D("ASN_APPLIED_DATE", "asn_applied", "ASN applied", "Status"),
            D("ASN_APPROVED_DATE", "asn_approved", "ASN approved", "Status"),
            D("QC_DONE_DATE", "qc_date", "QC done", "Status"),
            D("PORTAL_STAGE", "portal_stage", "Portal stage", "Status"),
            D("VENDOR_CODE", "vendor", "Vendor code", "Vendor & PO"), D("VENDOR_NAME", "vendor_name", "Vendor name", "Vendor & PO"),
            D("VENDOR_CITY", "vendor_city", "Vendor city", "Vendor & PO"), D("PO_NO", "po", "PO no", "Vendor & PO"),
            D("PO_DATE", "po_date", "PO date", "Vendor & PO"), D("PO_TYPE", "po_type", "PO type", "Vendor & PO"),
            D("PURCH_GROUP", "purch_group", "Purchase group", "Vendor & PO"),
            D("DELIVERY_DATE", "del_date", "Delivery date", "Vendor & PO"),
            D("ARTICLE", "article", "Gen article", "Article"), D("ARTICLE_DESC", "article_desc", "Article desc", "Article"),
            D("DESIGN_NO", "design", "Design no", "Article"), D("COLOR", "color", "Color", "Article"),
            D("DIVISION", "division", "Division", "Article"), D("SUB_DIVISION", "sub_division", "Sub division", "Article"),
            D("MAJ_CATEGORY", "maj_cat", "Major category", "Article"),
            D("ASN_DATA_AS_OF", "asn_asof", "ASN data as of", "Status"),
            D("LAST_REFRESHED", "last_refreshed", "Last refreshed", "Status")]
    if r["key"] == "intransit":
        dims += [D("ASN_DATE", "asn_date", "ASN date", "Status"), D("ASN_AGE_BUCKET", "asn_age", "ASN since", "Status"),
                 D("LR_NO", "lr", "LR no", "Transport"), D("TRANSPORTER", "transporter", "Transporter", "Transport"),
                 D("VEHICLE_NO", "vehicle", "Vehicle no", "Transport"),
                 D("PORTAL_GE_MARKED", "portal_ge", "Portal GE marked", "Transport"),
                 D("EXPECTED_GE_DATE", "expected_ge_date", "Expected GE date", "GE plan"),
                 D("GE_PLAN_STATUS", "ge_plan_status", "GE plan status", "GE plan"),
                 D("TAT_DAYS", "tat_days", "TAT days", "GE plan"), D("TAT_BASIS", "tat_basis", "TAT basis", "GE plan")]
    meas = [M("pos", r["kpis"][0][0], "count_distinct", "PO_NO"),
            M("vendors", "Vendors", "count_distinct", "VENDOR_CODE"),
            M("articles", "Articles", "count_distinct", "ARTICLE"),
            M("pend_qty", "Pending qty", "sum", "PENDING_QTY"),
            M("pend_value", "Pending value", "sum", "PENDING_VALUE", "inr"),
            M("max_age", "Max " + r["aging_label"].lower(), "max", "AGING_DAYS"),
            M("avg_age", "Avg " + r["aging_label"].lower(), "avg", "AGING_DAYS"),
            dict(REFRESHED_MEAS)]
    if r["key"] == "intransit":
        meas[3:3] = [M("vehicles", "Vehicles", "count_distinct", "VEHICLE_NO"), M("lrs", "LRs", "count_distinct", "LR_NO"),
                     M("max_asn_days", "Max days since ASN", "max", "DAYS_SINCE_ASN"),
                     M("max_over_tat", "Max days over TAT", "max", "DAYS_OVER_TAT")]
    src, grain = f"V2RETAIL.PULSE.{r['view']}_DETAIL", "PO x article"
    if True:   # HU level, both reports (user 26-10): vendor HU packing from SAP ZVND_HU, gap, product hierarchy
        src, grain = f"V2RETAIL.PULSE.{r['view']}_HU", "PO x HU x article"
        dims += [D("SEGMENT", "segment", "Segment", "Article"), D("MC_DESC", "mc_desc", "MC", "Article"),
                 D("HU_NO", "hu_no", "HU no", "HU packing"), D("HU_SR_NO", "hu_sr_no", "HU Sr. No", "HU packing"), D("HU_ORDER", "hu_order", "PO / HU order", "HU packing"),
                 D("HU_BGT_QTY", "hu_bgt_qty", "HU BGT PACK-Q", "HU packing"),
                 D("ART_PC_WT_G", "art_pc_wt", "ART PER PC WT (G)", "HU packing"), D("HU_WT_KG", "hu_wt", "HU WT (KG)", "HU packing"),   # MARA net wt (user 26-10)
                 D("HU_DATE", "hu_date", "HU packed date", "HU packing"),
                 D("HU_USER", "hu_user", "HU created by", "HU packing"),
                 D("VAR_ARTICLE", "var_article", "Article (variant)", "HU packing"),
                 D("VAR_DESC", "var_desc", "Variant desc", "HU packing"), D("HU_COLOR", "hu_color", "Variant color", "HU packing"),
                 D("HU_SIZE", "hu_size", "Size", "HU packing"), D("EAN", "ean", "EAN", "HU packing"),
                 D("LINE_HU_STATUS", "line_hu_status", "Line HU status", "HU packing"),
                 D("PO_HU_STATUS", "po_hu_status", "PO HU packing", "HU packing"),
                 D("LAST_ASN_DAY", "last_asn_day", "Last ASN day", "HU packing"),
                 D("LAST_ASN_DAY_FLAG", "last_asn_day_flag", "ASN on last ASN day", "HU packing")]
        meas[5:5] = [M("hus", "HUs", "count_distinct", "EXT_HU"), M("hu_qty", "HU packed qty", "sum", "HU_QTY"),
                     M("hu_value", "HU packed value", "sum", "HU_VALUE", "inr"),
                     M("gap_qty", "Gap qty (pending - HU)", "sum", "GAP_QTY"),
                     M("gap_value", "Gap value", "sum", "GAP_VALUE", "inr"),
                     M("pos_hu", "POs with HU", "count_distinct", "PO_WITH_HU"),
                     M("pos_nohu", "POs without HU", "count_distinct", "PO_WITHOUT_HU"),
                     M("last_pos", "ASN POs (last ASN day)", "count_distinct", "LAST_DAY_ASN_PO"),
                     M("last_pos_hu", "with HU (last ASN day)", "count_distinct", "LAST_DAY_ASN_HU_PO"),
                     M("last_pos_nohu", "without HU (last ASN day)", "count_distinct", "LAST_DAY_ASN_NOHU_PO")]
    ds = {"code": r["ds"], "name": f"{r['title']} ({grain})", "description": r["note"],
          "source_object": src, "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
          "refresh_note": r["note"]}
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{r['ds']}", ds))


def dashboard(r):
    it = r["key"] == "intransit"
    dk = r["date_dim"][1]
    sl_keys = [dk, "rdc_code", "aging", "vendor_name", "po"] + (["transporter", "vehicle"] if it else []) + \
              ["division", "maj_cat"]
    SL = [{"dim": d} for d in sl_keys]

    def T(id, title, dims, meas, x, y, w, h, limit=500, sort=("pend_value", "desc"), typ="table"):
        v = {"id": id, "type": typ, "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
             "limit": limit}
        if sort:
            v["sort"] = {"by": sort[0], "dir": sort[1]}
        return v

    def top(p):
        return [{"id": f"{p}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 3, "y": 0,
                 "w": 3, "h": 2} for i, (t, m) in enumerate(r["kpis"])]

    std = ["pos", "vendors"] + (["vehicles"] if it else []) + ["articles", "pend_qty", "pend_value"]
    age = ("max_age", "desc")
    p1 = top("s") + [
        T("s1", "Aging - " + r["aging_label"].lower(), ["aging"], ["pos"], 0, 2, 4, 6, 10, None, "donut"),
        T("s2", "POs by RDC", ["rdc_code"], ["pos"], 4, 2, 4, 6, 10, None, "donut"),
        T("s3", "Division", ["division"], ["pos"], 8, 2, 4, 6, 10, None, "donut"),
        T("s4", "RDC x aging", ["rdc_code", "aging"], std + ["max_age", "avg_age"], 0, 8, 12, 7, 100, age),
        T("s5", "Division x aging", ["division", "aging"], std + ["max_age"], 0, 15, 12, 8, 300, age)]
    p2 = top("d") + [
        T("d1", "Day wise - " + r["date_dim"][2].lower(), [dk, "rdc_code"], std + ["max_age"], 0, 2, 12, 10, 1000,
          (dk, "desc")),
        T("d2", "Day wise x aging", [dk, "aging"], ["pos", "pend_qty", "pend_value"], 0, 12, 12, 9, 1000, (dk, "desc"))]
    if it:
        p3 = top("p") + [
            T("p1", "PO wise - aging since handover", ["po", "vendor_name", "rdc_code", "handover_date"],
              ["articles", "pend_qty", "pend_value", "max_age", "max_asn_days"], 0, 2, 12, 10, 5000, age),
            T("p2", "Vehicle / LR wise", ["vehicle", "lr", "transporter", "handover_date"],
              ["pos", "pend_qty", "pend_value", "max_age"], 0, 12, 12, 10, 5000, age),
            T("p3", "Transporter x aging", ["transporter", "aging"], ["pos", "vehicles", "lrs", "pend_qty", "pend_value"],
              0, 22, 12, 9, 1000, ("pos", "desc"))]
        p3name = "PO / vehicle wise"
    else:
        p3 = top("p") + [
            T("p1", "PO wise - aging since ASN", ["po", "vendor_name", "vendor_city", "rdc_code", "asn_approved"],
              ["articles", "pend_qty", "pend_value", "max_age"], 0, 2, 12, 10, 5000, age),
            T("p2", "PO - QC / ASN dates", ["po", "vendor_city", "qc_date", "asn_applied", "asn_approved"],
              ["pend_qty", "pend_value", "max_age"], 0, 12, 12, 10, 5000, age)]
        p3name = "PO wise"
    p4 = top("v") + [
        T("v1", "Vendor wise", ["vendor", "vendor_name", "vendor_city", "rdc_code"], std + ["max_age"], 0, 2, 12, 10, 2000),
        T("v2", "Vendor x aging", ["vendor_name", "aging"], ["pos", "pend_qty", "pend_value"], 0, 12, 12, 10, 3000, age),
        T("v3", "Vendor x PO", ["vendor_name", "po", "po_date", "po_type"], ["articles", "pend_qty", "pend_value", "max_age"],
          0, 22, 12, 10, 5000)]
    p5 = top("a") + [
        T("a1", "Article details", ["po", "article", "maj_cat", "article_desc", "design"], ["pend_qty", "pend_value", "max_age"],
          0, 2, 12, 11, 5000),
        T("a2", "Major category wise", ["division", "sub_division", "maj_cat"], ["pos", "articles", "pend_qty", "pend_value"],
          0, 13, 12, 9, 1000)]
    mon = [{"dim": "month"}]
    pages = [{"id": "p1", "name": "Summary & aging", "slicers": mon + SL, "visuals": p1},
             {"id": "p2", "name": "Day wise", "slicers": mon + SL, "visuals": p2},
             {"id": "p3", "name": p3name, "slicers": SL + ([{"dim": "lr"}] if it else [{"dim": "vendor_city"}]), "visuals": p3},
             {"id": "p4", "name": "Vendor", "slicers": SL + [{"dim": "vendor_city"}], "visuals": p4},
             {"id": "p5", "name": "Article details", "slicers": SL + [{"dim": "sub_division"}, {"dim": "article"}],
              "visuals": p5}]
    if True:   # HU packing (SAP ZVND_HU) vs pending ASN lines, gap, hierarchy, PO x HU x article - both reports (26-10)
        hk = lambda pf: [{"id": f"{pf}k{i}", "type": "kpi", "title": t, "dims": [], "measures": [m], "x": i * 2, "y": 0, "w": 2, "h": 2}
              for i, (t, m) in enumerate([(r["kpis"][0][0], "pos"), ("POs with HU packing", "pos_hu"),
                                           ("POs without HU packing", "pos_nohu"), ("HUs", "hus"),
                                           ("Gap qty (pending - HU)", "gap_qty")])]
        hq = ["pos", "pos_hu", "pos_nohu", "hus", "pend_qty", "hu_qty", "gap_qty", "pend_value", "hu_value", "gap_value"]
        p7 = hk("h") + [
            T("h1", "Last ASN day (SRM feed) - ASN POs with / without HU packing", ["last_asn_day", "rdc_code"],
              ["last_pos", "last_pos_hu", "last_pos_nohu"], 0, 2, 7, 4, 10, ("rdc_code", "asc")),
            T("h2", "PO HU packing", ["po_hu_status"], ["pos"], 7, 2, 5, 6, 10, None, "donut"),
            T("h3", "Line HU status (PO x generic article)", ["line_hu_status"],
              ["articles", "pend_qty", "hu_qty", "gap_qty", "gap_value"], 0, 6, 7, 4, 10, ("line_hu_status", "asc")),
            T("h4", "Day wise ASN - with / without HU packing", ["asn_date", "rdc_code"], hq, 0, 10, 12, 9, 1000,
              ("asn_date", "desc")),
            T("h5", "PO wise HU packing & gap", ["po", "vendor_name", "rdc_code", "po_hu_status"],
              ["hus", "pend_qty", "pend_value", "hu_qty", "hu_value", "gap_qty", "gap_value", "max_age"], 0, 19, 12, 10,
              5000, ("gap_value", "desc")),
            T("h6", "Product hierarchy wise", ["segment", "division", "sub_division", "maj_cat"], hq, 0, 29, 12, 10, 1000,
              ("pend_value", "desc"))]
        p8 = hk("u") + [
            T("u1", "PO x HU x article", ["po", "division", "hu_sr_no", "hu_no", "var_article", "maj_cat", "hu_bgt_qty", "var_desc", "art_pc_wt", "hu_wt", "hu_order"],   # hu_order = PO + HU Sr. No sort key (user 26-10: ascending)
              ["hu_qty", "hu_value", "pend_qty", "gap_qty"], 0, 2, 12, 16, 5000, ("hu_order", "asc"))]
        # user 26-10: only the PO x HU x article table on this tab (HU wise / PO x generic / variant x hierarchy removed)
        HSL = [{"dim": d} for d in ["asn_date", "rdc_code", "po_hu_status", "line_hu_status", "vendor_name", "po",
                                    "hu_no", "segment", "division", "sub_division", "maj_cat"]
               + (["handover_date", "vehicle", "ge_plan_status"] if it else [])]
        pages[1:1] = [{"id": "p7", "name": "HU packing & gap", "slicers": [{"dim": "month"}] + HSL, "visuals": p7},
                      {"id": "p8", "name": "PO x HU x article", "slicers": HSL + [{"dim": "var_article"}],
                       "visuals": p8}]
    if it:   # RDC wise day wise gate entry plan as per source city -> RDC TAT (user 26-10)
        gp = ("expected_ge_date", "asc")
        p6 = top("g") + [
            T("g1", "GE plan status", ["ge_plan_status"], ["pos"], 0, 2, 4, 6, 10, None, "donut"),
            T("g2", "RDC x GE plan status", ["rdc_code", "ge_plan_status"], std + ["max_over_tat"], 4, 2, 8, 6, 50,
              ("rdc_code", "asc"), "table"),
            T("g3", "Day wise GE plan - RDC x expected gate entry date (handover + TAT)",
              ["expected_ge_date", "rdc_code", "ge_plan_status"], ["pos", "vehicles", "lrs", "vendors", "pend_qty",
                                                                   "pend_value"], 0, 8, 12, 10, 1000, gp),
            T("g4", "Source city -> RDC TAT", ["vendor_city", "rdc_code", "tat_days", "tat_basis"],
              ["pos", "pend_qty", "pend_value", "max_age", "max_over_tat"], 0, 18, 12, 9, 500, ("pos", "desc")),
            T("g5", "PO wise GE plan", ["po", "vendor_city", "handover_date", "expected_ge_date"],
              ["articles", "pend_qty", "pend_value", "max_over_tat"], 0, 27, 12, 10, 5000, gp),
            T("g6", "Vehicle / LR wise GE plan", ["expected_ge_date", "vehicle", "lr", "transporter"],
              ["pos", "pend_qty", "pend_value"], 0, 37, 12, 9, 5000, gp)]
        GSL = [{"dim": d} for d in ["expected_ge_date", "ge_plan_status", "rdc_code", "vendor_city", "tat_basis",
                                    "transporter", "vendor_name", "division"]]
        pages.insert(1, {"id": "p6", "name": "GE plan (as per TAT)", "slicers": GSL, "visuals": p6})
    for pg in pages:
        compact_page(pg)
    rep = {"name": f"{r['title']} Dashboard", "category": "Warehouse", "visibility": "library",
           "status": "published", "dataset": r["ds"], "audience_roles": [], "description": r["note"][:500],
           "definition": {"pages": pages}}
    f = os.path.join(HERE, r["dash_file"])
    if os.path.exists(f):
        did = json.load(open(f))["id"]
        x = pulse.s.put(f"{pulse.B}/api/v1/bi/reports/{did}", json=rep)
        print("PUT dashboard", x.status_code, x.text[:300])
        x.raise_for_status()
        return did
    x = pulse.s.post(f"{pulse.B}/api/v1/bi/reports", json=rep)
    print("POST dashboard", x.status_code, x.text[:300])
    x.raise_for_status()
    did = x.json()["data"]["id"]
    json.dump({"id": did}, open(f, "w"))
    return did


def links(r, fid, dash_id):
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    base = r["code"].upper().replace("-", "_")
    ls = [(base + "_DASHBOARD", f"{r['title']} Dashboard", f"{pulse.B}/reports/dynamic/{dash_id}")]
    ls += [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir=desc")
           for c, n, _, s, _ in masters_of(r)]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in ls:
        body = {"code": code, "name": name, "description": r["note"], "layer": "department", "owner_dept": "WAREHOUSE",
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))


def test(r, dash_id):
    rep = pulse.s.get(f"{pulse.B}/api/v1/bi/reports/{dash_id}").json()["data"]
    ok = bad = 0
    for p in rep["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": r["ds"], "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100)}
            if v.get("sort"):
                body["sort"] = v["sort"]
            x = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += x.status_code == 200
            bad += x.status_code != 200
            if x.status_code != 200:
                print("FAIL", p["name"], v["id"], x.text[:300])
    x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": r["ds"], "dims": ["rdc_code", "aging"],
                                                          "measures": ["pos", "pend_qty", "pend_value"], "limit": 50})
    print(r["key"], "rdc x aging:", x.json()["data"]["rows"])
    print(r["key"], "visuals ok", ok, "fail", bad)
    for c, *_ in masters_of(r):
        x = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=1")
        print("master", c, x.status_code, x.text[:120])


if __name__ == "__main__":
    only = sys.argv[1:]   # optional report keys (handover / intransit)
    if not only:
        retire_old()
    for r in [r for r in REPORTS if not only or r["key"] in only]:
        fid = folder_id(r)
        masters(r)
        dataset(r)
        d = dashboard(r)
        links(r, fid, d)
        print(r["key"], "folder", fid, "dashboard", f"{pulse.B}/reports/dynamic/{d}")
        test(r, d)
