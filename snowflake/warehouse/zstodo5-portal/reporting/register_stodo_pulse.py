"""ZSTODO5 STO / DO / TO creation + allocation gap dashboards on V2Pulse (user 2026-11-11).
Folder: custom:allocation  bb1b1723-ca7c-45db-8a55-7e93579d8834.
Data: GOLD.ZSTODO5_DO_DAILY / ZSTODO5_GAP_LINES (reporting/load_stodo_report.py, hourly) ->
      PULSE.V_WM_ZSTODO5_DO / _GAP / _DAY (reporting/stodo_pulse_views.sql).
Run with env PE / PP (Pulse login). Re-runnable (updates the same dashboards).
12-11: AFTER re-running this, ALSO run update_do_art_pulse.py (dataset wm_zstodo5_do -> V_WM_ZSTODO5_DO_BI, ROW_TYPE
page filters, DO date/time, tab "DO list (article wise)"), else the article-wise tab and DO date/time are lost."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER_ID, TREE = "bb1b1723-ca7c-45db-8a55-7e93579d8834", "custom:allocation"
TAGS = ["zstodo5", "allocation", "sto", "do", "to", "warehouse"]
NOTE_DO = ("STO / DO / TO created in SAP PRD from the ZSTODO5 picklist portal only (one STO + DO + TO per portal DO). "
           "Status from the portal post result; DO qty, PGI status and HHT picking live from SAP (LIKP/LIPS/LTAP/ZWM_HU_BIN). Failures split into issue type, bin, "
           "article, need and available qty. Refreshes hourly 08:00-22:00.")
NOTE_GAP = ("Allocation vs SAP creation for every portal run posted to SAP PRD, per store x article: allocation qty -> "
            "STO qty (capped to pick-bin stock) -> picklist qty (DO planned) -> created in SAP. Gaps: NO STOCK in pick "
            "bins, BELOW MIN DO SIZE / PACK, SAP FAILED (bin short / not in plant), NOT SENT. Refreshes hourly 08:00-22:00.")


def D(col, key, label, group="DO", typ="text"):
    return {"col": col, "key": key, "type": typ, "group": group, "label": label}


def M(key, label, agg, col, fmt="num", ta="sum"):
    return {"key": key, "label": label, "agg": agg, "col": col, "format": fmt, "time_agg": ta}


DS_DO, SRC_DO, MST_DO = "wm_zstodo5_do", "V2RETAIL.PULSE.V_WM_ZSTODO5_DO", "wm-zstodo5-do"
DS_GAP, SRC_GAP, MST_GAP = "wm_zstodo5_gap", "V2RETAIL.PULSE.V_WM_ZSTODO5_GAP", "wm-zstodo5-gap"

DIMS_DO = [D("POST_DAY", "post_day", "Date"), D("POST_MONTH", "post_month", "Month"), D("DAY_FLAG", "day_flag", "Day (TD/YD)"),
           D("SOURCE", "source", "Source"), D("DC", "dc", "DC"), D("HUB", "hub", "Hub"), D("STORE", "store", "Store"),
           D("PORTAL_DO", "portal_do", "Portal DO"), D("BATCH", "batch", "Batch"), D("DO_GROUP", "do_group", "DO group"), D("STATUS", "status", "Result"),
           D("CREATED", "created", "Created Y/N"), D("STO", "sto", "SAP STO"), D("SAP_DO", "sap_do", "SAP DO"),
           D("SAP_TO", "sap_to", "SAP TO"), D("PGI_STATUS", "pgi_status", "PGI status"), D("PGI_DAY", "pgi_day", "PGI date"),
           D("PGI_AGEING", "pgi_ageing", "PGI pending ageing"), D("ISSUE_TYPE", "issue_type", "Issue", "Issue"),
           D("ISSUE_BIN", "issue_bin", "Bin", "Issue"), D("ISSUE_ARTICLE", "issue_article", "Article", "Issue"),
           D("ISSUE_PLANT", "issue_plant", "Plant", "Issue"), D("POSTED_BY", "posted_by", "Posted by"),
           D("PICKLIST_FILE", "file", "Picklist file"), D("ONE_LINER", "one_liner", "One liner"),
           D("SAP_MESSAGE", "sap_message", "SAP message", "Issue"), D("PICK_STATUS", "pick_status", "Pick status", "Picking"),
           D("PICKER", "picker", "Picker (HHT)", "Picking"), D("PICK_START", "pick_start", "Pick start", "Picking"),
           D("PICK_END", "pick_end", "Pick end", "Picking"), D("LAST_REFRESHED", "last_refreshed", "Last refreshed")]
MEAS_DO = [M("dos", "Portal DOs", "count", "PORTAL_DO"), M("created_n", "DOs created", "sum", "DO_CREATED_CNT"),
           M("failed_n", "DOs failed", "sum", "DO_FAILED_CNT"), M("noto_n", "DO without TO", "sum", "DO_NO_TO_CNT"),
           M("stores", "Stores", "count_distinct", "STORE"), M("plan_qty", "Picklist qty", "sum", "PLAN_QTY"),
           M("do_qty", "SAP DO qty", "sum", "SAP_DO_QTY"), M("lines", "TO lines", "sum", "PLAN_LINES"),
           M("bins", "Bins", "sum", "PLAN_BINS"), M("pgi_done", "PGI done", "sum", "PGI_DONE_CNT"),
           M("pgi_pend", "PGI pending", "sum", "PGI_PENDING_CNT"), M("pgi_pend_qty", "PGI pending qty", "sum", "PGI_PENDING_QTY"),
           M("deleted", "DO deleted", "sum", "DO_DELETED_CNT"), M("pend_days", "Days pending", "max", "PGI_PENDING_DAYS"),
           M("need", "Need qty", "sum", "NEED_QTY"), M("avail", "Available qty", "sum", "AVAIL_QTY"),
           M("to_qty", "TO qty", "sum", "TO_QTY"), M("picked_qty", "Picked qty", "sum", "PICKED_QTY"),
           M("pick_full", "DOs fully picked", "sum", "PICK_FULL_CNT"), M("pick_part", "DOs partly picked", "sum", "PICK_PARTLY_CNT"),
           M("pick_none", "DOs pick not started", "sum", "PICK_NOT_STARTED_CNT"),
           M("bins_touched", "Bins touched", "sum", "BINS_TOUCHED"),
           M("bins_empty", "Bins empty after picking", "sum", "BINS_EMPTY_AFTER"),
           M("bins_left_lt5", "Bins left with 1-4 pcs", "sum", "BINS_LEFT_LT5"),
           M("bins_to_lt5", "Bins with TO < 5 pcs", "sum", "BINS_TO_LT5"),
           M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED", "num", "last")]

MST_BIN, SRC_BIN = "wm-zstodo5-batch-bin", "V2RETAIL.PULSE.V_WM_ZSTODO5_BATCH_BIN"
NOTE_BIN = ("ZSTODO5 batch bin impact: one line per batch x bin the SAP TOs pick from (LTAP). Stock before = bin stock the "
            "batch was planned on (live SAP at build) for the picked articles + closing LQUA snapshot for other articles in "
            "the bin; stock after = before - TO qty. Bin result: EMPTY AFTER PICK / LEFT 1-4 PCS / LEFT 5+ PCS; TO size < 5 pcs.")

DIMS_GAP = [D("RUN_DAY", "run_day", "Date"), D("RUN_MONTH", "run_month", "Month"), D("DC", "dc", "DC"), D("HUB", "hub", "Hub"),
            D("STORE", "store", "Store"), D("BATCH", "batch", "Batch"), D("ALLOC_NO", "alloc_no", "Allocation no"), D("ARTICLE", "article", "Article", "Article"),
            D("SEG", "seg", "SEG", "Hierarchy"), D("DIV", "div", "DIV", "Hierarchy"), D("SUB_DIV", "sub_div", "SUB DIV", "Hierarchy"),
            D("MAJ_CAT", "maj_cat", "MAJ CAT", "Hierarchy"), D("GAP_REASON", "gap_reason", "Gap reason", "Gap"),
            D("GAP_FLAG", "gap_flag", "Gap / full", "Gap"), D("PORTAL_DOS", "portal_dos", "Portal DOs"),
            D("PICKLIST_FILE", "file", "Picklist file"), D("LAST_REFRESHED", "last_refreshed", "Last refreshed")]
MEAS_GAP = [M("alloc", "Allocation qty", "sum", "ALLOC_QTY"), M("sto_q", "STO qty (stock-capped)", "sum", "STO_QTY"),
            M("planned", "Picklist qty", "sum", "PLANNED_QTY"), M("created_q", "Created in SAP qty", "sum", "CREATED_QTY"),
            M("g_stock", "Gap: no stock", "sum", "GAP_NO_STOCK"), M("g_min", "Gap: below min DO / pack", "sum", "GAP_NOT_PLANNED"),
            M("g_sap", "Gap: SAP failed", "sum", "GAP_SAP_FAILED"), M("g_sent", "Gap: not sent", "sum", "GAP_NOT_SENT"),
            M("g_total", "Total gap qty", "sum", "GAP_TOTAL"), M("lines", "Allocation lines", "count", "ARTICLE"),
            M("arts", "Articles", "count_distinct", "ARTICLE"), M("stores", "Stores", "count_distinct", "STORE"),
            M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED", "num", "last")]


DS_PK, SRC_PK, MST_PK = "wm_zstodo5_to_pick", "V2RETAIL.PULSE.V_WM_ZSTODO5_TO_PICK", "wm-zstodo5-to-pick"
NOTE_PK = ("Picklist TO vs picked for ZSTODO5 portal DOs: every SAP TO line (LTAP: DO x article x source bin, TO qty) against "
           "the HHT picker scans in SAP ZWM_HU_BIN (picked qty, picker, HU, scan time), live from SAP PRD. TOs are confirmed "
           "at creation, so the HHT scan is the real pick. Status: FULLY / SHORT / EXCESS PICKED, NOT PICKED, PICKED - NOT ON TO. "
           "Refreshes hourly 08:00-22:00 and after every portal post.")
DIMS_PK = [D("POST_DAY", "post_day", "DO date"), D("POST_MONTH", "post_month", "Month"),
           D("DC", "dc", "DC"), D("HUB", "hub", "Hub"), D("STORE", "store", "Store"), D("PORTAL_DO", "portal_do", "Portal DO"), D("BATCH", "batch", "Batch"),
           D("STO", "sto", "SAP STO"), D("SAP_DO", "sap_do", "SAP DO"), D("SAP_TO", "sap_to", "SAP TO"),
           D("TO_ITEMS", "to_items", "TO item", "TO"), D("STORAGE_TYPE", "lgtyp", "Storage type", "TO"), D("BIN", "bin", "Bin", "TO"),
           D("ARTICLE", "article", "Article", "Article"), D("SEG", "seg", "SEG", "Hierarchy"), D("DIV", "div", "DIV", "Hierarchy"),
           D("MAJ_CAT", "maj_cat", "MAJ CAT", "Hierarchy"), D("PICK_STATUS", "pick_status", "Pick status", "Picking"),
           D("PICKER", "picker", "Picker (HHT)", "Picking"), D("HU", "hu", "HU / crate", "Picking"),
           D("FIRST_SCAN", "first_scan", "First scan", "Picking"), D("LAST_SCAN", "last_scan", "Last scan", "Picking"),
           D("PGI_STATUS", "pgi_status", "PGI status"), D("LAST_REFRESHED", "last_refreshed", "Last refreshed")]
MEAS_PK = [M("to_qty", "TO qty", "sum", "TO_QTY"), M("picked", "Picked qty", "sum", "PICKED_QTY"),
           M("short", "Short qty", "sum", "SHORT_QTY"), M("diff", "Diff qty (picked - TO)", "sum", "DIFF_QTY"),
           M("lines", "TO lines", "sum", "LINE_CNT"), M("short_lines", "Short-picked lines", "sum", "SHORT_LINE_CNT"),
           M("nopick_lines", "Not-picked lines", "sum", "NOT_PICKED_LINE_CNT"), M("dos", "DOs", "count_distinct", "SAP_DO"),
           M("bins", "Bins", "count_distinct", "BIN"), M("pickers", "Pickers", "count_distinct", "PICKER"),
           M("refreshed_at", "Last refreshed", "max", "LAST_REFRESHED", "num", "last")]


def master(code, name, src, note, sort):
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    body = {"code": code, "name": name, "description": note, "source_object": src, "layer": "department",
            "owner_dept": "WAREHOUSE", "steward_name": "Anupam Singh", "sensitivity": "internal", "status": "live",
            "tags": TAGS, "refresh_note": note, "scope_column": None, "audience_roles": [], "cache_seconds": 900,
            "default_sort": None}
    if code not in existing:
        print(pulse.call("POST", "/api/v1/admin/masters", body))
    print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
    body["columns"] = pulse.call("GET", f"/api/v1/masters/{code}")["data"]["columns"]
    body["default_sort"] = sort
    print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def dataset(code, name, src, note, dims, meas):
    print(pulse.call("PUT", f"/api/v1/admin/bi/datasets/{code}", {
        "code": code, "name": name, "description": note, "source_object": src, "dimensions": dims, "measures": meas,
        "snapshot_dim": None, "scope_column": None, "status": "live", "audience_roles": [], "cache_seconds": 900,
        "refresh_note": note}))


def K(id, x, w, title, m, y=0):
    return {"id": id, "type": "kpi", "title": title, "dims": [], "measures": [m], "x": x, "y": y, "w": w, "h": 3}


def T(id, title, dims, meas, y, h, sort, limit=500, x=0, w=12, sdir="desc"):
    return {"id": id, "type": "table", "title": title, "dims": dims, "measures": meas, "x": x, "y": y, "w": w, "h": h,
            "limit": limit, "sort": {"by": sort, "dir": sdir}}


BAD = {"good": "down", "at": [-1]}


def dash_do():
    sl = [{"dim": "post_month"}, {"dim": "post_day"}, {"dim": "batch"}, {"dim": "day_flag"}, {"dim": "dc"},
          {"dim": "hub"}, {"dim": "store"}]
    dm = ["stores", "dos", "created_n", "failed_n", "noto_n", "plan_qty", "do_qty", "to_qty", "picked_qty", "pgi_done",
          "pgi_pend", "pgi_pend_qty", "deleted"]
    p1 = [K("k1", 0, 2, "Portal DOs", "dos"), K("k2", 2, 2, "DOs created", "created_n"), K("k3", 4, 2, "DOs failed", "failed_n"),
          K("k4", 6, 2, "SAP DO qty", "do_qty"), K("k5", 8, 2, "PGI done", "pgi_done"), K("k6", 10, 2, "PGI pending", "pgi_pend"),
          T("one", "One liner (day-wise, for business review)", ["post_day", "dc", "one_liner"], ["dos"], 3, 5,
            "post_day"),
          T("day", "Day-wise STO / DO / TO creation", ["post_day", "dc"], dm, 8, 7, "post_day"),
          T("res", "Result summary", ["status", "pgi_status"], ["dos", "do_qty"], 15, 5, "dos"),
          T("bat", "Batch-wise STO / DO / TO creation", ["post_day", "batch", "dc"],
            dm + ["bins_touched", "bins_empty", "bins_left_lt5", "bins_to_lt5"], 20, 7, "post_day")]
    bm = ["dos", "to_qty", "bins_touched", "bins_empty", "bins_left_lt5", "bins_to_lt5"]
    p7 = [K("b1", 0, 3, "Bins touched", "bins_touched"), K("b2", 3, 3, "Bins empty after picking", "bins_empty"),
          K("b3", 6, 3, "Bins with TO < 5 pcs", "bins_to_lt5"), K("b4", 9, 3, "Bins left with 1-4 pcs", "bins_left_lt5"),
          T("bb", "Batch-wise bin impact (allocation batch -> SAP TO bins)", ["post_day", "batch", "dc"], bm, 3, 6, "post_day"),
          T("bs", "Store-wise bin impact", ["batch", "dc", "hub", "store"], bm, 9, 8, "bins_touched"),
          T("bd", "DO-wise bin impact (bin counted on the DO taking most from it)", ["post_day", "batch", "dc", "store",
            "portal_do", "sap_do", "sap_to"], bm, 17, 10, "bins_touched", 5000)]
    p2 = [T("st", "Store-wise STO / DO / TO", ["dc", "hub", "store"], dm, 0, 14, "dos")]
    p3 = [T("det", "DO list - portal DO to SAP STO / DO / TO", ["post_day", "batch", "dc", "hub", "store", "portal_do",
            "do_group", "status", "sto", "sap_do", "sap_to", "pgi_status", "pgi_day", "posted_by"],
            ["plan_qty", "do_qty", "lines"], 0, 14, "plan_qty", 5000)]
    p4 = [K("f1", 0, 4, "DOs failed", "failed_n"), K("f2", 4, 4, "DO without TO", "noto_n"), K("f3", 8, 4, "Picklist qty failed", "plan_qty"),
          T("fr", "Failure reason", ["issue_type"], ["dos", "plan_qty"], 3, 4, "dos"),
          T("fb", "Failed DOs - bin / article split", ["post_day", "dc", "store", "portal_do", "issue_type", "issue_bin",
            "issue_article", "issue_plant", "sap_message"], ["need", "avail", "plan_qty"], 7, 12, "plan_qty", 5000)]
    p5 = [K("g1", 0, 4, "PGI pending DOs", "pgi_pend"), K("g2", 4, 4, "PGI pending qty", "pgi_pend_qty"),
          K("g3", 8, 4, "Oldest (days)", "pend_days"),
          T("ga", "PGI pending ageing", ["pgi_ageing", "dc"], ["pgi_pend", "pgi_pend_qty"], 3, 5, "pgi_pend"),
          T("gl", "DOs created but PGI pending", ["post_day", "dc", "hub", "store", "portal_do", "sto", "sap_do",
            "sap_to", "pgi_ageing"], ["pend_days", "pgi_pend_qty"], 8, 12, "pend_days", 5000)]
    p6 = [K("q1", 0, 2, "TO qty", "to_qty"), K("q2", 2, 2, "Picked qty", "picked_qty"),
          K("q3", 4, 3, "DOs fully picked", "pick_full"), K("q4", 7, 2, "DOs partly picked", "pick_part"),
          K("q5", 9, 3, "DOs pick not started", "pick_none"),
          T("qs", "Pick status", ["pick_status", "pgi_status"], ["dos", "to_qty", "picked_qty"], 3, 5, "dos"),
          T("qd", "DO-wise TO vs picked", ["post_day", "dc", "store", "portal_do", "sap_do", "sap_to", "pick_status",
            "picker", "pick_start", "pick_end", "pgi_status"], ["to_qty", "picked_qty"], 8, 12, "to_qty", 5000)]
    pages = [{"id": "p1", "name": "Summary", "slicers": sl, "visuals": p1},
             {"id": "p2", "name": "Store wise", "slicers": sl, "visuals": p2},
             {"id": "p3", "name": "DO list", "slicers": sl + [{"dim": "status"}, {"dim": "pgi_status"}], "visuals": p3},
             {"id": "p4", "name": "Failures (bin / article)", "slicers": sl + [{"dim": "issue_type"}], "visuals": p4,
              "filters": [{"dim": "created", "op": "in", "values": ["N"]}]},
             {"id": "p5", "name": "PGI pending", "slicers": sl + [{"dim": "pgi_ageing"}], "visuals": p5,
              "filters": [{"dim": "pgi_status", "op": "in", "values": ["PGI PENDING"]}]},
             {"id": "p6", "name": "TO vs picked (DO)", "slicers": sl + [{"dim": "pick_status"}, {"dim": "picker"}], "visuals": p6},
             {"id": "p7", "name": "Bin impact (batch)", "slicers": sl, "visuals": p7}]
    return {"name": "ZSTODO5 - DAILY STO / DO / TO CREATION", "category": "Warehouse", "visibility": "library",
            "status": "published", "dataset": DS_DO, "audience_roles": [], "description": NOTE_DO[:500],
            "definition": {"pages": pages, "colors": {m: BAD for m in ["failed_n", "noto_n", "pgi_pend"]}}}


def dash_gap():
    sl = [{"dim": "run_month"}, {"dim": "run_day"}, {"dim": "batch"}, {"dim": "dc"}, {"dim": "hub"}, {"dim": "store"}, {"dim": "seg"},
          {"dim": "div"}, {"dim": "maj_cat"}]
    gm = ["alloc", "sto_q", "planned", "created_q", "g_stock", "g_min", "g_sap", "g_sent", "g_total"]
    p1 = [K("a1", 0, 2, "Allocation qty", "alloc"), K("a2", 2, 2, "Created in SAP", "created_q"),
          K("a3", 4, 2, "Gap: no stock", "g_stock"), K("a4", 6, 2, "Gap: below min DO", "g_min"),
          K("a5", 8, 2, "Gap: SAP failed", "g_sap"), K("a6", 10, 2, "Total gap", "g_total"),
          T("ad", "Day-wise allocation -> SAP creation gap", ["run_day", "dc"], gm + ["stores", "arts"], 3, 6, "run_day"),
          T("ar", "Gap reason", ["gap_reason"], ["lines", "alloc", "g_total"], 9, 5, "g_total")]
    p2 = [T("ah", "Hierarchy gap (SEG > DIV > SUB DIV > MAJ CAT)", ["seg", "div", "sub_div", "maj_cat"], gm, 0, 14, "g_total")]
    p3 = [T("as", "Store-wise gap", ["dc", "hub", "store"], gm, 0, 14, "g_total")]
    p4 = [T("al", "Allocation lines with gap (store x article)", ["run_day", "dc", "store", "alloc_no", "maj_cat", "article",
            "gap_reason", "portal_dos"], gm, 0, 14, "g_total", 5000)]
    pages = [{"id": "p1", "name": "Summary", "slicers": sl, "visuals": p1},
             {"id": "p2", "name": "Hierarchy", "slicers": sl + [{"dim": "gap_reason"}], "visuals": p2},
             {"id": "p3", "name": "Store wise", "slicers": sl + [{"dim": "gap_reason"}], "visuals": p3},
             {"id": "p4", "name": "Gap lines", "slicers": sl + [{"dim": "gap_reason"}], "visuals": p4,
              "filters": [{"dim": "gap_flag", "op": "in", "values": ["GAP"]}]}]
    return {"name": "ZSTODO5 - ALLOCATION vs STO/DO GAP", "category": "Warehouse", "visibility": "library",
            "status": "published", "dataset": DS_GAP, "audience_roles": [], "description": NOTE_GAP[:500],
            "definition": {"pages": pages, "colors": {m: BAD for m in ["g_stock", "g_min", "g_sap", "g_total"]}}}


def dash_pick():
    sl = [{"dim": "post_month"}, {"dim": "post_day"}, {"dim": "batch"}, {"dim": "dc"}, {"dim": "store"},
          {"dim": "pick_status"}, {"dim": "picker"}]
    pm = ["dos", "lines", "to_qty", "picked", "short", "short_lines", "nopick_lines"]
    p1 = [K("t1", 0, 2, "TO qty", "to_qty"), K("t2", 2, 2, "Picked qty", "picked"), K("t3", 4, 2, "Short qty", "short"),
          K("t4", 6, 2, "TO lines", "lines"), K("t5", 8, 2, "Short-picked lines", "short_lines"),
          K("t6", 10, 2, "Not-picked lines", "nopick_lines"),
          T("td", "Day-wise picklist TO vs picked", ["post_day", "dc"], pm, 3, 6, "post_day"),
          T("ts", "Pick status", ["pick_status"], ["lines", "to_qty", "picked", "short"], 9, 5, "lines")]
    p2 = [T("tt", "TO-wise TO vs picked", ["post_day", "dc", "store", "portal_do", "sap_do", "sap_to", "pgi_status"],
            ["lines", "to_qty", "picked", "short", "short_lines", "nopick_lines", "pickers"], 0, 14, "to_qty", 5000)]
    p3 = [T("tl", "TO line vs picked (DO x article x bin)", ["post_day", "store", "sap_do", "sap_to", "to_items", "bin",
            "article", "maj_cat", "pick_status", "picker", "hu", "last_scan"], ["to_qty", "picked", "diff"], 0, 14,
            "to_qty", 5000)]
    p4 = [T("tp", "Picker-wise", ["picker", "dc"], ["dos", "lines", "to_qty", "picked", "short", "short_lines"], 0, 14,
            "picked")]
    p5 = [T("tb", "Short / not picked - bin x article", ["dc", "bin", "article", "maj_cat", "pick_status"],
            ["dos", "to_qty", "picked", "short"], 0, 14, "short", 5000)]
    pages = [{"id": "p1", "name": "Summary", "slicers": sl, "visuals": p1},
             {"id": "p2", "name": "TO wise", "slicers": sl, "visuals": p2},
             {"id": "p3", "name": "TO line detail", "slicers": sl + [{"dim": "bin"}, {"dim": "article"}], "visuals": p3},
             {"id": "p4", "name": "Picker wise", "slicers": sl, "visuals": p4},
             {"id": "p5", "name": "Short / not picked", "slicers": sl, "visuals": p5,
              "filters": [{"dim": "pick_status", "op": "in", "values": ["SHORT PICKED", "NOT PICKED"]}]}]
    return {"name": "ZSTODO5 - PICKLIST TO vs PICKED", "category": "Warehouse", "visibility": "library",
            "status": "published", "dataset": DS_PK, "audience_roles": [], "description": NOTE_PK[:500],
            "definition": {"pages": pages, "colors": {m: BAD for m in ["short", "short_lines", "nopick_lines"]}}}


def save_dash(rep, key):
    f = os.path.join(HERE, "pulse_dash_ids.json")
    ids = json.load(open(f)) if os.path.exists(f) else {}
    if key in ids:
        print(pulse.call("PUT", f"/api/v1/bi/reports/{ids[key]}", rep))
        return ids[key]
    r = pulse.call("POST", "/api/v1/bi/reports", rep)
    print(r)
    ids[key] = (r.get("data") or r)["id"]
    json.dump(ids, open(f, "w"), indent=1)
    return ids[key]


def folder(links):
    d = pulse.s.get(pulse.B + "/api/v1/reports/tree", params={"tree": TREE}).json()["data"]
    have = json.dumps([i for i in d["items"] if i.get("folder_id") == FOLDER_ID])
    for code, name, url, note in links:
        print(pulse.call("POST", "/api/v1/admin/reports", {
            "code": code, "name": name, "description": note, "layer": "department", "owner_dept": "WAREHOUSE",
            "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{FOLDER_ID}/items", {"kind": "report", "report_code": code}))


def test(did, ds):
    rep = pulse.call("GET", f"/api/v1/bi/reports/{did}")
    ok = bad = 0
    for p in (rep.get("data") or rep)["definition"]["pages"]:
        for v in p["visuals"]:
            body = {"dataset": ds, "dims": v["dims"], "measures": v["measures"], "limit": v.get("limit", 100),
                    "filters": p.get("filters", [])}
            if v.get("sort"):
                body["sort"] = v["sort"]
            r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=body)
            ok += r.status_code == 200
            bad += r.status_code != 200
            if r.status_code != 200:
                print(p["id"], v["id"], r.status_code, r.text[:300])
    print(ds, "visuals ok", ok, "fail", bad)


if __name__ == "__main__":
    master(MST_DO, "ZSTODO5 - STO / DO / TO list (Excel export)", SRC_DO, NOTE_DO, "POST_DAY")
    master(MST_GAP, "ZSTODO5 - allocation gap lines (Excel export)", SRC_GAP, NOTE_GAP, "RUN_DAY")
    master(MST_PK, "ZSTODO5 - TO line vs picked (Excel export)", SRC_PK, NOTE_PK, "POST_DAY")
    master(MST_BIN, "ZSTODO5 - batch bin impact, bin list (Excel export)", SRC_BIN, NOTE_BIN, "POST_DAY")
    dataset(DS_DO, "ZSTODO5 STO / DO / TO creation", SRC_DO, NOTE_DO, DIMS_DO, MEAS_DO)
    dataset(DS_GAP, "ZSTODO5 allocation vs STO/DO gap", SRC_GAP, NOTE_GAP, DIMS_GAP, MEAS_GAP)
    dataset(DS_PK, "ZSTODO5 picklist TO vs picked", SRC_PK, NOTE_PK, DIMS_PK, MEAS_PK)
    d1 = save_dash(dash_do(), "do")
    d2 = save_dash(dash_gap(), "gap")
    d3 = save_dash(dash_pick(), "pick")
    folder([("WM_ZSTODO5_DO_DASH", "ZSTODO5 - DAILY STO / DO / TO CREATION (dashboard)", f"{pulse.B}/reports/dynamic/{d1}", NOTE_DO),
            ("WM_ZSTODO5_GAP_DASH", "ZSTODO5 - ALLOCATION vs STO/DO GAP (dashboard)", f"{pulse.B}/reports/dynamic/{d2}", NOTE_GAP),
            ("WM_ZSTODO5_PICK_DASH", "ZSTODO5 - PICKLIST TO vs PICKED (dashboard)", f"{pulse.B}/reports/dynamic/{d3}", NOTE_PK),
            ("WM_ZSTODO5_TO_PICK_LINES", "ZSTODO5 - TO line vs picked (Excel export)", f"{pulse.B}/masters/view/{MST_PK}?sort=POST_DAY&dir=desc", NOTE_PK),
            ("WM_ZSTODO5_DO_LIST", "ZSTODO5 - STO / DO / TO list (Excel export)", f"{pulse.B}/masters/view/{MST_DO}?sort=POST_DAY&dir=desc", NOTE_DO),
            ("WM_ZSTODO5_GAP_LINES", "ZSTODO5 - allocation gap lines (Excel export)", f"{pulse.B}/masters/view/{MST_GAP}?sort=RUN_DAY&dir=desc", NOTE_GAP),
            ("WM_ZSTODO5_BATCH_BIN", "ZSTODO5 - batch bin impact, bin list (Excel export)", f"{pulse.B}/masters/view/{MST_BIN}?sort=POST_DAY&dir=desc", NOTE_BIN)])
    test(d1, DS_DO)
    test(d2, DS_GAP)
    test(d3, DS_PK)
    print("DASHBOARD DO ", f"{pulse.B}/reports/dynamic/{d1}")
    print("DASHBOARD GAP", f"{pulse.B}/reports/dynamic/{d2}")
    print("DASHBOARD PICK", f"{pulse.B}/reports/dynamic/{d3}")
