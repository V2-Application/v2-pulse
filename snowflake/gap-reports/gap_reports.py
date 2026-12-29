r"""GAP versions of library report folders (22-Dec-2026, V64150): "same to same" copies of a folder's dashboard (Gap · One liner)
and detailed reports (Gap · Detailed) that show only the gap rows. Each SET below is one folder:

  grc-putaway  SCM > RDC-OPS > REPORTS > INBOUND > GRC vs Putaway ("the gap condition is all pending putaway above 1 day")
               Gap = crate scanned at GRC, putaway still pending more than 1 day later (AGEING_DAYS > 1).
               Dashboard copy leaves out "Date wise - GRC crate count" (all crates, done ones too) and "PO GRC - HU vs Without HU"
               (GRC counts, not pending crates). SQL: V_WM_GRC_VS_PUTAWAY_GAP.sql
  ge-grc       SCM > RDC-OPS > REPORTS > INBOUND > RDC-FLOOR PENDING-RPT ("gate entry done GRC pending above 2 days")
               Gap = gate entry done, GRC still pending more than 2 days later (PENDING_DAYS > 2). All dashboard pages kept.
               SQL: V_WM_GE_GRC_PENDING_GAP.sql
  rdc-grc      SCM > RDC-OPS > REPORTS > INBOUND > RDC-GRC-RPT ("the gap condition is FLOOR PENDING > 2 DAYS")
               Gap = GRC document whose crates are still not put away more than 2 days after GRC (V_WM_PUTAWAY_PENDING_CRATES
               AGEING_DAYS > 2); the document's GRC lines as in the source. All dashboard pages kept + RDC GRC - Day wise GAP.
               SQL: V_WM_RDC_GRC_GAP.sql (repeats the live V_WM_RDC_GRC_DETAIL definition over its GOLD sources, no grant needed)
  rdc-grc-po   same folder, RDC GRC - Document / PO wise only ("PO qty VS ACT QTY MISMATCH"): rows of POs whose SAP ordered qty
               differs from their net GRC qty over all GRC documents, + PO QTY / ACT QTY / DIFF QTY / STATUS (SHORT / EXCESS).
               SQL: V_WM_RDC_GRC_PO_QTY_GAP.sql (built from GOLD.DT_RDC_GRC_DAILY, the DETAIL view's own source, so no grant
               needed). One-liner: a new dashboard (not a copy) on the PO-level view V_WM_RDC_GRC_PO_QTY_GAP_PO. The detailed
               report's default view hides the columns in `hide`.

Per set: the Snowflake gap views (the source views filtered to the gap), a BI dataset copy on the gap view, a copy of the dashboard
on it, and one gap master per detailed report (the source master's columns on its gap view). In the folder: the dashboard link
(matrix gap_one) and the masters (gap_detail); the library also puts them by name (GAP -> Gap side, DASHBOARD -> One liner).

Steps (env.bat's DB is the LIVE one):
  --stage    views + dataset, dashboard and masters as DRAFT, in the folder's Gap side for admins only (others see nothing)
  --publish  dataset / masters live, dashboard published, the folder entries for everyone
    call env.bat
    venv\Scripts\python.exe snowflake\gap-reports\gap_reports.py <set> --stage | --publish
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
HERE = os.path.dirname(__file__)
PREVIEW = ["PORTAL_ADMIN", "PLATFORM"]   # while staged, only admins see the library entries

SETS = {
    "grc-putaway": dict(
        folder="9751d99c-8a81-4985-b587-fc290f660c30",
        sql="V_WM_GRC_VS_PUTAWAY_GAP.sql",
        gap="Gap = crate scanned at GRC, putaway still pending more than 1 day later (ageing > 1 day).",
        src_dash="2d5dcb88-68b7-4289-9d78-394909d54944", drop_pages={"gall", "hu"},
        src_ds="wm_grc_vs_putaway", ds="wm_grc_vs_putaway_gap", ds_view="V_WM_GRC_VS_PUTAWAY_LINES_GAP",
        ds_suffix=" - GAP (pending > 1 day)",
        dash_code="WM_GRC_VS_PUTAWAY_GAP_DASHBOARD", dash_name="GRC vs Putaway Pending GAP Dashboard",
        tags=["warehouse", "putaway", "grc", "gap"],
        # (source master, gap master, gap view, title)
        details=[("wm-grc-vs-putaway-date", "wm-grc-vs-putaway-date-gap", "V_WM_GRC_VS_PUTAWAY_DATE_GAP", "GRC vs Putaway - Date wise GAP"),
                 ("wm-grc-vs-putaway-po", "wm-grc-vs-putaway-po-gap", "V_WM_GRC_VS_PUTAWAY_PO_GAP", "GRC vs Putaway - PO wise GAP"),
                 ("wm-putaway-pending-crates", "wm-putaway-pending-crates-gap", "V_WM_PUTAWAY_PENDING_CRATES_GAP",
                  "Putaway Pending Crates GAP")]),
    "ge-grc": dict(
        folder="f3c99717-7dd4-4e18-ae37-7e6acad38480",
        sql="V_WM_GE_GRC_PENDING_GAP.sql",
        gap="Gap = gate entry done, GRC still pending more than 2 days later (pending days > 2).",
        src_dash="782199d1-5394-4231-9555-218ea24660e5", drop_pages=set(),
        src_ds="wm_ge_grc_pending", ds="wm_ge_grc_pending_gap", ds_view="V_WM_GE_GRC_PENDING_DETAIL_GAP",
        ds_suffix=" - GAP (GRC pending > 2 days)",
        dash_code="WM_GE_GRC_PENDING_GAP_DASHBOARD", dash_name="GATE ENTRY GRC PENDING GAP Dashboard",
        tags=["warehouse", "gate entry", "grc", "gap"],
        details=[("wm-ge-grc-pending-date", "wm-ge-grc-pending-date-gap", "V_WM_GE_GRC_PENDING_DATE_GAP", "GE GRC PENDING - Day wise GAP"),
                 ("wm-ge-grc-pending-ge", "wm-ge-grc-pending-ge-gap", "V_WM_GE_GRC_PENDING_GE_GAP",
                  "GE GRC PENDING - Gate entry / PO wise GAP"),
                 ("wm-ge-grc-pending-detail", "wm-ge-grc-pending-detail-gap", "V_WM_GE_GRC_PENDING_DETAIL_GAP",
                  "GE GRC PENDING - Article details GAP")]),
    # 23-Dec-2026 (V64150: "gap reports of RDC GRC DAY WISE Dashboard / RDC GRC - Day wise, the gap condition is FLOOR PENDING > 2
    # DAYS, only this gap, exact one-liner and detailed like the given two reports"): all 6 dashboard pages kept
    "rdc-grc": dict(
        folder="6cff05fc-b4b0-4104-abb6-2e70394f4861",
        sql="V_WM_RDC_GRC_GAP.sql",
        gap="Gap = GRC document with crates still on the floor (not put away) more than 2 days after GRC (floor pending > 2 days).",
        src_dash="b3e9d62b-787a-4eeb-8d18-a187e085bbe7", drop_pages=set(),
        src_ds="wm_rdc_grc", ds="wm_rdc_grc_gap", ds_view="V_WM_RDC_GRC_DETAIL_GAP",
        ds_suffix=" - GAP (floor pending > 2 days)",
        dash_code="WM_RDC_GRC_GAP_DASHBOARD", dash_name="RDC GRC DAY WISE GAP Dashboard (FLOOR PENDING > 2 DAYS)",
        tags=["warehouse", "rdc", "grc", "floor pending", "gap"],
        # 23-Dec-2026 (V64150, resumed: "same for RDC GRC DAY WISE Dashboard / RDC GRC - Day wise"): the dashboard + Day wise only
        details=[("wm-rdc-grc-date", "wm-rdc-grc-date-gap", "V_WM_RDC_GRC_DATE_GAP", "RDC GRC - Day wise GAP (FLOOR PENDING > 2 DAYS)")]),
    # 23-Dec-2026 (V64150: "RDC GRC - Document / PO wise ... i need a gap report from this report, the condition is PO qty VS ACT QTY
    # MISMATCH"): the Document / PO wise report only (no dashboard), + PO QTY / ACT QTY / DIFF QTY / STATUS after NET QTY
    # 23-Dec-2026 (V64150: "these columns are my default view ... and create a one-liner dashboard of this gap report"): `hide` =
    # the columns off the default view (still in the column picker); the dashboard is a new one (dash_def) on a new PO-level
    # dataset (ds_def, view V_WM_RDC_GRC_PO_QTY_GAP_PO); src_dash / src_ds only lend owner, category and audience.
    "rdc-grc-po": dict(
        folder="6cff05fc-b4b0-4104-abb6-2e70394f4861",
        sql="V_WM_RDC_GRC_PO_QTY_GAP.sql",
        gap="Gap = PO qty (SAP) vs ACT qty (the PO's net GRC qty over all its GRC documents) mismatch: SHORT or EXCESS.",
        src_dash="b3e9d62b-787a-4eeb-8d18-a187e085bbe7", drop_pages=set(),
        src_ds="wm_rdc_grc", ds="wm_rdc_grc_po_qty_gap", ds_view="V_WM_RDC_GRC_PO_QTY_GAP_PO",
        ds_name="RDC GRC - PO qty vs ACT qty GAP (one row per PO)",
        dash_code="WM_RDC_GRC_PO_QTY_GAP_DASHBOARD", dash_name="RDC GRC PO qty vs ACT qty GAP Dashboard",
        tags=["warehouse", "rdc", "grc", "po qty", "gap"],
        details=[("wm-rdc-grc-doc", "wm-rdc-grc-doc-po-qty-gap", "V_WM_RDC_GRC_PO_QTY_GAP", "RDC GRC - Document / PO wise GAP (PO qty vs ACT qty)",
                  ("NET_QTY", [("PO_QTY", "number", "PO qty"), ("ACT_QTY", "number", "ACT qty (PO total)"),
                               ("DIFF_QTY", "number", "Diff qty (ACT - PO)"), ("STATUS", "text", "Status (SHORT / EXCESS)")]))],
        hide={"wm-rdc-grc-doc-po-qty-gap": ["GRC_TIME", "GRC_USER", "MAT_DOC_YEAR", "PO_DATE", "PURCH_GROUP", "VENDOR_CITY",
                                            "VEHICLE_NO", "GE_TO_GRC_DAYS", "HAS_REVERSAL", "ARTICLES", "NET_VALUE"]}),
    # 23-Dec-2026 (V64150: "RDC GRC - Article details, I need gap report of this report, condition is DELIVERY LOCATION VARIANCE -
    # PO VS ASN VS ACTUAL, both detailed report and one-liner"): ASN location = SRM SHIP_TO_DC; POs without an ASN left out
    # ("a missing ASN is a different gap")
    "rdc-grc-loc": dict(
        folder="6cff05fc-b4b0-4104-abb6-2e70394f4861",
        sql="V_WM_RDC_GRC_LOC_GAP.sql",
        gap="Gap = delivery location variance: PO plant (SAP) vs ASN ship-to DC (SRM) vs actual GRC RDC differ (POs without an ASN left out).",
        src_dash="b3e9d62b-787a-4eeb-8d18-a187e085bbe7", drop_pages=set(),
        src_ds="wm_rdc_grc", ds="wm_rdc_grc_loc_gap", ds_view="V_WM_RDC_GRC_LOC_GAP",
        ds_name="RDC GRC - Delivery location variance GAP (PO vs ASN vs actual)",
        dash_code="WM_RDC_GRC_LOC_GAP_DASHBOARD", dash_name="RDC GRC DELIVERY LOCATION VARIANCE GAP Dashboard (PO vs ASN vs ACTUAL)",
        tags=["warehouse", "rdc", "grc", "asn", "delivery location", "gap"],
        details=[("wm-rdc-grc-detail", "wm-rdc-grc-detail-loc-gap", "V_WM_RDC_GRC_LOC_GAP",
                  "RDC GRC - Article details GAP (DELIVERY LOCATION VARIANCE - PO vs ASN vs ACTUAL)",
                  ("PO_TYPE", [("PO_LOCATION", "text", "PO location (SAP plant)"), ("ASN_NO", "text", "ASN no"),
                               ("ASNS", "number", "ASNs on PO"), ("ASN_LOCATION", "text", "ASN location (ship-to DC)"),
                               ("ACTUAL_LOCATION", "text", "Actual location (GRC RDC)"),
                               ("LOC_VARIANCE", "text", "Location variance")]))]),
    # 23-Dec-2026 (V64150: "Hourly Scanning Dashboard / Hourly Scanning Report, I need gap report from these, the gap condition
    # is PRODUCTIVITY IS LESS THAN 95%, one-liner and detailed"): all dashboard pages kept
    "scm-hourly": dict(
        folder="4ad6bf89-7c34-45f6-ba53-54b9c482a8b4",
        sql="V_SCM_HOURLY_SCANNING_GAP.sql",
        gap="Gap = picker-days whose productivity (PERCENTAGE DAY = day ACT qty / benchmark) is below 95% (no benchmark left out).",
        src_dash="9d4624bb-7521-4c74-be0d-8c4b5bce0cfa", drop_pages=set(),
        src_ds="scm_hourly_scanning", ds="scm_hourly_scanning_gap", ds_view="V_SCM_HOURLY_SCANNING_GAP",
        ds_suffix=" - GAP (productivity < 95%)",
        dash_code="SCM_HOURLY_SCANNING_GAP_DASHBOARD", dash_name="Hourly Scanning GAP Dashboard (PRODUCTIVITY < 95%)",
        tags=["warehouse", "msa", "hourly scanning", "productivity", "gap"],
        details=[("scm-hourly-scanning", "scm-hourly-scanning-gap", "V_SCM_HOURLY_SCANNING_GAP",
                  "Hourly Scanning GAP Report (PRODUCTIVITY < 95%)")]),
    # 23-Dec-2026 (V64150: "DO vs Scanning - DONE DH24, gap report, condition: DO VS SCAN BIN WISE ACH LESS THAN 98%, one-liner
    # and detailed"): the library report (not the xlsb page), ACH per bin per DO end date; a new dashboard on the bin-day view
    "do-scan-bin": dict(
        # SCM > RDC-OPS > REPORTS > MSA > DO VS SCANNING > DO VS SCAN DONE (SCM > RDC-OPS > DO VS SCANNING REPORT is archived)
        folder="189702af-df93-4b40-a420-f108686df59a",
        sql="V_MSA_DO_SCAN_DONE_DH24_GAP.sql",
        gap="Gap = bin-days (BIN x DO end date) whose ACH (scan / net DO qty) is below 98%.",
        src_dash="085256c4-1fee-4b31-b640-138256282b23", drop_pages=set(),
        src_ds="msa_do_scan", ds="msa_do_scan_bin_gap", ds_view="V_MSA_DO_SCAN_DONE_DH24_BIN_GAP",
        ds_name="DO vs Scanning DONE DH24 - bin wise ACH < 98% GAP (bin x day)",
        dash_code="SCM_MSA_DO_SCAN_BIN_GAP_DASHBOARD", dash_name="DO vs Scanning - DONE DH24 GAP Dashboard (BIN WISE ACH < 98%)",
        tags=["warehouse", "msa", "do vs scanning", "bin", "gap"],
        details=[("scm-msa-do-scan-done-dh24", "scm-msa-do-scan-done-dh24-gap", "V_MSA_DO_SCAN_DONE_DH24_GAP",
                  "DO vs Scanning - DONE DH24 GAP (BIN WISE ACH < 98%)",
                  ("ACH_PCT", [("BIN_DAY_DO_QTY", "number", "BIN DAY NET DO QTY"), ("BIN_DAY_SCAN", "number", "BIN DAY SCAN"),
                               ("BIN_DAY_ACH_PCT", "number", "BIN DAY ACH %")]))]),
    # 23-Dec-2026 (V64150: "DO vs Scanning - picking dashboard, DO VS SCAN ARTICLE WISE LESS THAN 98%"): ACH per article per
    # DO start date per DC. One-liner = copy of the picking dashboard (all 5 pages) on the gap lines; detailed = a new report,
    # one row per gap article-day (the dashboard has no detailed report of its own to copy)
    "do-pick-art": dict(
        folder="189702af-df93-4b40-a420-f108686df59a",
        sql="V_BI_MSA_DO_PICK_ART_GAP.sql",
        gap="Gap = article-days (DC x DO start date x article) whose scan ACH (scan / net DO qty) is below 98%.",
        src_dash="d2e1c63e-9cae-55c2-83ef-2df56bed86f1", drop_pages=set(),
        src_ds="msa_do_pick", ds="msa_do_pick_art_gap", ds_view="V_BI_MSA_DO_PICK_ART_GAP",
        ds_suffix=" - GAP (article wise ACH < 98%)",
        dash_code="MSA_DO_PICK_ART_GAP_DASHBOARD", dash_name="DO vs Scanning - picking GAP Dashboard (ARTICLE WISE ACH < 98%)",
        tags=["warehouse", "msa", "do vs scanning", "article", "gap"],
        details=[(None, "msa-do-pick-art-gap", "V_BI_MSA_DO_PICK_ART_DAY_GAP",
                  "DO vs Scanning - ARTICLE WISE GAP (ACH < 98%)")],
        new_masters={"msa-do-pick-art-gap": dict(
            meta_from="scm-msa-do-scan-done-dh24", default_sort="DO_START_DATE",
            columns=[("DC", "text", "DC"), ("DO_START_DATE", "date", "DO START DATE"), ("ART", "text", "ARTICLE"),
                     ("MC_DESC", "text", "MC DESC"), ("DIVISION", "text", "DIVISION"), ("SEGMENT", "text", "SEGMENT"),
                     ("DOS", "number", "DOs"), ("STORES", "number", "STORES"), ("PICKERS", "number", "PICKERS"),
                     ("BINS", "number", "BINS"), ("LINES", "number", "LINES"), ("NET_DO_QTY", "number", "NET DO QTY"),
                     ("SCAN_QTY", "number", "SCAN QTY"), ("NOT_SCAN_QTY", "number", "NOT SCAN QTY"), ("V11_QTY", "number", "V11 QTY"),
                     ("OPEN_QTY", "number", "OPEN QTY"), ("PARTIAL_QTY", "number", "PARTIAL QTY"), ("ACH_PCT", "number", "ACH %"),
                     ("ACH_BAND", "text", "ACH BAND"), ("REFRESHED_AT", "datetime", "REFRESHED AT")])}),
    # 23-Dec-2026 (V64150: "DO PENDING - dashboard / DO wise (full export) / DH24 / DW01, gap condition DO CREATED PICKING PENDING
    # > 1 DAY, one-liner and detailed"; both pending types): copies of the three dashboards on the gap lines (one dataset) and the
    # DO wise + line detail exports on the gap views. WAREHOUSE > ... > DO VS SCAN PENDING > DO PEND RPT, Gap side.
    "do-pend": dict(
        folder="a5c75852-0cb9-45de-920b-e214c14ef2d9",
        sql="V_WM_DO_PEND_GAP.sql",
        gap="Gap = DOs created more than 1 day ago (DO date 2+ days back) whose picking is still pending (picking not started or "
            "partially picked, DO open).",
        src_dash="e02cf15b-756f-46e5-a4a8-452f976159ef", drop_pages=set(),
        src_ds="wm_do_pend", ds="wm_do_pend_gap", ds_view="V_WM_DO_PEND_LINES_PT_GAP",
        ds_suffix=" - GAP (picking pending > 1 day)",
        dash_code="WM_DO_PEND_GAP_DASHBOARD", dash_name="DO PENDING - GAP dashboard (PICKING PENDING > 1 DAY)",
        tags=["warehouse", "do pending", "picking", "gap"],
        details=[("scm-do-pend-do-wise", "scm-do-pend-do-wise-gap", "V_WM_DO_PEND_DO_WISE_GAP",
                  "DO PENDING - DO wise GAP (PICKING PENDING > 1 DAY)"),
                 ("wm-do-pend-lines", "wm-do-pend-lines-gap", "V_WM_DO_PEND_LINES_PT_GAP",
                  "DO PENDING - line detail GAP (PICKING PENDING > 1 DAY)")]),
    # 28-Dec-2026 (user: "GRT PUTAWAY PENDING>1 DAY, dashboard under GAP > One liner and a gap report in Detailed"):
    # copy of GRT Scanning & Putaway Dashboard (all 4 pages) + GRT Putaway (ZWM_GRT_PUTWAY) on the gap rows, + AGEING_DAYS
    "grt-putaway": dict(
        folder="dadbaeaa-03b7-489e-b0ee-7bdec10cf619",   # SCM > RDC-OPS > REPORTS > MSA > RDC-GRT-PUTAWAY-RPT
        sql="V_WM_GRT_PUTWAY_GAP.sql",
        gap="Gap = store-GRT crate scanned at the RDC, putaway (storage bin) still pending more than 1 day later (ageing > 1 day).",
        src_dash="8fcda09e-c005-4a7e-ac16-2d91e4851d8e", drop_pages=set(),
        src_ds="wm_grt_putway", ds="wm_grt_putway_gap", ds_view="V_WM_GRT_PUTWAY_BI3_GAP",
        ds_suffix=" - GAP (putaway pending > 1 day)",
        dash_code="WM_GRT_PUTWAY_GAP_DASHBOARD", dash_name="GRT Scanning & Putaway GAP Dashboard (PUTAWAY PENDING > 1 DAY)",
        tags=["warehouse", "grt", "putaway", "gap"],
        details=[("wm-grt-putway", "wm-grt-putway-gap", "V_WM_GRT_PUTWAY_GAP", "GRT Putaway GAP (PUTAWAY PENDING > 1 DAY)",
                  ("SCAN_DATE", [("AGEING_DAYS", "number", "Ageing days")]))]),
    # 29-Dec-2026 (user: "ALLOCATION VS DO, gap report with parameter ALLOCATION VS DO QTY DIFF under detailed GAP"): the DETAILED
    # REPORT on DIFF_QTY <> 0 + GAP_TYPE, in its own sub-folder (as the source report). The SUMMARY REPORT gap made the same day was
    # removed on request ("remove this report but create a one liner dashboard ... acc to the detailed report"): one-liner = copy of
    # DETAILED REPORT - Dashboard (all 3 pages) on the detailed gap view, + GAP TYPE field / slicer and a Diff qty by GAP TYPE donut.
    "alc-do-detail": dict(
        folder="37c14c45-7bc8-4292-9279-a264c87ade61",   # ... > MSA > ALLOCATION VS DO > DETAILED REPORT
        sql="V_SCM_ALC_DO_GAP.sql",
        gap="Gap = allocation vs DO qty difference: DIFF QTY (ALLOC QTY - DO QTY) is not 0 (GAP TYPE: NO DO / ALLOC > DO / DO > ALLOC).",
        src_dash="712e2c27-8825-49d6-a471-2dace2b21e29", drop_pages=set(),
        src_ds="scm_alc_do_detail", ds="scm_alc_do_detail_gap", ds_view="V_SCM_ALC_DO_DETAIL_GAP",
        ds_suffix=" - GAP (alloc vs DO qty diff)",
        dash_code="SCM_ALC_DO_DETAIL_GAP_DASHBOARD", dash_name="ALLOCATION VS DO GAP Dashboard (ALLOCATION VS DO QTY DIFF)",
        tags=["warehouse", "allocation", "do", "gap"],
        ds_extra_dims=[{"key": "gap_type", "label": "GAP TYPE", "col": "GAP_TYPE", "type": "text", "group": "Gap"}],
        # the donut goes in the chart row (y 8): three charts of width 4 instead of two of 6 (user: "uneven in last, place it above")
        dash_extra={"slicer": "gap_type",
                    "layout": {"p11": {"v8": {"w": 4}, "v9": {"x": 4, "w": 4}}},
                    "visuals": {"p11": [{"id": "g1", "type": "donut", "title": "Diff qty by GAP TYPE", "dims": ["gap_type"],
                                         "measures": ["diff_qty"], "limit": 10, "x": 8, "y": 8, "w": 4, "h": 6}]}},
        details=[("scm-alc-do-detail", "scm-alc-do-detail-gap", "V_SCM_ALC_DO_DETAIL_GAP",
                  "DETAILED REPORT GAP (ALLOCATION VS DO QTY DIFF)", ("DIFF_QTY", [("GAP_TYPE", "text", "GAP TYPE")]))]),
    # 29-Dec-2026 (user: "DO VS PICKING QTY DIFF, same for this parameter"): same folder, DO qty (DETAILED REPORT) vs MSA picking
    # scan qty (PULSE.MSA_DO_PICK) per DO. Dataset = copy of scm_alc_do_detail on the gap view + PICK / DIFF / GAP TYPE; the
    # dashboard keeps the DETAILED REPORT - Dashboard layout with DO vs picking measures (dash_def below), 3rd page = no picking data.
    "alc-do-pick": dict(
        folder="37c14c45-7bc8-4292-9279-a264c87ade61",   # ... > MSA > ALLOCATION VS DO > DETAILED REPORT
        sql="V_SCM_ALC_DO_PICK_GAP.sql",
        gap="Gap = DO vs picking qty difference: DO QTY (SAP DO) - PICKING QTY (MSA picking scan qty of the DO) is not 0 "
            "(GAP TYPE: DO > PICK / PICK > DO / NO PICKING DATA).",
        src_dash="712e2c27-8825-49d6-a471-2dace2b21e29", drop_pages=set(),
        src_ds="scm_alc_do_detail", ds="scm_alc_do_pick_gap", ds_view="V_SCM_ALC_DO_PICK_GAP",
        ds_suffix=" - GAP (DO vs picking qty diff)",
        dash_code="SCM_ALC_DO_PICK_GAP_DASHBOARD", dash_name="DO VS PICKING GAP Dashboard (DO VS PICKING QTY DIFF)",
        tags=["warehouse", "allocation", "do", "picking", "gap"],
        ds_extra_dims=[{"key": "gap_type", "label": "GAP TYPE", "col": "GAP_TYPE", "type": "text", "group": "Gap"}],
        ds_extra_measures=[_m for _m in [
            {"key": "pick_qty", "label": "Picking qty", "col": "PICK_QTY", "agg": "sum", "format": "num", "time_agg": "sum"},
            {"key": "do_pick_diff", "label": "DO - picking diff", "col": "DO_PICK_DIFF", "agg": "sum", "format": "num",
             "time_agg": "sum"},
            {"key": "pick_pct", "label": "Picking % of DO", "col": None, "agg": "ratio", "format": "pct", "num": "pick_qty",
             "den": "do_qty"}]],
        details=[("scm-alc-do-detail", "scm-alc-do-detail-pick-gap", "V_SCM_ALC_DO_PICK_GAP",
                  "DETAILED REPORT GAP (DO VS PICKING QTY DIFF)",
                  ("DIFF_QTY", [("PICK_QTY", "number", "PICKING QTY"), ("DO_PICK_DIFF", "number", "DO - PICKING DIFF"),
                                ("GAP_TYPE", "text", "GAP TYPE")]))]),
    # 29-Dec-2026 ("MP PRODUCTIVITY LESS THAN 95%, same for this report"): MANPOWER PRODUCTIVITY SUMMARY (RDC-OPS > REPORTS >
    # CENTRAL REPORTS). One-liner = copy of its dashboard (all 3 pages) on the gap rows; detailed = a new report (the folder
    # has no detailed report of its own), one row per employee x day x process of the gap employee-days
    "mp-prod": dict(
        folder="d0fbc69d-c6cd-4090-b358-ab3f489bedaa",
        sql="V_WM_MANPOWER_PROD_GAP.sql",
        gap="Gap = employee-days whose productivity (done qty / BGT qty over the day's benchmark rows) is below 95% "
            "(no benchmark left out).",
        src_dash="0ca92915-4e81-4cb0-a520-504999bc57e4", drop_pages=set(),
        src_ds="wm_manpower_prod", ds="wm_manpower_prod_gap", ds_view="V_WM_MANPOWER_PROD_GAP",
        ds_suffix=" - GAP (productivity < 95%)",
        dash_code="WM_MANPOWER_PROD_GAP_DASHBOARD", dash_name="MANPOWER PRODUCTIVITY GAP Dashboard (MP PRODUCTIVITY < 95%)",
        tags=["warehouse", "manpower", "productivity", "gap"],
        details=[(None, "wm-manpower-prod-gap", "V_WM_MANPOWER_PROD_GAP", "MANPOWER PRODUCTIVITY GAP Report (MP PRODUCTIVITY < 95%)")],
        new_masters={"wm-manpower-prod-gap": dict(
            meta_from="scm-hourly-scanning", default_sort="WORK_DATE",
            columns=[("WORK_DATE", "date", "DATE"), ("EMP_CODE", "text", "EMP CODE"), ("EMP_NAME", "text", "EMP NAME"),
                     ("DESIG", "text", "DESIGNATION"), ("EMP_TYPE", "text", "EMP TYPE"), ("OLD_NEW", "text", "OLD / NEW"),
                     ("REPORTING_PERSON", "text", "REPORTING PERSON"), ("SHIFT", "text", "SHIFT"),
                     ("DEPARTMENT", "text", "DEPARTMENT"), ("SUB_DEPARTMENT", "text", "SUB DEPARTMENT"),
                     ("GOODS_DIV", "text", "GOODS DIV"), ("PROCESS", "text", "PROCESS"), ("SUB_PROCESS", "text", "SUB PROCESS"),
                     ("WORK_HRS", "number", "WORK HRS"), ("BENCHMARK", "number", "BENCHMARK (QTY / 8 H)"),
                     ("BGT_QTY", "number", "BGT QTY"), ("TD_DONE_QTY", "number", "DONE QTY"), ("GAP_QTY", "number", "DONE - BGT QTY"),
                     ("ROW_PROD_PCT", "number", "PRODUCTIVITY %"), ("PROD_BAND", "text", "PRODUCTIVITY BAND"),
                     ("DAY_BGT_QTY", "number", "DAY BGT QTY"), ("DAY_DONE_QTY", "number", "DAY DONE QTY"),
                     ("DAY_PROD_PCT", "number", "DAY PRODUCTIVITY %"), ("REMARKS", "text", "REMARKS"),
                     ("LAST_REFRESHED", "text", "LAST REFRESHED")])}),
    # 29-Dec-2026 ("DEPT BGT VS ACT MP DIFF, same with this report, in RDC-OPS > REPORTS > HR > RDC-ATTENDENCE-RPT"): SECOND
    # ATTENDANCE REPORT. Gap = department-days whose actual MP (ACT TTL) <> budget MP (BGT TTL). One-liner = copy of its dashboard
    # (all 3 pages) on the gap departments' process x role rows, detailed = copy of the report on their dept / process / detail lines
    "dc-att-dept": dict(
        folder="8d8b57c9-80c8-4e47-86c0-71a64409c066",   # RDC-OPS > REPORTS > HR > RDC-ATTENDENCE-RPT
        sql="V_DC_SECOND_ATT_GAP.sql",
        gap="Gap = departments (report date x site x dept) whose actual manpower (ACT TTL) is not equal to the budget manpower "
            "(BGT TTL) (GAP TYPE: SHORT / EXCESS / NO BUDGET).",
        src_dash="ca8021c1-5981-46c3-8b19-3a34df012a8b", drop_pages=set(),
        src_ds="dc_second_att", ds="dc_second_att_dept_gap", ds_view="V_DC_SECOND_ATT_ROLE_GAP",
        ds_suffix=" - GAP (dept BGT vs ACT MP diff)",
        dash_code="DC_SECOND_ATT_DEPT_GAP_DASHBOARD", dash_name="SECOND ATTENDANCE GAP Dashboard (DEPT BGT VS ACT MP DIFF)",
        tags=["warehouse", "hr", "attendance", "manpower", "gap"],
        ds_extra_dims=[{"key": "gap_type", "label": "GAP TYPE", "col": "GAP_TYPE", "type": "text", "group": "Gap"}],
        ds_extra_measures=[{"key": "mp_diff", "label": "ACT - BGT MP diff", "col": "MP_DIFF", "agg": "sum", "format": "num",
                            "time_agg": "last"}],
        dash_extra={"slicer": "gap_type",
                    "layout": {"p11": {"v10": {"dims": ["site", "dept", "gap_type"],
                                               "measures": ["procs", "bgt_v2", "bgt_cont", "bgt", "act_v2", "act_cont", "act",
                                                            "mp_diff", "td_v2", "td_cont", "td", "absent", "short"]}}},
                    "visuals": {"p11": [{"id": "g1", "type": "bar", "title": "ACT - BGT MP diff by department", "dims": ["dept"],
                                         "measures": ["mp_diff"], "sort": {"by": "mp_diff", "dir": "desc"}, "limit": 20,
                                         "x": 0, "y": 26, "w": 12, "h": 6}]}},
        details=[("dc-second-att-report", "dc-second-att-dept-gap", "V_DC_SECOND_ATT_GAP",
                  "SECOND ATTENDANCE GAP REPORT (DEPT BGT VS ACT MP DIFF)",
                  ("ACT_TTL", [("DEPT_BGT", "number", "DEPT BGT MP"), ("DEPT_ACT", "number", "DEPT ACT MP"),
                               ("DEPT_DIFF", "number", "DEPT ACT - BGT MP DIFF"), ("GAP_TYPE", "text", "GAP TYPE")]))]),
    # 29-Dec-2026 ("PUNCHING DONE BUT SECONDARY ATTENDANCE PENDING, same for this report in same folder"): HRMS punched employees vs
    # DC Ops second attendance present per site x day (DC Ops has counts only, no employee codes). A new dataset + dashboard
    # (ds_def / dash_def below) and a new detailed report, one row per gap site-day
    "dc-att-punch": dict(
        folder="8d8b57c9-80c8-4e47-86c0-71a64409c066",   # RDC-OPS > REPORTS > HR > RDC-ATTENDENCE-RPT
        sql="V_DC_SECOND_ATT_PUNCH_GAP.sql",
        gap="Gap = RDC site-days where employees with an HRMS biometric punch are more than the employees present in the DC Ops "
            "second attendance (PENDING = punched - second attendance present).",
        src_dash="ca8021c1-5981-46c3-8b19-3a34df012a8b", drop_pages=set(),
        src_ds="dc_second_att", ds="dc_second_att_punch_gap", ds_view="V_DC_SECOND_ATT_PUNCH_GAP",
        ds_name="SECOND ATTENDANCE - punching done, second attendance pending GAP (site x day)",
        dash_code="DC_SECOND_ATT_PUNCH_GAP_DASHBOARD",
        dash_name="SECOND ATTENDANCE GAP Dashboard (PUNCHING DONE BUT SECONDARY ATTENDANCE PENDING)",
        tags=["warehouse", "hr", "attendance", "punch", "gap"],
        details=[(None, "dc-second-att-punch-gap", "V_DC_SECOND_ATT_PUNCH_GAP",
                  "SECOND ATTENDANCE GAP REPORT (PUNCHING DONE BUT SECONDARY ATTENDANCE PENDING)")],
        new_masters={"dc-second-att-punch-gap": dict(
            meta_from="dc-second-att-report", default_sort="REPORT_DATE",
            columns=[("REPORT_DATE", "date", "DATE"), ("SITE", "text", "SITE"), ("HRMS_EMPS", "number", "HRMS EMPLOYEES"),
                     ("PUNCHED", "number", "PUNCHING DONE (HRMS)"), ("MIS_PUNCH", "number", "OF WHICH MISS PUNCH"),
                     ("SEC_PRESENT_V2", "number", "2ND ATT PRESENT V2"), ("SEC_PRESENT_CONT", "number", "2ND ATT PRESENT CONT."),
                     ("SEC_PRESENT", "number", "2ND ATT PRESENT TTL"), ("PENDING", "number", "2ND ATTENDANCE PENDING"),
                     ("PENDING_PCT", "number", "PENDING % OF PUNCHED"), ("SEC_ACT", "number", "2ND ATT ACT (ON A LINE)"),
                     ("NO_SECTION_ACT", "number", "NO HOME SECTION (NOT ON A LINE)"),
                     ("LAST_REFRESHED", "text", "LAST REFRESHED")])}),
    # 29-Dec-2026 ("MISS PUNCH GAP REPORT, same for this report in same folder"): HRMS miss punches (MIS = 1) of the RDC
    # employees, one row per employee-day. A new dataset + dashboard (ds_def / dash_def below) and a new detailed report
    "dc-miss-punch": dict(
        folder="8d8b57c9-80c8-4e47-86c0-71a64409c066",   # RDC-OPS > REPORTS > HR > RDC-ATTENDENCE-RPT
        sql="V_DC_MISS_PUNCH_GAP.sql",
        gap="Gap = RDC employee-days with a miss punch in HRMS (status MIS: a single punch, no punch-out).",
        src_dash="ca8021c1-5981-46c3-8b19-3a34df012a8b", drop_pages=set(),
        src_ds="dc_second_att", ds="dc_miss_punch_gap", ds_view="V_DC_MISS_PUNCH_GAP",
        ds_name="RDC MISS PUNCH GAP (HRMS, employee x day)",
        dash_code="DC_MISS_PUNCH_GAP_DASHBOARD", dash_name="MISS PUNCH GAP Dashboard (RDC HRMS MISS PUNCH)",
        tags=["warehouse", "hr", "attendance", "miss punch", "gap"],
        details=[(None, "dc-miss-punch-gap", "V_DC_MISS_PUNCH_GAP", "MISS PUNCH GAP REPORT (RDC HRMS MISS PUNCH)")],
        new_masters={"dc-miss-punch-gap": dict(
            meta_from="dc-second-att-report", default_sort="ATTENDANCE_DATE",
            columns=[("ATTENDANCE_DATE", "date", "DATE"), ("SITE", "text", "SITE"), ("LOCATION", "text", "LOCATION"),
                     ("E_CODE", "text", "E CODE"), ("NAME", "text", "NAME"), ("EMP_TYPE", "text", "V2 / CONTRACT"),
                     ("DEPARTMENT", "text", "DEPARTMENT"), ("DESIGNATION", "text", "DESIGNATION"), ("SHIFT", "text", "SHIFT"),
                     ("ATTENDANCE_STATUS", "text", "HRMS STATUS"), ("PUNCH_TIME", "text", "PUNCH TIME (ONLY PUNCH)"),
                     ("VALID_PUNCHES", "number", "VALID PUNCHES"), ("PUNCH_SOURCE", "text", "PUNCH SOURCE"),
                     ("MONTH_MISS_PUNCHES", "number", "MISS PUNCHES IN MONTH"), ("LAST_REFRESHED", "text", "LAST REFRESHED")])}),
}
_PS = [{"dim": d} for d in ("alloc_date", "rdc", "st_type", "hub", "gap_type")]
_PS2 = _PS[:4] + [{"dim": "store"}, {"dim": "alloc_no"}, {"dim": "gap_type"}]
_PT = ["do_qty", "pick_qty", "do_pick_diff", "pick_pct", "dos", "stores"]
SETS["alc-do-pick"]["dash_def"] = {"pages": [
    {"id": "p11", "name": "Summary", "slicers": _PS, "visuals": [
        {"id": "v1", "type": "kpi", "title": "DO qty", "dims": [], "measures": ["do_qty"], "x": 0, "y": 0, "w": 2, "h": 2},
        {"id": "v2", "type": "kpi", "title": "Picking qty", "dims": [], "measures": ["pick_qty"], "x": 2, "y": 0, "w": 2, "h": 2},
        {"id": "v3", "type": "kpi", "title": "DO - picking diff", "dims": [], "measures": ["do_pick_diff"], "x": 4, "y": 0, "w": 2, "h": 2},
        {"id": "v4", "type": "kpi", "title": "Picking % of DO", "dims": [], "measures": ["pick_pct"], "x": 6, "y": 0, "w": 2, "h": 2},
        {"id": "v5", "type": "kpi", "title": "DO count", "dims": [], "measures": ["dos"], "x": 8, "y": 0, "w": 2, "h": 2},
        {"id": "v6", "type": "kpi", "title": "Stores", "dims": [], "measures": ["stores"], "x": 10, "y": 0, "w": 2, "h": 2},
        {"id": "v7", "type": "column", "title": "DO qty vs picking qty by allocation no", "dims": ["alloc_no"],
         "measures": ["do_qty", "pick_qty"], "sort": {"by": "alloc_no", "dir": "asc"}, "limit": 40, "x": 0, "y": 2, "w": 12, "h": 6},
        {"id": "v8", "type": "bar", "title": "DO - picking diff by store (top 20)", "dims": ["store_nm"], "measures": ["do_pick_diff"],
         "sort": {"by": "do_pick_diff", "dir": "desc"}, "limit": 20, "x": 0, "y": 8, "w": 4, "h": 6},
        {"id": "v9", "type": "donut", "title": "DO count by RDC", "dims": ["rdc_nm"], "measures": ["dos"], "limit": 5,
         "x": 4, "y": 8, "w": 4, "h": 6},
        {"id": "g1", "type": "donut", "title": "DO count by GAP TYPE", "dims": ["gap_type"], "measures": ["dos"], "limit": 10,
         "x": 8, "y": 8, "w": 4, "h": 6},
        {"id": "v10", "type": "table", "title": "Allocation wise", "dims": ["alloc_no", "rdc"], "measures": _PT,
         "sort": {"by": "alloc_no", "dir": "desc"}, "limit": 1000, "x": 0, "y": 14, "w": 12, "h": 11}]},
    {"id": "p13", "name": "DO wise", "slicers": _PS2, "visuals": [
        {"id": "t1", "type": "table", "title": "DO vs picking (allocation x store x DO)",
         "dims": ["alloc_date", "rdc", "store", "store_nm", "st_type", "hub", "alloc_no", "do_no", "gap_type"],
         "measures": ["do_qty", "pick_qty", "do_pick_diff", "pick_pct"], "sort": {"by": "do_pick_diff", "dir": "desc"},
         "limit": 1000, "x": 0, "y": 0, "w": 12, "h": 12}]},
    {"id": "p15", "name": "No picking data", "slicers": _PS2[:6], "filters": [{"op": "in", "dim": "gap_type", "values": ["NO PICKING DATA"]}],
     "visuals": [
        {"id": "t2", "type": "table", "title": "DOs not in the MSA picking data",
         "dims": ["alloc_date", "rdc", "store", "store_nm", "st_type", "hub", "alloc_no", "do_no", "do_date"],
         "measures": ["do_qty"], "sort": {"by": "alloc_date", "dir": "desc"}, "limit": 1000, "x": 0, "y": 0, "w": 12, "h": 12}]}]}
for _dc, _id in (("DH24", "18c4ef03-ae7d-470e-ab4f-baff767dee77"), ("DW01", "2babc04f-1d3d-4af7-bc1d-82db54a07815")):
    SETS["do-pend-" + _dc.lower()] = dict(SETS["do-pend"], src_dash=_id, details=[],
                                          dash_code="WM_DO_PEND_%s_GAP_DASHBOARD" % _dc,
                                          dash_name="DO PENDING - %s GAP (PICKING PENDING > 1 DAY)" % _dc)


def _dim(key, label, col, typ="text", group="PO", grain=None):
    d = {"key": key, "label": label, "col": col, "type": typ, "group": group}
    if grain:
        d["grain"] = grain
    return d


def _mes(key, label, col=None, agg="sum", fmt="num", **kw):
    m = {"key": key, "label": label, "col": col, "agg": agg, "format": fmt, **kw}
    if agg not in ("ratio", "growth"):
        m["time_agg"] = "sum"
    return m


def _vis(id_, type_, title, x, y, w, h, dims=(), measures=(), **kw):
    return {"id": id_, "type": type_, "title": title, "dims": list(dims), "measures": list(measures), "x": x, "y": y, "w": w, "h": h, **kw}


SETS["dc-att-punch"]["ds_def"] = dict(
    dimensions=[_dim("report_date", "Date", "REPORT_DATE", "date", "Time"),
                _dim("report_month", "Month", "REPORT_DATE", "date", "Period", "month"),
                _dim("site", "Site", "SITE", group="Site")],
    measures=[_mes("site_days", "Gap site-days", "SITE_DAY", "count_distinct"),
              _mes("punched", "Punching done (HRMS)", "PUNCHED"), _mes("mis", "Of which miss punch", "MIS_PUNCH"),
              _mes("present", "2nd att present", "SEC_PRESENT"), _mes("present_v2", "2nd att present V2", "SEC_PRESENT_V2"),
              _mes("present_cont", "2nd att present cont.", "SEC_PRESENT_CONT"), _mes("pending", "2nd attendance pending", "PENDING"),
              _mes("pending_pct", "Pending % of punched", agg="ratio", fmt="pct", num="pending", den="punched"),
              _mes("no_section", "No home section (not on a line)", "NO_SECTION_ACT"),
              {"key": "refreshed_at", "label": "Last refreshed", "col": "LAST_REFRESHED", "agg": "max", "format": "num",
               "time_agg": "last"}])
_PT2 = ["site_days", "punched", "present", "pending", "pending_pct", "mis", "no_section"]
SETS["dc-att-punch"]["dash_def"] = {"pages": [{
    "id": "p1", "name": "Summary", "slicers": [{"dim": "report_date"}, {"dim": "site"}],
    "visuals": [
        _vis("k1", "kpi", "Gap site-days", 0, 0, 2, 3, measures=["site_days"]),
        _vis("k2", "kpi", "Punching done (HRMS)", 2, 0, 2, 3, measures=["punched"]),
        _vis("k3", "kpi", "2nd att present", 4, 0, 2, 3, measures=["present"]),
        _vis("k4", "kpi", "2nd attendance pending", 6, 0, 2, 3, measures=["pending"]),
        _vis("k5", "kpi", "Pending % of punched", 8, 0, 2, 3, measures=["pending_pct"]),
        _vis("lastref", "table", "Last refreshed", 10, 0, 2, 3, measures=["refreshed_at"], totals=False),
        _vis("c1", "column", "Punching done vs 2nd att present by date", 0, 3, 12, 6, dims=["report_date"],
             measures=["punched", "present"], sort={"by": "report_date", "dir": "asc"}, limit=62),
        _vis("c2", "column", "2nd attendance pending by date", 0, 9, 8, 6, dims=["report_date"], measures=["pending"],
             sort={"by": "report_date", "dir": "asc"}, limit=62),
        _vis("c3", "donut", "2nd attendance pending by site", 8, 9, 4, 6, dims=["site"], measures=["pending"], limit=10),
        _vis("t1", "table", "Site wise", 0, 15, 12, 4, dims=["site"], measures=_PT2, sort={"by": "pending", "dir": "desc"}, limit=20),
        _vis("t2", "table", "Site x date", 0, 19, 12, 10, dims=["report_date", "site"],
             measures=["punched", "mis", "present_v2", "present_cont", "present", "pending", "pending_pct", "no_section"],
             sort={"by": "report_date", "dir": "desc"}, limit=1000)]}]}

SETS["dc-miss-punch"]["ds_def"] = dict(
    dimensions=[_dim("att_date", "Date", "ATTENDANCE_DATE", "date", "Time"),
                _dim("att_month", "Month", "ATTENDANCE_DATE", "date", "Period", "month"),
                _dim("site", "Site", "SITE", group="Site"), _dim("emp", "Employee (code - name)", "EMP", group="Employee"),
                _dim("e_code", "E code", "E_CODE", group="Employee"), _dim("emp_type", "V2 / contract", "EMP_TYPE", group="Employee"),
                _dim("dept", "Department", "DEPARTMENT", group="Employee"), _dim("desig", "Designation", "DESIGNATION", group="Employee"),
                _dim("shift", "Shift", "SHIFT", group="Employee")],
    measures=[_mes("miss", "Miss punches (emp x day)", "SITE_DAY", "count"), _mes("emps", "Employees", "E_CODE", "count_distinct"),
              _mes("days", "Site-days", "SITE_DAY", "count_distinct"),
              {"key": "refreshed_at", "label": "Last refreshed", "col": "LAST_REFRESHED", "agg": "max", "format": "num",
               "time_agg": "last"}])
SETS["dc-miss-punch"]["dash_def"] = {"pages": [{
    "id": "p1", "name": "Summary",
    "slicers": [{"dim": d} for d in ("att_date", "site", "emp_type", "dept", "desig", "shift", "emp")],
    "visuals": [
        _vis("k1", "kpi", "Miss punches", 0, 0, 3, 3, measures=["miss"]),
        _vis("k2", "kpi", "Employees", 3, 0, 3, 3, measures=["emps"]),
        _vis("k3", "kpi", "Site-days", 6, 0, 2, 3, measures=["days"]),
        _vis("lastref", "table", "Last refreshed", 8, 0, 4, 3, measures=["refreshed_at"], totals=False),
        _vis("c1", "column", "Miss punches by date", 0, 3, 12, 6, dims=["att_date"], measures=["miss"],
             sort={"by": "att_date", "dir": "asc"}, limit=62),
        _vis("c2", "donut", "Miss punches by site", 0, 9, 4, 6, dims=["site"], measures=["miss"], limit=10),
        _vis("c3", "donut", "Miss punches by V2 / contract", 4, 9, 4, 6, dims=["emp_type"], measures=["miss"], limit=5),
        _vis("c4", "bar", "Miss punches by designation (top 15)", 8, 9, 4, 6, dims=["desig"], measures=["miss"],
             sort={"by": "miss", "dir": "desc"}, limit=15),
        _vis("t1", "table", "Site x month", 0, 15, 12, 5, dims=["site", "att_month"], measures=["miss", "emps", "days"],
             sort={"by": "att_month", "dir": "desc"}, limit=100),
        _vis("t2", "table", "Employee wise (repeat miss punches first)", 0, 20, 12, 10,
             dims=["site", "e_code", "emp", "emp_type", "dept", "desig"], measures=["miss"],
             sort={"by": "miss", "dir": "desc"}, limit=500)]}]}

SETS["rdc-grc-po"]["ds_def"] = dict(
    dimensions=[_dim("rdc_code", "RDC", "RDC_CODE"), _dim("rdc", "RDC name", "RDC"), _dim("po", "PO no", "PO_NO"),
                _dim("po_type", "PO type", "PO_TYPE"), _dim("grc_type", "GRC type", "GRC_TYPE"),
                _dim("vendor", "Vendor code", "VENDOR_CODE"), _dim("vendor_name", "Vendor name", "VENDOR_NAME"),
                _dim("status", "Status (SHORT / EXCESS)", "STATUS", group="Gap"),
                _dim("band", "Received % of PO qty", "RECEIVED_BAND", group="Gap"),
                _dim("cal_date", "LAST GRC DATE", "LAST_GRC_DATE", "date", "Time"),
                _dim("grc_month", "Last GRC month", "LAST_GRC_DATE", "date", "Period", "month"),
                _dim("first_grc", "First GRC date", "FIRST_GRC_DATE", "date", "Time"),
                _dim("po_date", "PO date", "PO_DATE", "date", "PO")],
    measures=[_mes("pos", "Gap POs", "PO_NO", "count_distinct"), _mes("short_pos", "SHORT POs", "SHORT_PO"),
              _mes("excess_pos", "EXCESS POs", "EXCESS_PO"), _mes("vendors", "Vendors", "VENDOR_CODE", "count_distinct"),
              _mes("docs", "GRC documents", "GRC_DOCS"), _mes("po_qty", "PO qty", "PO_QTY"), _mes("act_qty", "ACT qty", "ACT_QTY"),
              _mes("diff_qty", "Diff qty (ACT - PO)", "DIFF_QTY"), _mes("short_qty", "SHORT qty", "SHORT_QTY"),
              _mes("excess_qty", "EXCESS qty", "EXCESS_QTY"),
              _mes("recv_pct", "ACT qty % of PO qty", agg="ratio", fmt="pct", num="act_qty", den="po_qty")])
_TBL = ["pos", "short_pos", "excess_pos", "po_qty", "act_qty", "diff_qty", "short_qty", "excess_qty", "recv_pct"]
SETS["rdc-grc-po"]["dash_def"] = {"pages": [{
    "id": "p1", "name": "Summary",
    "slicers": [{"dim": d} for d in ("cal_date", "rdc_code", "status", "band", "grc_type", "po_type", "vendor_name", "po")],
    "visuals": [
        _vis("k1", "kpi", "Gap POs", 0, 0, 2, 3, measures=["pos"]),
        _vis("k2", "kpi", "SHORT POs", 2, 0, 2, 3, measures=["short_pos"]),
        _vis("k3", "kpi", "EXCESS POs", 4, 0, 2, 3, measures=["excess_pos"]),
        _vis("k4", "kpi", "PO qty", 6, 0, 2, 3, measures=["po_qty"]),
        _vis("k5", "kpi", "ACT qty", 8, 0, 2, 3, measures=["act_qty"]),
        _vis("lastref", "table", "Last refreshed", 10, 0, 2, 3, measures=["refreshed_at"], totals=False),
        _vis("k6", "kpi", "SHORT qty", 0, 3, 2, 3, measures=["short_qty"]),
        _vis("k7", "kpi", "EXCESS qty", 2, 3, 2, 3, measures=["excess_qty"]),
        _vis("k8", "kpi", "Diff qty (ACT - PO)", 4, 3, 2, 3, measures=["diff_qty"]),
        _vis("k9", "kpi", "ACT qty % of PO qty", 6, 3, 2, 3, measures=["recv_pct"]),
        _vis("k10", "kpi", "GRC documents", 8, 3, 2, 3, measures=["docs"]),
        _vis("k11", "kpi", "Vendors", 10, 3, 2, 3, measures=["vendors"]),
        _vis("c1", "donut", "Gap POs by status", 0, 6, 4, 4, dims=["status"], measures=["pos"], limit=10),
        _vis("c2", "column", "Gap POs by received % of PO qty", 4, 6, 4, 4, dims=["band"], measures=["pos"],
             sort={"by": "band", "dir": "asc"}, limit=10),
        _vis("c3", "donut", "Gap POs by RDC", 8, 6, 4, 4, dims=["rdc_code"], measures=["pos"], limit=10),
        _vis("c4", "column", "Gap POs by last GRC month", 0, 10, 12, 4, dims=["grc_month"], measures=["short_pos", "excess_pos"],
             sort={"by": "grc_month", "dir": "asc"}, limit=24),
        _vis("t1", "table", "RDC x status", 0, 14, 12, 4, dims=["rdc_code", "status"], measures=_TBL,
             sort={"by": "pos", "dir": "desc"}, limit=50),
        _vis("t2", "table", "Received % band", 0, 18, 12, 4, dims=["band", "status"], measures=_TBL,
             sort={"by": "band", "dir": "asc"}, limit=20),
        _vis("t3", "table", "Vendor wise (top 50 by SHORT qty)", 0, 22, 12, 7, dims=["vendor", "vendor_name"], measures=_TBL,
             sort={"by": "short_qty", "dir": "desc"}, limit=50),
        _vis("t4", "table", "PO wise (top 200 by SHORT qty)", 0, 29, 12, 8,
             dims=["rdc_code", "po", "po_type", "vendor_name", "status", "band"],
             measures=["docs", "po_qty", "act_qty", "diff_qty", "recv_pct"], sort={"by": "diff_qty", "dir": "asc"}, limit=200)]}]}

SETS["rdc-grc-loc"]["ds_def"] = dict(
    dimensions=[_dim("rdc_code", "Actual location (GRC RDC)", "RDC_CODE", group="Location"),
                _dim("po_loc", "PO location (SAP plant)", "PO_LOCATION", group="Location"),
                _dim("asn_loc", "ASN location (ship-to DC)", "ASN_LOCATION", group="Location"),
                _dim("variance", "Location variance", "LOC_VARIANCE", group="Location"),
                _dim("grc_type", "GRC type", "GRC_TYPE", group="GRC"), _dim("mat_doc", "GRC document", "MAT_DOC", group="GRC"),
                _dim("grc_date", "GRC date", "GRC_DATE", group="GRC"),
                _dim("cal_date", "DATE", "GRC_DATE_D", "date", "Time"),
                _dim("grc_month", "GRC month", "GRC_DATE_D", "date", "Period", "month"),
                _dim("po", "PO no", "PO_NO"), _dim("po_type", "PO type", "PO_TYPE"), _dim("asn_no", "ASN no", "ASN_NO"),
                _dim("vendor", "Vendor code", "VENDOR_CODE"), _dim("vendor_name", "Vendor name", "VENDOR_NAME"),
                _dim("vendor_city", "Vendor city", "VENDOR_CITY"),
                _dim("division", "Division", "DIVISION", group="Article"), _dim("maj_cat", "Major category", "MAJ_CATEGORY", group="Article")],
    measures=[_mes("docs", "GRC documents", "MAT_DOC", "count_distinct"), _mes("pos", "POs", "PO_NO", "count_distinct"),
              _mes("asns", "ASNs", "ASN_NO", "count_distinct"), _mes("vendors", "Vendors", "VENDOR_CODE", "count_distinct"),
              _mes("articles", "Articles", "ARTICLE", "count_distinct"), _mes("grc_days", "GRC days", "GRC_DATE", "count_distinct"),
              _mes("net_qty", "Net GRC qty", "NET_QTY"), _mes("net_value", "Net GRC value", "NET_VALUE", fmt="inr")])
_LTBL = ["docs", "pos", "asns", "vendors", "articles", "net_qty", "net_value"]
SETS["rdc-grc-loc"]["dash_def"] = {"pages": [{
    "id": "p1", "name": "Summary",
    "slicers": [{"dim": d} for d in ("cal_date", "rdc_code", "variance", "asn_loc", "grc_type", "po_type", "vendor_name", "po", "asn_no",
                                     "division")],
    "visuals": [
        _vis("k1", "kpi", "GRC documents", 0, 0, 2, 3, measures=["docs"]),
        _vis("k2", "kpi", "POs", 2, 0, 2, 3, measures=["pos"]),
        _vis("k3", "kpi", "ASNs", 4, 0, 2, 3, measures=["asns"]),
        _vis("k4", "kpi", "Net GRC qty", 6, 0, 2, 3, measures=["net_qty"]),
        _vis("k5", "kpi", "Net GRC value", 8, 0, 2, 3, measures=["net_value"]),
        _vis("lastref", "table", "Last refreshed", 10, 0, 2, 3, measures=["refreshed_at"], totals=False),
        _vis("k6", "kpi", "Vendors", 0, 3, 4, 3, measures=["vendors"]),
        _vis("k7", "kpi", "Articles", 4, 3, 4, 3, measures=["articles"]),
        _vis("k8", "kpi", "GRC days", 8, 3, 4, 3, measures=["grc_days"]),
        _vis("c1", "donut", "GRC docs by ASN location", 0, 6, 4, 4, dims=["asn_loc"], measures=["docs"], limit=10),
        _vis("c2", "donut", "GRC docs by actual location", 4, 6, 4, 4, dims=["rdc_code"], measures=["docs"], limit=10),
        _vis("c3", "bar", "GRC docs by GRC type", 8, 6, 4, 4, dims=["grc_type"], measures=["docs"], limit=10),
        _vis("c4", "column", "GRC docs by month", 0, 10, 12, 4, dims=["grc_month"], measures=["docs"],
             sort={"by": "grc_month", "dir": "asc"}, limit=24),
        _vis("t1", "table", "PO location vs ASN location vs actual location", 0, 14, 12, 4,
             dims=["po_loc", "asn_loc", "rdc_code", "variance"], measures=_LTBL, sort={"by": "docs", "dir": "desc"}, limit=50),
        _vis("t2", "table", "Actual location x GRC type", 0, 18, 12, 4, dims=["rdc_code", "grc_type", "variance"], measures=_LTBL,
             sort={"by": "docs", "dir": "desc"}, limit=50),
        _vis("t3", "table", "Vendor wise (top 100 by GRC docs)", 0, 22, 12, 7, dims=["vendor", "vendor_name", "vendor_city"],
             measures=_LTBL, sort={"by": "docs", "dir": "desc"}, limit=100),
        _vis("t4", "table", "GRC document wise (latest 500)", 0, 29, 12, 8,
             dims=["grc_date", "rdc_code", "mat_doc", "po", "vendor_name", "asn_no", "po_loc", "asn_loc", "variance"],
             measures=["articles", "net_qty", "net_value"], sort={"by": "grc_date", "dir": "desc"}, limit=500)]}]}

SETS["do-scan-bin"]["ds_def"] = dict(
    dimensions=[_dim("cal_date", "DO END DATE", "DO_END_DATE", "date", "Time"),
                _dim("do_month", "DO end month", "DO_END_DATE", "date", "Period", "month"),
                _dim("cycle", "Cycle", "CYCLE", group="Time"), _dim("bin", "Bin", "BIN", group="Bin"),
                _dim("section_floor", "Section + floor", "SECTION_FLOOR", group="Bin"), _dim("section", "Section", "SECTION", group="Bin"),
                _dim("floor", "Floor", "FLOOR", group="Bin"), _dim("band", "Bin ACH band", "ACH_BAND", group="Bin")],
    measures=[_mes("bin_days", "Bin-days below 98%", "DO_END_DATE", "count"), _mes("bins", "Bins", "BIN", "count_distinct"),
              _mes("days", "Days", "DO_END_DATE", "count_distinct"), _mes("lines", "Lines", "LINES"),
              _mes("net_do", "Net DO qty", "NET_DO_QTY"), _mes("scan", "Scan qty", "SCAN"), _mes("diff", "Diff qty", "DIFF_QTY"),
              _mes("ach", "ACH % (scan / net DO)", agg="ratio", fmt="pct", num="scan", den="net_do"),
              dict(_mes("refreshed_at", "Last refreshed", "REFRESHED_AT", "max"), time_agg="last")])
_DTBL = ["bin_days", "bins", "lines", "net_do", "scan", "diff", "ach"]
SETS["do-scan-bin"]["dash_def"] = {"pages": [{
    "id": "p1", "name": "Summary",
    "slicers": [{"dim": d} for d in ("cal_date", "cycle", "section", "floor", "band", "bin")],
    "visuals": [
        _vis("k1", "kpi", "Bin-days below 98%", 0, 0, 2, 3, measures=["bin_days"]),
        _vis("k2", "kpi", "Bins", 2, 0, 2, 3, measures=["bins"]),
        _vis("k3", "kpi", "Net DO qty", 4, 0, 2, 3, measures=["net_do"]),
        _vis("k4", "kpi", "Scan qty", 6, 0, 2, 3, measures=["scan"]),
        _vis("k5", "kpi", "ACH % (scan / net DO)", 8, 0, 2, 3, measures=["ach"]),
        _vis("lastref", "table", "Last refreshed", 10, 0, 2, 3, measures=["refreshed_at"], totals=False),
        _vis("c1", "donut", "Bin-days by ACH band", 0, 3, 4, 4, dims=["band"], measures=["bin_days"], limit=10),
        _vis("c2", "bar", "Bin-days by section", 4, 3, 4, 4, dims=["section"], measures=["bin_days"], limit=15),
        _vis("c3", "bar", "Bin-days by floor", 8, 3, 4, 4, dims=["floor"], measures=["bin_days"], limit=15),
        _vis("c4", "column", "Bin-days below 98% by day", 0, 7, 12, 4, dims=["cal_date"], measures=["bin_days"],
             sort={"by": "cal_date", "dir": "asc"}, limit=120),
        _vis("t1", "table", "Section + floor wise", 0, 11, 12, 5, dims=["section_floor"], measures=_DTBL,
             sort={"by": "bin_days", "dir": "desc"}, limit=100),
        _vis("t2", "table", "Day wise", 0, 16, 12, 5, dims=["cal_date", "cycle"], measures=_DTBL,
             sort={"by": "cal_date", "dir": "desc"}, limit=120),
        _vis("t3", "table", "Bin wise (top 500 by bin-days below 98%)", 0, 21, 12, 8, dims=["bin", "section_floor"],
             measures=["bin_days", "lines", "net_do", "scan", "diff", "ach"], sort={"by": "bin_days", "dir": "desc"}, limit=500)]}]}


def _extra_cols(cur, code, after, cols):
    """Add columns to a copied master after column `after` (once; a later edit in the library stays)."""
    cur.execute("select columns from mst.master where code = %s", (code,))
    have = cur.fetchone()["columns"]
    if any(c.get("name") == cols[0][0] for c in have):
        return
    new = [{"key": False, "name": n, "type": t, "label": l, "hidden": False, "filterable": True, "searchable": t == "text"}
           for n, t, l in cols]
    i = next((k + 1 for k, c in enumerate(have) if c.get("name") == after), len(have))
    cur.execute("update mst.master set columns = %s, updated_at = now() where code = %s", (json.dumps(have[:i] + new + have[i:]), code))


def views(S):
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "gap-reports"})
    cur = con.cursor()
    for stmt in [s.strip() for s in open(os.path.join(HERE, S["sql"]), encoding="utf-8").read().split(";")]:
        body = "\n".join(l for l in stmt.splitlines() if not l.strip().startswith("--")).strip()
        if body:
            cur.execute(body)
            print("snowflake:", body.splitlines()[0])
    for view, title in ([(S["ds_view"], S["dash_name"])] if S.get("ds_view") else []) + [(d[2], d[3]) for d in S["details"]]:
        cur.execute(f"select count(*) from V2RETAIL.PULSE.{view}")
        print(f"rows ({title}):", cur.fetchone()[0])
    con.close()


def stage(cur, S):
    dash = _stage_dash(cur, S) if S.get("src_dash") else None
    for d in S["details"]:   # a draft's title follows details; once live, a rename in the library stays
        src, code, view, title = d[:4]
        if src is None:   # a new detailed report (no source report to copy): new_masters[code] gives its columns and sort,
            nm = S["new_masters"][code]   # settings (department, audience, sensitivity...) from the meta_from report
            cols = [{"key": False, "name": n, "type": t, "label": l, "hidden": False, "filterable": True, "searchable": t == "text"}
                    for n, t, l in nm["columns"]]
            cur.execute("insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns,"
                        " default_sort, scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)"
                        " select %s, %s, %s, layer, owner_dept, steward_name, %s, %s, %s, null, sensitivity, refresh_note, 'draft',"
                        " audience_roles, tags || '{gap}', cache_seconds from mst.master where code = %s"
                        " on conflict (code) do update set name = excluded.name, columns = excluded.columns,"
                        " default_sort = excluded.default_sort where mst.master.status = 'draft'",
                        (code, title, S["gap"], "V2RETAIL.PULSE." + view, json.dumps(cols), nm["default_sort"], nm["meta_from"]))
            continue
        cur.execute("insert into mst.master (code, name, description, layer, owner_dept, steward_name, source_object, columns,"
                    " default_sort, scope_column, sensitivity, refresh_note, status, audience_roles, tags, cache_seconds)"
                    " select %s, %s, %s || ' ' || coalesce(description, ''), layer, owner_dept, steward_name, %s, columns,"
                    " default_sort, scope_column, sensitivity, refresh_note, 'draft', audience_roles, tags || '{gap}', cache_seconds"
                    " from mst.master where code = %s"
                    " on conflict (code) do update set name = excluded.name where mst.master.status = 'draft'",
                    (code, title, S["gap"], "V2RETAIL.PULSE." + view, src))
        if len(d) > 4:
            _extra_cols(cur, code, *d[4])
    for code, names in (S.get("hide") or {}).items():   # the default view: these columns start off (column picker adds them)
        cur.execute("select columns from mst.master where code = %s", (code,))
        cols = cur.fetchone()["columns"]
        for c in cols:
            c["hidden"] = c.get("name") in names
        cur.execute("update mst.master set columns = %s, updated_at = now() where code = %s", (json.dumps(cols), code))
    return dash


def _ds_def(cur, S):
    """A new dataset (ds_def): its own fields and measures + the source dataset's 'Last refreshed' measure (unless it has its own)."""
    if any(m["key"] == "refreshed_at" for m in S["ds_def"]["measures"]):
        return dict(S["ds_def"])
    cur.execute("select measures from bi.dataset where code = %s", (S["src_ds"],))
    ref = next((dict(m, col="LAST_REFRESHED") for m in cur.fetchone()["measures"] if m.get("key") == "refreshed_at"), None)
    if not ref:
        raise SystemExit("source dataset has no refreshed_at measure")
    return dict(S["ds_def"], measures=S["ds_def"]["measures"] + [ref])


def _stage_dash(cur, S):
    if S.get("ds_def"):
        dd = _ds_def(cur, S)
        try:   # the same checks as the report designer
            from pulse.modules import bi
            bi.validate_definition(S["dash_def"], dd)
        except ImportError:
            pass
        cur.execute("insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,"
                    " refresh_note, status, audience_roles, cache_seconds)"
                    " select %s, %s, %s, %s, %s, %s, null, scope_column, refresh_note, 'draft', audience_roles, cache_seconds"
                    " from bi.dataset where code = %s"
                    " on conflict (code) do update set dimensions = excluded.dimensions, measures = excluded.measures,"
                    " updated_at = now() where bi.dataset.status = 'draft'",
                    (S["ds"], S["ds_name"], S["gap"], "V2RETAIL.PULSE." + S["ds_view"], json.dumps(dd["dimensions"]),
                     json.dumps(dd["measures"]), S["src_ds"]))
    else:
        cur.execute("insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,"
                    " refresh_note, status, audience_roles, cache_seconds)"
                    " select %s, name || %s, %s || ' ' || coalesce(description, ''), %s, dimensions, measures, snapshot_dim,"
                    " scope_column, refresh_note, 'draft', audience_roles, cache_seconds from bi.dataset where code = %s"
                    " on conflict (code) do nothing",
                    (S["ds"], S["ds_suffix"], S["gap"], "V2RETAIL.PULSE." + S["ds_view"], S["src_ds"]))
        if S.get("ds_extra_dims"):   # fields the gap view adds (e.g. GAP_TYPE), once
            cur.execute("select dimensions from bi.dataset where code = %s", (S["ds"],))
            dims = cur.fetchone()["dimensions"]
            new = [x for x in S["ds_extra_dims"] if x["key"] not in {d["key"] for d in dims}]
            if new:
                cur.execute("update bi.dataset set dimensions = %s, updated_at = now() where code = %s", (json.dumps(dims + new), S["ds"]))
        if S.get("ds_extra_measures"):   # measures on the gap view's added columns, once
            cur.execute("select measures from bi.dataset where code = %s", (S["ds"],))
            ms = cur.fetchone()["measures"]
            new = [x for x in S["ds_extra_measures"] if x["key"] not in {m["key"] for m in ms}]
            if new:
                cur.execute("update bi.dataset set measures = %s, updated_at = now() where code = %s", (json.dumps(ms + new), S["ds"]))
    cur.execute("select id, status from bi.report where name = %s and dataset_code = %s", (S["dash_name"], S["ds"]))
    row = cur.fetchone()
    if row:
        dash = row["id"]
        if S.get("dash_def") and row["status"] == "draft":   # a re-stage refreshes a draft's layout; a published one stays
            cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(S["dash_def"]), dash))
    else:
        cur.execute("select * from bi.report where id = %s", (S["src_dash"],))
        src = cur.fetchone()
        d = dict(S["dash_def"]) if S.get("dash_def") else dict(src["definition"])
        d["pages"] = [p for p in d["pages"] if p.get("id") not in S["drop_pages"]]
        ex = S.get("dash_extra") or {}
        for p in d["pages"]:   # dash_extra: a slicer on every page, `layout` moves / resizes copied visuals, extra visuals at
                               # their own x / y / w / h, else below the page's own (12-column grid)
            for v in p.get("visuals", []):
                v.update((ex.get("layout") or {}).get(p.get("id"), {}).get(v.get("id"), {}))
            if ex.get("slicer") and not any(s.get("dim") == ex["slicer"] for s in p.setdefault("slicers", [])):
                p["slicers"].append({"dim": ex["slicer"]})
            vis = (ex.get("visuals") or {}).get(p.get("id"), [])
            if vis:
                y = max((v.get("y", 0) + v.get("h", 0) for v in p.get("visuals", [])), default=0)
                for v in vis:
                    p.setdefault("visuals", []).append(dict({"x": 0, "y": y, "w": 6, "h": 4}, **v))
        cur.execute("insert into bi.report (visibility, owner_id, name, description, category, dataset_code, definition, status,"
                    " audience_roles, copied_from) values (%s,%s,%s,%s,%s,%s,%s,'draft',%s,%s) returning id",
                    (src["visibility"], src["owner_id"], S["dash_name"], S["gap"] + " " + (src["description"] or ""),
                     src["category"], S["ds"], json.dumps(d), src["audience_roles"], src["id"]))
        dash = cur.fetchone()["id"]
    return dash


def _item(cur, folder, col, ref, matrix):
    cur.execute(f"select 1 from nav.item where folder_id = %s and {col} = %s", (folder, ref))
    if not cur.fetchone():
        cur.execute("select coalesce(max(sort_order), 0) + 10 s from nav.item where folder_id = %s", (folder,))
        kind = "report" if col == "report_id" else "master"
        cur.execute(f"insert into nav.item (folder_id, kind, {col}, matrix, sort_order) values (%s,%s,%s,%s,%s)",
                    (folder, kind, ref, matrix, cur.fetchone()["s"]))


def library(cur, S, dash, live):
    """The folder's Gap side. Staged (live=False): the dashboard link's audience is admins only (PREVIEW roles; reports.tree.all
    sees every item) and the masters are drafts (only masters.manage sees them), so other users see nothing. Published: audience
    cleared, masters live."""
    aud = [] if live else PREVIEW
    if dash:   # a set without a dashboard (rdc-grc-po) has only its detailed reports
        cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, kind, url, status, audience_roles, tags,"
                    " matrix) values (%s,%s,%s,'department','WAREHOUSE','link',%s,'live',%s,%s,'gap_one')"
                    " on conflict (code) do update set audience_roles = excluded.audience_roles, updated_at = now() returning id",
                    (S["dash_code"], S["dash_name"], S["gap"], f"/reports/dynamic/{dash}", aud, S["tags"]))
        _item(cur, S["folder"], "report_id", cur.fetchone()["id"], "gap_one")
    for d in S["details"]:
        cur.execute("select id from mst.master where code = %s", (d[1],))
        _item(cur, S["folder"], "master_id", cur.fetchone()["id"], "gap_detail")
    if live:
        if dash:
            cur.execute("update bi.dataset set status = 'live', updated_at = now() where code = %s", (S["ds"],))
            cur.execute("update bi.report set status = 'published', updated_at = now() where id = %s", (dash,))
        cur.execute("update mst.master set status = 'live', updated_at = now() where code = any(%s)", ([d[1] for d in S["details"]],))
    print("library (%s): %s | %s" % ("live" if live else "admins only", S.get("dash_name", "-"), " | ".join(d[3] for d in S["details"])))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("set", choices=sorted(SETS))
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--stage", action="store_true")
    g.add_argument("--publish", action="store_true")
    a = ap.parse_args()
    S = SETS[a.set]
    import psycopg
    from psycopg.rows import dict_row
    if a.stage:
        views(S)
    with psycopg.connect(os.environ["PULSE_DATABASE_URL"], row_factory=dict_row) as con, con.cursor() as cur:
        dash = stage(cur, S)
        library(cur, S, dash, live=a.publish)
    if dash:
        print("dashboard: /reports/dynamic/%s" % dash)
    for d in S["details"]:
        print("%s: /masters/view/%s" % (d[3], d[1]))
