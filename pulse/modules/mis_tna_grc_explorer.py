"""T&A GRC PEND PO WISE Explorer (19-Nov-2026): the V2Pulse report "GRC-PEND PO-wise (T&A)" (Dynamic report b7398d21)
on the explorer page, for the points of Vaibhav's 19-Nov mail the report table cannot do (sub-totals, resize / auto-fit,
column groups like the MIS Excel, decimals, a Qty unit, month filters on dates). Same engine as the T&A Routing Explorer.

DATA: V2RETAIL.PULSE.V_BI_TNA_GRC_PEND_RPT - the report's own view, one row per GRC-pending PO x article line (S_NO is
unique), rebuilt every morning by the T&A build. No Snowflake change: V2Pulse already reads it.

COLUMNS: the report's "GRC PEND CLR" Excel view - its 265 columns in the same order, names and formulas, generated from
the report's settings (mis_tna_grc_cols.py, by reports/tna_grc_pend_ui_20261119/build_grc_cols.py). Text / date columns
are the grid's text columns, numbers are value columns. The MIS Excel's opening set (31 columns) shows; the other columns
sit in folded column groups (Excel's +), each block under its heading. Views (?rpt=): clr = every line, reval = lines with
Delivery Count >= 4 (the REVALIDATION sheet).
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader
from .mis_tna_grc_cols import COLUMNS, LEVELS as _LEVELS, DATE_MONTHS
from .mis_tna_routing import routing_sql

# 18-Dec-2026 (B&M > T&A > PP, user: "ADD a new column with name OVER-AGING" on PP RECEIVE / PP APPROVAL): days in the
# current status up to the report date = AS_OF - C STAT DATE (15-Dec on 18-Dec = 3). RTNG AGING (CRNT_STAT_AGEING) is
# the SRM portal's own number, counted to the day before (= 2) and shared by every T&A report, so it stays as it is.
# Right after RTNG AGING; the page shows it only on the views in stmj-explorer.js OVER_AGING_VIEWS (hidden elsewhere).
# OVER_AGING_D is made in _src(). mis_tna_grc_cols.py is generated, so the column is added here.
COLUMNS.insert(next(i for i, c in enumerate(COLUMNS) if c["id"] == "x_crnt_stat_ageing") + 1,
               {"id": "x_over_aging", "col": "OVER_AGING_D", "label": "OVER-AGING", "kind": "measure", "fmt": "q",
                "qty": False, "sql": "MAX(OVER_AGING_D)", "band": "PART-B AGEING / STATUS", "shown": True})
# 23-Dec-2026 (Pinku, Excel TNA ROUTING FINAL_v2 sheet FINAL: "add on column according to routing ... process done and process
# pending ... after crnt state"): PROCESS DONE / PROCESS PENDING from the line's CRNT STAT by the routing order
# (mis_tna_routing.py), right after CRNT STAT. Made in _src(); put after CRNT STAT in saved layouts too (NEW_AFTER).
# 28-Dec-2026 (user: "Process Done, Process Pending ... status ageing last columns"): after CRNT-STAT OVER AGING instead.
_at = next(i for i, c in enumerate(COLUMNS) if c["id"] == "x_crnt_stat_over_aging") + 1
COLUMNS[_at:_at] = [{"id": "_d_PROCESS_DONE", "col": "PROCESS_DONE", "label": "PROCESS DONE", "kind": "dim", "fmt": "text",
                     "band": "PART-B AGEING / STATUS", "shown": True},
                    {"id": "_d_PROCESS_PENDING", "col": "PROCESS_PENDING", "label": "PROCESS PENDING", "kind": "dim", "fmt": "text",
                     "band": "PART-B AGEING / STATUS", "shown": True}]
# 23-Dec-2026 (Pinku: "add on column po type (ready / plan) after po no"): READY when the PO's vendor is in the Ready Stock
# Vendor master (PULSE.V_MST_READY_STOCK_VENDOR, IS_READY_STOCK = 'Y': vendors whose GRCs come within 30 days of the PO),
# else PLAN. No SAP / SRM field holds ready vs plan (checked 23-Dec: EKKO BSART all ZMNB, SRM READY_PLANNED holds dates).
# The view takes ~3 s, so its vendor codes are read with the meta (every 5 min) and written into the SQL (_READY_VND).
# 28-Dec-2026 (user: "Po type - Ready/ Planned ---- in starting"): the first column, values READY / PLANNED.
COLUMNS[0:0] = [{"id": "_d_PO_READY_PLAN", "col": "PO_READY_PLAN", "label": "PO TYPE (READY / PLANNED)", "kind": "dim",
                     "fmt": "text", "band": "PART-A PO / VENDOR", "shown": True}]
# 28-Dec-2026 (user: GRC-PEND- REPORT-MACRO -PO WISE- 2026-12-27.xlsb, sheet GRC PEND CLR: "same as it is column and hide and
# formula"): the Excel's three columns the grid did not have. Made in _src(); shown / hidden by the shared layout.
#  BQ  (no heading)    = MAJ CAT & MTH & CRNT STAT, e.g. "JB_TEES_HSDECGate Entry Done" (hidden in the Excel)
#  CC  ROUTING_IMAGES  = "HL", the link to CB's routing photo (CB itself shows the address, as the Excel)
#  CI  PIC HL          = "HL", the link to CH ART PIC's article photo (hidden in the Excel)
def _put_after(after_id, col):
    COLUMNS.insert(next(i for i, c in enumerate(COLUMNS) if c["id"] == after_id) + 1, col)


_put_after("_d_EXF_MTH2", {"id": "_d_COMB_KEY", "col": "COMB_KEY", "label": "MAJ CAT-MTH-CRNT STAT", "kind": "dim", "fmt": "text",
                           "band": "PART-A MONTH", "shown": False})
_put_after("_d_ROUTING_IMAGES", {"id": "_d_ROUTING_HL", "col": "ROUTING_HL", "label": "ROUTING_IMAGES", "kind": "dim", "fmt": "text",
                                 "band": "PART-B ROUTING / DISPATCH", "shown": True})
_put_after("_d_ART_PIC", {"id": "_d_PIC_HL", "col": "PIC_HL", "label": "PIC HL", "kind": "dim", "fmt": "text",
                          "band": "PART-B ROUTING / DISPATCH", "shown": False})
# 29-Dec-2026 (user: "GARMENT PHOTO HL NEED TO ADD IN V2 PULSE REPORT"): the garment's photo on the article master site,
# https://articlemaster.v2retail.net/<GEN ART>.jpg (= the Excel's ART PIC picture-master photo, which a browser cannot open
# from \\192.168.151.21); "HL" link (stmj-explorer.js linkCols), shown, right after the routing photo's HL
_put_after("_d_ROUTING_HL", {"id": "_d_GARMENT_PHOTO_HL", "col": "GARMENT_PHOTO_HL", "label": "GARMENT PHOTO HL", "kind": "dim",
                          "fmt": "text", "band": "PART-B ROUTING / DISPATCH", "shown": True})
# {column id: the column it follows} - put there in layouts saved before it existed (_place_new_cols)
NEW_AFTER = {"_d_PO_READY_PLAN": "_d_PO_NO", "_d_PROCESS_DONE": "x_crnt_stat_over_aging", "_d_PROCESS_PENDING": "_d_PROCESS_DONE",
             "_d_GARMENT_PHOTO_HL": "_d_ROUTING_HL"}

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_BI_TNA_GRC_PEND_RPT"
# the three month filters on dates (Vaibhav point 4): YYYY-MM of the date, next to the date itself
_MTH = ", ".join(f"TO_CHAR(r.{src}, 'YYYY-MM') AS {mth}" for mth, src in DATE_MONTHS.items())
SRC = f"(SELECT r.*, {_MTH} FROM {VIEW_} r)"          # RPT - still used by the dashboards page (mis_tna_grc_dsbd.py)
# 26-Nov-2026 (Pinku: "switch grid to HIST"): this explorer reads the Excel's own lines - PULSE.V_BI_TNA_GRC_PEND_HIST (latest
# snapshot of GOLD.TNA_GRC_PEND_PO_WISE_XL = HIST + OTB blocks, in RPT's column names; 26-Nov 20,461 lines = the V2Pulse report
# d6911d0e and the Excel, RPT had 20,383). If that view cannot be read, it falls back to RPT (tried again every 5 minutes).
VIEW_HIST = f"{SCH}.V_BI_TNA_GRC_PEND_HIST"
_USE = {"view": VIEW_HIST}


# 01-Dec-2026 (Pinku: T&A gap reports on this grid - "where STD DEGREE and DEGREE RANGE"): the gap report's STD DEGREE /
# DEGREE RANGE, worked out per line with the same rules as PULSE.TNA_GAP_PARAM (tna_gap_param_RUN_THIS_SNOWSIGHT.sql):
#  OD_* = gap #3 DELIVERY DATE OVERDUE  (CRNT.DEL-AGING > 1; ranges 1-5 / 5-10 / 10-15 / 15-20 / > 20 days)
#  RV_* = gap #4 PO DELIVERY DT REVISED (Delivery Count > 1; days CUR_DELIVERY_DATE - DEL_EXTEND_1: 0 OR EARLIER / 1-10 / 10-20 / > 20)
#  RV2_* = the same, PREVIEW 04-Dec-2026: ranges = revision count 2 / 3-6 / 7-10 / > 10
# Blank on lines without that gap. Shown only on the ?rpt=overdue / ?rpt=revised views (the page hides them elsewhere).
# 02-Dec-2026 (Pinku, Excel 'TNA - GAP REPORT PARAMETER...27.11.26 1.xlsx' row 13 = TTL 86 POs / 4.6 L, 1-5 = 68): the Excel's
# DELIVERY DATE OVERDUE counts CRNT.DEL-AGING >= 1 (1 day late or more; checked on MIS GRC-PEND xlsb 2026-12-01: 86 POs / 180
# lines / 4.60 L, 1-5 68 POs). Was > 1 (left out every line exactly 1 day late). STD label stays the Excel's "> 1".
_GAP = ("IFF(r.CRNT_DEL_AGING >= 1, '> 1', NULL) AS OD_STD_DEGREE, "
        "CASE WHEN r.CRNT_DEL_AGING >= 1 THEN CASE WHEN r.CRNT_DEL_AGING <= 5 THEN '1-5' WHEN r.CRNT_DEL_AGING <= 10 THEN '5-10' "
        "WHEN r.CRNT_DEL_AGING <= 15 THEN '10-15' WHEN r.CRNT_DEL_AGING <= 20 THEN '15-20' ELSE '> 20' END END AS OD_DEGREE_RANGE, "
        "IFF(r.DELIVERY_COUNT > 1, '> 1', NULL) AS RV_STD_DEGREE, "
        "CASE WHEN r.DELIVERY_COUNT > 1 THEN CASE WHEN DATEDIFF(DAY, r.DEL_EXTEND_1, r.CUR_DELIVERY_DATE) <= 0 THEN '0 OR EARLIER' "
        "WHEN DATEDIFF(DAY, r.DEL_EXTEND_1, r.CUR_DELIVERY_DATE) <= 10 THEN '1-10' "
        "WHEN DATEDIFF(DAY, r.DEL_EXTEND_1, r.CUR_DELIVERY_DATE) <= 20 THEN '10-20' ELSE '> 20' END END AS RV_DEGREE_RANGE, "
        # RV2_* = PREVIEW (04-Dec-2026, review with Yogi ji; Pinku: "T&A changes appear to me, not others"): DEGREE RANGE = how
        # many times the delivery date was revised (Delivery Count), buckets 2 / 3-6 / 7-10 / > 10 (= PULSE.SP_BUILD_TNA_GAP_PARAM
        # P_NO 4 since 04-Dec). The page (stmj-explorer.js tna-grc, ?rpt=revised) uses RV2_* only for /pinku/ viewers.
        "IFF(r.DELIVERY_COUNT > 1, '> 1', NULL) AS RV2_STD_DEGREE, "
        "CASE WHEN r.DELIVERY_COUNT > 1 THEN CASE WHEN r.DELIVERY_COUNT <= 2 THEN '2' WHEN r.DELIVERY_COUNT <= 6 THEN '3-6' "
        "WHEN r.DELIVERY_COUNT <= 10 THEN '7-10' ELSE '> 10' END END AS RV2_DEGREE_RANGE, "
        # gap #19 ASN NOT REQUESTED (01-Dec-2026): QC done, no ASN applied, days QC done -> report date > 2
        # (= PULSE.TNA_GAP_PARAM S_NO 19: 286 lines / 225 POs on 01-Dec); ranges 1-5 / 5-10 / 10-15 / 15-20 / > 20
        "IFF(r.STG_QC_DONE IS NOT NULL AND r.STG_ASN_APPLIED IS NULL AND DATEDIFF(DAY, r.STG_QC_DONE, r.AS_OF) > 2, '> 2', NULL) AS AN_STD_DEGREE, "
        "CASE WHEN r.STG_QC_DONE IS NOT NULL AND r.STG_ASN_APPLIED IS NULL AND DATEDIFF(DAY, r.STG_QC_DONE, r.AS_OF) > 2 THEN "
        "CASE WHEN DATEDIFF(DAY, r.STG_QC_DONE, r.AS_OF) <= 5 THEN '1-5' WHEN DATEDIFF(DAY, r.STG_QC_DONE, r.AS_OF) <= 10 THEN '5-10' "
        "WHEN DATEDIFF(DAY, r.STG_QC_DONE, r.AS_OF) <= 15 THEN '10-15' WHEN DATEDIFF(DAY, r.STG_QC_DONE, r.AS_OF) <= 20 THEN '15-20' "
        "ELSE '> 20' END END AS AN_DEGREE_RANGE, "
        # gap #20 ASN RECEIVED BUT NOT APPROVED (01-Dec-2026, Pinku: "STD > 1 and ASN Applied > 2 days"): ASN applied, not
        # approved, days ASN applied -> report date > 2 (01-Dec: 324 lines; the gap table's > 1 day gives 325); STD label "> 1"
        # 08-Dec-2026 (Pinku: "fix #19 and #20", PARAMETER WISE HL links gave "No rows match"): same rule as
        # PULSE.SP_BUILD_TNA_GAP_PARAM P_NO 20 since 03-Dec = current routing stage ASN APPLIED / ASN ON HOLD (+ SRM Phase 2
        # name ASN APPLY DONE) and RTNG AGING (CRNT_STAT_AGEING) > 1; ranges on RTNG AGING. Was STG_ASN_APPLIED set +
        # STG_ASN_APPROVED empty + days since applied > 2 (08-Dec: 220 lines vs the parameter table's 114).
        "IFF(UPPER(TRIM(r.STATUS)) IN ('ASN APPLIED', 'ASN ON HOLD', 'ASN APPLY DONE') AND r.CRNT_STAT_AGEING > 1, '> 1', NULL) AS AR_STD_DEGREE, "
        "IFF(UPPER(TRIM(r.STATUS)) IN ('ASN APPLIED', 'ASN ON HOLD', 'ASN APPLY DONE') AND r.CRNT_STAT_AGEING > 1, "
        "CASE WHEN r.CRNT_STAT_AGEING <= 5 THEN '1-5' WHEN r.CRNT_STAT_AGEING <= 10 THEN '5-10' "
        "WHEN r.CRNT_STAT_AGEING <= 15 THEN '10-15' WHEN r.CRNT_STAT_AGEING <= 20 THEN '15-20' ELSE '> 20' END, NULL) AS AR_DEGREE_RANGE, "
        # gap #21 ASN REJECTED (01-Dec-2026): current status ASN Rejected (= gap table S_NO 21: 219 lines / 190 POs); STD "COUNT"
        "IFF(CONTAINS(UPPER(r.STATUS), 'ASN REJ'), 'COUNT', NULL) AS AJ_STD_DEGREE, "   # no '%' - the query runs with %s params
        # gap #1 PO ACCEPTENCE DELAY. 04-Dec-2026 (review with Yogi ji: "only POs currently pending vendor acknowledgement,
        # not all POs with a historical delay"): lines whose CRNT STAT is still "PO Created" (not acknowledged) and RTNG AGING
        # (CRNT_STAT_AGEING, days since the PO) > 3 = PULSE.SP_BUILD_TNA_GAP_PARAM P_NO 1 since 03-Dec. Ranges 3-5 / 5-7 /
        # 7-10 / 10-15 / > 15. Was DATEDIFF(DOC_DT, COALESCE(STG_PO_ACKNOWLEDGED, AS_OF)) > 3 (also late-but-accepted POs:
        # 13,247 lines on 02-Dec; now ~1,130).
        # 08-Dec-2026 (SRM Phase 2, Shubham "make the case change in pulse"): also SRM's FINAL name PO CREATE DONE. At the
        # switch-on SRM merges PO ACKNOWLEDGED into it, so this gap then counts acknowledged POs too (simulated 1,271 -> 2,441).
        "IFF(UPPER(TRIM(r.STATUS)) IN ('PO CREATED', 'PO CREATE DONE') AND r.CRNT_STAT_AGEING > 3, '> 3', NULL) AS PA_STD_DEGREE, "
        "IFF(UPPER(TRIM(r.STATUS)) IN ('PO CREATED', 'PO CREATE DONE') AND r.CRNT_STAT_AGEING > 3, "
        "CASE WHEN r.CRNT_STAT_AGEING <= 5 THEN '3-5' WHEN r.CRNT_STAT_AGEING <= 7 THEN '5-7' WHEN r.CRNT_STAT_AGEING <= 10 THEN '7-10' "
        "WHEN r.CRNT_STAT_AGEING <= 15 THEN '10-15' ELSE '> 15' END, NULL) AS PA_DEGREE_RANGE, "
        # gap #28 / #29 INITIAL DELIVERY VS ACTUAL DELIVERY (04-Dec-2026, Pinku: "gap = initial del date - ex factory del date,
        # filter < 5 and > 10"): days INT_DEL_DT - EX_FACTORY_DEL_DT; STD DEGREE "< 5" (#28) or "> 10" (#29), blank 5-10.
        # Ranges 0 OR LESS / 1-2 / 3-4 and 10-20 / 20-30 / > 30 (= PULSE.SP_BUILD_TNA_GAP_PARAM P_NO 28 / 29 from 04-Dec;
        # 04-Dec: 9,595 lines < 5, 4 lines > 10 of 19,290)
        "CASE WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) < 5 THEN '< 5' "
        "WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) > 10 THEN '> 10' END AS ID_STD_DEGREE, "
        "CASE WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) IS NULL THEN NULL "
        "WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) <= 0 THEN '0 OR LESS' "
        "WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) <= 2 THEN '1-2' WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) < 5 THEN '3-4' "
        "WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) <= 10 THEN NULL "
        "WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) <= 20 THEN '10-20' "
        "WHEN DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.INT_DEL_DT) <= 30 THEN '20-30' ELSE '> 30' END AS ID_DEGREE_RANGE, "
        # T&A GAP - ASN ON HOLD (07-Dec-2026, Pinku: "same theme as GRC PEND PO WISE"): current status ASN On Hold (= the old
        # report ece07ba3 / GOLD.TNA_GAP_HIST GAP_CODE ASN_HOLD: 79 lines / 72 POs on 07-Dec); STD "COUNT"; DEGREE RANGE = days
        # on hold (CRNT_STAT_AGEING) 0-2 DAYS / 3-7 DAYS / ABOVE 7 DAYS, the old report's buckets. CONTAINS, not LIKE: no '%'
        "IFF(CONTAINS(UPPER(r.STATUS), 'ASN ON HOLD'), 'COUNT', NULL) AS HD_STD_DEGREE, "
        "IFF(CONTAINS(UPPER(r.STATUS), 'ASN ON HOLD'), CASE WHEN r.CRNT_STAT_AGEING <= 2 THEN '0-2 DAYS' "
        "WHEN r.CRNT_STAT_AGEING <= 7 THEN '3-7 DAYS' ELSE 'ABOVE 7 DAYS' END, NULL) AS HD_DEGREE_RANGE")
GAP_DIMS = [("OD_STD_DEGREE", "STD DEGREE"), ("OD_DEGREE_RANGE", "DEGREE RANGE"), ("RV_STD_DEGREE", "STD DEGREE"), ("RV_DEGREE_RANGE", "DEGREE RANGE"),
            ("RV2_STD_DEGREE", "STD DEGREE"), ("RV2_DEGREE_RANGE", "DEGREE RANGE"),
            ("AN_STD_DEGREE", "STD DEGREE"), ("AN_DEGREE_RANGE", "DEGREE RANGE"), ("AR_STD_DEGREE", "STD DEGREE"), ("AR_DEGREE_RANGE", "DEGREE RANGE"), ("AJ_STD_DEGREE", "STD DEGREE"),
            ("PA_STD_DEGREE", "STD DEGREE"), ("PA_DEGREE_RANGE", "DEGREE RANGE"),
            ("ID_STD_DEGREE", "STD DEGREE"), ("ID_DEGREE_RANGE", "DEGREE RANGE"),
            ("HD_STD_DEGREE", "STD DEGREE"), ("HD_DEGREE_RANGE", "DEGREE RANGE")]


# 03-Dec-2026 (Pinku: one report per process-delay parameter, "same like PO DELIVERY DT REVISED - COUNT"): T&A gap
# S.NO 5-15 = PO lines whose current routing stage (STATUS = CRNT STAT) is that parameter's stage and RTNG AGING
# (CRNT_STAT_AGEING, days in the stage) > STD - the same rule as PULSE.SP_BUILD_TNA_GAP_PARAM. Ranges start at the STD:
# STD-5 / 5-7 / 7-10 / 10-15 / > 15 (fabric in-house > 30: 30-40 / 40-50 / 50-60 / > 60).
STAGE_GAPS = [   # (token, S.NO, rpt key, title, STD, CRNT STAT values)
    ("FB", 5, "fabbook", "FABRIC BOOKING", 3, ["Fabric Ordered"]),
    ("FI", 6, "fabin", "FABRIC IN-HOUSE", 30, ["Fabric Received"]),
    ("PP", 7, "ppappr", "PP SAMPLE APPROVAL", 3, ["PP Making", "PP Send to V2", "PP Dispatch by V2", "PP Received at V2", "PP Packed by V2",
                                                   "PP APPROVAL", "PP Rejected"]),
    ("CU", 8, "cutting", "CUTTING START", 3, ["Cutting"]),
    ("SN", 9, "stitch", "STITCHING START", 3, ["Stitching"]),
    ("VA", 10, "vadd", "WASHING / VALUE ADDITION", 3, ["Value Addition", "Printing", "Printing Started", "Embroidery"]),
    ("FN", 11, "finish", "FINISHING", 2, ["Finishing", "Ironing", "End Line QC"]),
    ("QI", 12, "qcinsp", "QC INSPECTION", 2, ["RFQC", "QC Done"]),
    ("PK", 13, "packing", "PACKING / LABEL & BARCODE APPROVAL", 3, ["Barcoding", "Packing", "Packing Done", "Packed through HU"]),
    ("DP", 14, "dispatch", "DISPATCH", 3, ["In Transit", "In India Port", "Staging DC"]),
    ("DD", 15, "dcdel", "DC DELIVERY", 3, ["Gate Entry", "Vehicle Unloading"]),
]


def _stage_ranges(std):
    return ["30-40", "40-50", "50-60", "> 60"] if std == 30 else ([f"{std}-5"] if std < 5 else []) + ["5-7", "7-10", "10-15", "> 15"]


# SRM Phase 2 (08-Dec-2026, Shubham "make the case change in pulse"): at the switch-on SRM's CRNT_STAT moves to the FINAL
# routing names (upper case; SRM_Locally/reports/TNA_ROUTING_P2_PULSE_KEYS_20261208.csv). Every stage list also accepts the
# new name of each old name in it, so the gap columns work on both sides of the switch-on (compared UPPER(TRIM)).
P2_NAME = {
    "PO CREATED": "PO CREATE DONE", "PO ACKNOWLEDGED": "PO CREATE DONE", "FABRIC ORDERED": "FABRIC ORDER DONE",
    "FABRIC RECEIVED": "FABRIC RECEIVE DONE", "PP MAKING": "PP MAKING DONE", "PP SEND TO V2": "PP SEND TO V2 DONE",
    "PP RECEIVED AT V2": "PP RECEIVE AT V2 DONE", "PP APPROVED": "PP APPROVAL DONE",   # not "PP APPROVAL" (no SRM status
    # has that name; mapping it would pull the approved-done POs into the PP approval gap)
    "PP DISPATCH BY V2": "PP DISPATCH TO VENDOR DONE", "PP RECEIVED BY VENDOR": "PP RECEIVE BY VENDOR DONE",
    "PO HOLD V2": "PO HOLD BY V2", "CUTTING": "CUTTING DONE", "CUTTING STARTED": "CUTTING PENDING", "PRINTING": "PRINTING DONE",
    "PRINTING STARTED": "PRINTING PENDING", "EMBROIDERY": "EMBROIDERY DONE", "EMBROIDERY STARTED": "EMBROIDERY PENDING",
    "STITCHING": "STITCHING DONE", "STITCHING STARTED": "STITCHING PENDING", "VALUE ADDITION": "VALUE ADDITION DONE",
    "VALUE ADDITION STARTED": "VALUE ADDITION PENDING", "FINISHING": "FINISHING DONE", "FINISHING STARTED": "FINISHING PENDING",
    "BARCODING": "BARCODING DONE", "BARCODING STARTED": "BARCODING PENDING", "HU PACKING STARTED": "PACKING THROUGH HU PENDING",
    "PACKED THROUGH HU": "PACKING THROUGH HU DONE", "RFQC": "RFQC DONE", "QC DONE": "QC PASS DONE", "ASN APPLIED": "ASN APPLY DONE",
    "ASN APPROVED": "ASN APPROVAL DONE", "IN TRANSIT STARTED": "IN TRANSIT PENDING", "IN TRANSIT": "IN TRANSIT DONE",
    "GATE ENTRY STARTED": "GATE ENTRY PENDING", "GATE ENTRY": "GATE ENTRY DONE", "VEHICLE UNLOADING": "VEHICLE UNLOADING DONE",
    "SORTING STARTED": "SORTING PENDING", "SORTING": "SORTING DONE", "BARCODING DC": "BARCODING DC DONE",
    "STAGING STARTED": "STAGING PENDING", "STAGING DC": "STAGING DONE", "GRC STARTED": "GRC PENDING",
}


def _with_p2(stages):
    out = [x.upper() for x in stages]
    for x in list(out):
        if P2_NAME.get(x) and P2_NAME[x] not in out:
            out.append(P2_NAME[x])
    return out


def _stage_sql(tok, std, stages):
    inn = ", ".join("'" + x + "'" for x in _with_p2(stages))
    a = f"IFF(UPPER(TRIM(r.STATUS)) IN ({inn}), r.CRNT_STAT_AGEING, NULL)"
    if std == 30:
        rng = f"CASE WHEN {a} <= 40 THEN '30-40' WHEN {a} <= 50 THEN '40-50' WHEN {a} <= 60 THEN '50-60' ELSE '> 60' END"
    else:
        rng = (f"CASE WHEN {a} <= 5 THEN '{std}-5' WHEN {a} <= 7 THEN '5-7' WHEN {a} <= 10 THEN '7-10' "
               f"WHEN {a} <= 15 THEN '10-15' ELSE '> 15' END")
    return (f", IFF({a} > {std}, '> {std}', NULL) AS {tok}_STD_DEGREE"
            f", IFF({a} > {std}, {rng}, NULL) AS {tok}_DEGREE_RANGE")


_GAP = _GAP + "".join(_stage_sql(t, std, st) for t, _n, _k, _ti, std, st in STAGE_GAPS)
GAP_DIMS = GAP_DIMS + [d for t, *_x in STAGE_GAPS for d in ((f"{t}_STD_DEGREE", "STD DEGREE"), (f"{t}_DEGREE_RANGE", "DEGREE RANGE"))]

# 08-Dec-2026 (Pinku: "same theme, same functionality" as T&A GAP - ASN ON HOLD on the (P1) reports): the 8 T&A GAP (P1)
# reports, each a view of this grid. Rule = the report's own dataset rule (bm_tna_gap_*, V2Pulse BI dataset description);
# DEGREE RANGE = the report's own tile buckets. Counts checked against the reports' tiles on 08-Dec (GAP POs = distinct
# PO_NO): city 6,756 / gate 35 / transit 84 / del-ovr 384 / del-ext 345 / raised 68 / process 3,218 / vendor conf 1,145.
# (token, rpt key, STD text, condition, value the ranges use, [(range label, upper bound or None), ...])
_P1_ST = lambda xs: "UPPER(TRIM(r.STATUS)) IN (" + ", ".join("'" + x + "'" for x in _with_p2(xs)) + ")"
P1_GAPS = [
    ("CS", "citystat", "> 0", "r.CRNT_STAT_OVER_AGING > 0", "r.CRNT_STAT_OVER_AGING",
     [("1-3 DAYS", 3), ("4-7 DAYS", 7), ("ABOVE 7 DAYS", None)]),
    ("GE", "gate2d", "> 2", _P1_ST(["Gate Entry"]) + " AND r.CRNT_STAT_AGEING > 2", "r.CRNT_STAT_AGEING",
     [("3-5 DAYS", 5), ("6-10 DAYS", 10), ("ABOVE 10 DAYS", None)]),
    ("TR", "transit3d", "> 3", _P1_ST(["In Transit"]) + " AND r.CRNT_STAT_AGEING > 3", "r.CRNT_STAT_AGEING",
     [("4-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    ("DO", "delovr", "> 0", "r.CRNT_DEL_AGING > 0", "r.CRNT_DEL_AGING",
     [("1-3 DAYS", 3), ("4-7 DAYS", 7), ("ABOVE 7 DAYS", None)]),
    ("DX", "delext3", "> 3", "r.DELIVERY_COUNT > 3", "r.DELIVERY_COUNT",
     [("4-5 TIMES", 5), ("6-8 TIMES", 8), ("ABOVE 8 TIMES", None)]),
    ("RL", "raisedlt7", "<= 7", "DATEDIFF(DAY, r.DOC_DT, r.EX_FACTORY_DEL_DT) <= 7", "DATEDIFF(DAY, r.DOC_DT, r.EX_FACTORY_DEL_DT)",
     [("0-3 DAYS", 3), ("4-6 DAYS", 6), ("7 DAYS", None)]),
    ("PS", "proc7d", "> 7", "r.CRNT_STAT_OVER_AGING > 7", "r.CRNT_STAT_OVER_AGING",
     [("8-15 DAYS", 15), ("16-30 DAYS", 30), ("ABOVE 30 DAYS", None)]),
    ("VC", "vndconf2d", "> 2", _P1_ST(["PO Created"]) + " AND r.CRNT_STAT_AGEING > 2", "r.CRNT_STAT_AGEING",
     [("3-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 18-Dec-2026 (B&M > T&A > PP): PP RECEIVE AT V2 > 02 DAYS - CRNT STAT PP Receive at V2 Done and
    # C STAT DATE 3 or more days before the report date (report 18-Dec -> 15-Dec or older; user 18-Dec: "from 3 days")
    ("PR", "pprcv2d", ">= 3", _P1_ST(["PP Receive at V2 Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) >= 3",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("3-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 18-Dec-2026 (B&M > T&A > PP): PP APPROVAL DONE > 1 DAY - CRNT STAT PP Approval Done and C STAT DATE
    # 1 day before the report date (report 18-Dec -> 17-Dec or older; user 18-Dec: >= 1, was > 1)
    ("AP", "ppappr1d", ">= 1", _P1_ST(["PP Approval Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) >= 1",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("1-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 18-Dec-2026 (B&M > T&A > PP): PP REJECTED > 1 DAYS - same rule as PP APPROVAL DONE (C STAT DATE 1 or more days
    # before the report date); "PP Rejected Done" too, in case SRM renames it like the other PP stages (10-Dec)
    ("RJ", "pprej1d", ">= 1", _P1_ST(["PP Rejected", "PP Rejected Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) >= 1",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("1-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 18-Dec-2026 (B&M > T&A > PP): PP DISPATCH BY V2 > 03 DAYS - CRNT STAT PP Send to V2 Done (user: "mapped with PP send
    # to V2 Done") and C STAT DATE more than 3 days before the report date = from 4 days (report 18-Dec -> 14-Dec or older)
    ("DS", "ppdisp3d", "> 3", _P1_ST(["PP Send to V2 Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 3",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("4-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A > ASN): ASN APPLY > 1 DAYS BUT ASN NOT APPROVED - CRNT STAT ASN Apply Done and C STAT DATE
    # 1 or more days before the report date (report 21-Dec -> 20-Dec or older; user 21-Dec: >= 1, like PP APPROVAL DONE)
    ("AA", "asnapply1d", ">= 1", _P1_ST(["ASN Apply Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) >= 1",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("1-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A > ASN): ASN APPROVED > 2 DAYS BUT GOODS NOT IN TRANSIT - CRNT STAT ASN Approval Done and C STAT
    # DATE more than 2 days before the report date = from 3 days (report 21-Dec -> 18-Dec or older; user 21-Dec: > 2)
    ("AV", "asnappr2d", "> 2", _P1_ST(["ASN Approval Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 2",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("3-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A > ASN): ASN ON HOLD > 2 DAYS - CRNT STAT ASN On Hold and C STAT DATE more than 2 days before
    # the report date = from 3 days (report 21-Dec -> 18-Dec or older; user 21-Dec: > 2)
    ("AH", "asnhold2d", "> 2", _P1_ST(["ASN On Hold"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 2",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("3-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A > ASN): ASN REJECTED > 2 DAYS - CRNT STAT ASN Rejected and C STAT DATE more than 2 days before
    # the report date = from 3 days (report 21-Dec -> 18-Dec or older; user 21-Dec: > 2)
    ("AX", "asnrej2d", "> 2", _P1_ST(["ASN Rejected"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 2",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("3-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A > QC): RFQC > 2 DAYS BUT GOODS NOT QC - CRNT STAT RFQC Done and C STAT DATE more than 2 days
    # before the report date = from 3 days (report 21-Dec -> 18-Dec or older; user 21-Dec: > 2)
    ("RQ", "rfqc2d", "> 2", _P1_ST(["RFQC Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 2",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("3-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A > QC): QC DONE > 1 DAYS BUT ASN NOT APPLY - CRNT STAT QC Pass Done and C STAT DATE 1 or more
    # days before the report date (report 21-Dec -> 20-Dec or older; user 21-Dec: >= 1, like ASN APPLY > 1 DAYS)
    ("QD", "qcdone1d", ">= 1", _P1_ST(["QC Pass Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) >= 1",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("1-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A > SCM): GOODS IN TRANSIT > 4 DAYS BUT GOODS NOT RECEIVED - CRNT STAT In Transit Done and
    # C STAT DATE more than 4 days before the report date (user 21-Dec: "> 4 days, from 5"); deploy/tna_gap_transit_4d.sql
    ("IT", "transit4d", "> 4", _P1_ST(["In Transit Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 4",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("5-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A > SCM): GATE ENTRY > 2 DAYS BUT GOODS NOT GRC - CRNT STAT Gate Entry Done and C STAT DATE
    # more than 2 days before the report date (user 21-Dec: "> 2 days, from 3"); deploy/tna_gap_gate_entry_2d.sql. Not "GE" (gate2d,
    # the older GATE ENTRY > 2 DAYS on CRNT_STAT_AGEING)
    ("GG", "gategrc2d", "> 2", _P1_ST(["Gate Entry Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 2",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("3-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A, gap column - where the old T&A GAP reports were): PO CREATED > 1 DAYS - CRNT STAT PO Create Done and
    # C STAT DATE 1 or more days before the report date; deploy/tna_gap_po_created_1d.sql
    ("PC", "pocr1d", ">= 1", _P1_ST(["PO Create Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) >= 1",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("1-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A): FABRIC ORDER > 45 DAYS - CRNT STAT Fabric Order Done and C STAT DATE more than 45 days before the
    # report date (from 46); deploy/tna_gap_fabric_order_45d.sql
    ("FO", "faborder45d", "> 45", _P1_ST(["Fabric Order Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 45",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("46-60 DAYS", 60), ("61-90 DAYS", 90), ("ABOVE 90 DAYS", None)]),
    # 21-Dec-2026 (B&M > T&A): FABRIC RECEIVED > 3 DAYS - CRNT STAT Fabric Receive Done and C STAT DATE more than 3 days before the
    # report date (user 21-Dec: "> 3 days, from 4"); deploy/tna_gap_fabric_received_3d.sql
    ("FR", "fabrcv3d", "> 3", _P1_ST(["Fabric Receive Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 3",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("4-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 22-Dec-2026 (B&M > T&A): CUTTING > 4 DAYS - CRNT STAT Cutting Done and C STAT DATE more than 4 days before the report date
    # (user 22-Dec: "> 4 days, from 5"); deploy/tna_gap_cutting_4d.sql
    ("CT", "cut4d", "> 4", _P1_ST(["Cutting Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 4",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("5-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 22-Dec-2026 (B&M > T&A): STITCHING > 20 DAYS - CRNT STAT Stitching Done and C STAT DATE more than 20 days before the report
    # date (user 22-Dec: "> 20 days, from 21"); deploy/tna_gap_stitching_20d.sql
    ("SD", "stitch20d", "> 20", _P1_ST(["Stitching Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 20",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("21-30 DAYS", 30), ("31-45 DAYS", 45), ("ABOVE 45 DAYS", None)]),
    # 22-Dec-2026 (B&M > T&A): PRINTING > 4 DAYS - CRNT STAT Printing Done and C STAT DATE more than 4 days before the report
    # date (literal "> 4", from day 5); deploy/tna_gap_printing_4d.sql
    ("PT", "print4d", "> 4", _P1_ST(["Printing Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 4",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("5-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 22-Dec-2026 (B&M > T&A): EMBROIDERY > 4 DAYS - CRNT STAT Embroidery Done and C STAT DATE more than 4 days before the report
    # date (literal "> 4", from day 5); deploy/tna_gap_embroidery_4d.sql
    ("EM", "emb4d", "> 4", _P1_ST(["Embroidery Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 4",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("5-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 22-Dec-2026 (B&M > T&A): VALUE ADDITION > 4 DAYS - CRNT STAT Value Addition Done and C STAT DATE more than 4 days before
    # the report date (literal "> 4", from day 5); token VL (VA is a stage key above); deploy/tna_gap_value_addition_4d.sql
    ("VL", "valadd4d", "> 4", _P1_ST(["Value Addition Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 4",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("5-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 23-Dec-2026 (B&M > T&A): FINISHING > 5 DAYS - CRNT STAT Finishing Done and C STAT DATE more than 5 days before the report
    # date (literal "> 5", from day 6); token FG (FN is a stage key above); deploy/tna_gap_finishing_5d.sql
    ("FG", "fin5d", "> 5", _P1_ST(["Finishing Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 5",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("6-7 DAYS", 7), ("8-15 DAYS", 15), ("ABOVE 15 DAYS", None)]),
    # 23-Dec-2026 (B&M > T&A): BARCODING > 1 DAYS - CRNT STAT Barcoding Done and C STAT DATE more than 1 day before the report
    # date (literal "> 1", from day 2); deploy/tna_gap_barcoding_1d.sql
    ("BC", "bar1d", "> 1", _P1_ST(["Barcoding Done"]) + " AND DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) > 1",
     "DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF)", [("2-3 DAYS", 3), ("4-7 DAYS", 7), ("ABOVE 7 DAYS", None)]),
    # 23-Dec-2026 (B&M > T&A): PO DEL EXT MORE THAN 3 TIMES - delivery date extended more than 3 times (DELIVERY_COUNT > 3,
    # 4 or more), any status; same rule and ranges as DX above, own token for the new report; deploy/tna_gap_po_del_ext_3t.sql
    ("DE", "delext3t", "> 3", "r.DELIVERY_COUNT > 3", "r.DELIVERY_COUNT",
     [("4-5 TIMES", 5), ("6-8 TIMES", 8), ("ABOVE 8 TIMES", None)]),
    # 23-Dec-2026 (B&M > T&A): PO DELIVERY OVER AGING > 1 DAYS - EX-FACTORY-DEL DT more than 1 day before the report date
    # (literal "> 1", from day 2), any status; deploy/tna_gap_po_del_over_aging_1d.sql
    ("DV", "delovr1d", "> 1", "DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.AS_OF) > 1", "DATEDIFF(DAY, r.EX_FACTORY_DEL_DT, r.AS_OF)",
     [("2-3 DAYS", 3), ("4-7 DAYS", 7), ("ABOVE 7 DAYS", None)]),
]


def _p1_sql(tok, std, cond, val, rngs):
    case = "CASE " + " ".join(f"WHEN {val} <= {hi} THEN '{lab}'" for lab, hi in rngs if hi is not None) +            " ELSE '" + rngs[-1][0] + "' END"
    return (f", IFF({cond}, '{std}', NULL) AS {tok}_STD_DEGREE"
            f", IFF({cond}, {case}, NULL) AS {tok}_DEGREE_RANGE")


_GAP = _GAP + "".join(_p1_sql(t, std, c, v, r) for t, _k, std, c, v, r in P1_GAPS)
GAP_DIMS = GAP_DIMS + [d for t, *_x in P1_GAPS for d in ((f"{t}_STD_DEGREE", "STD DEGREE"), (f"{t}_DEGREE_RANGE", "DEGREE RANGE"))]


_ROUTING = routing_sql("r.STATUS", P2_NAME)   # PROCESS_DONE, PROCESS_PENDING (23-Dec-2026)


# 29-Dec-2026 (user: "READY/PLAN SELECTION AT THE TIME OF PO MAKING DATA SHOWING MAJOR GAP"): PO TYPE = what was picked when
# the PO was made - SAP PO header EKKO.UNSEZ ("Our reference"), READY or PLANNED. Was a guess from the Ready Stock Vendor
# master (only 3 of SAP's 75 READY POs came out READY). A PO saved without the choice shows NOT SELECTED (29-Dec: 11,382 of
# 15,914 pending POs, mostly made from Oct-2026), so the gap in feeding stays visible instead of being guessed.
_PO_TYPE_JOIN = (" LEFT JOIN (SELECT EBELN, MAX(NULLIF(UPPER(TRIM(UNSEZ)), '')) AS PO_TYPE_SAP FROM V2RETAIL.BRONZE.EKKO"
                 " WHERE LEFT(EBELN, 4) IN ('5100', '6100') GROUP BY 1) ek ON ek.EBELN = TO_VARCHAR(r.PO_NUMBER)")


def _ready_sql():
    return (", CASE WHEN ek.PO_TYPE_SAP IN ('READY', 'PLANNED') THEN ek.PO_TYPE_SAP WHEN ek.PO_TYPE_SAP IS NULL THEN 'NOT SELECTED'"
            " ELSE ek.PO_TYPE_SAP END AS PO_READY_PLAN")


# the Excel's BQ / CC / CI (28-Dec-2026, COLUMNS above); BQ joins as Excel's "&" does (a blank part is "", not NULL)
_XL_EXTRA = (", COALESCE(TO_VARCHAR(r.MAJOR_CATEGORY), '') || COALESCE(TO_VARCHAR(r.EXF_MTH2), '') || COALESCE(TO_VARCHAR(r.STATUS), '')"
             " AS COMB_KEY, r.ROUTING_IMAGES AS ROUTING_HL, r.ART_PIC AS PIC_HL"
             ", IFF(NULLIF(TRIM(TO_VARCHAR(r.GEN_ART)), '') IS NULL, NULL,"
             " 'https://articlemaster.v2retail.net/' || TRIM(TO_VARCHAR(r.GEN_ART)) || '.jpg') AS GARMENT_PHOTO_HL")


def _src():
    return (f"(SELECT r.*, {_MTH}, {_GAP}, DATEDIFF(DAY, r.C_STAT_DATE, r.AS_OF) AS OVER_AGING_D{_ROUTING}{_ready_sql()}{_XL_EXTRA} "
            f"FROM {_USE['view']} r{_PO_TYPE_JOIN})")


TOKENS = ["M0", "M1", "M2", "M3", "M4", "M5"]   # {M0}.. in headings = the report's month labels (NOV-26, DEC-26 ..)

DIMS = [c for c in COLUMNS if c["kind"] == "dim"]
MEAS = [c for c in COLUMNS if c["kind"] == "measure"]
BASE_COLS = sorted({c["col"] for c in COLUMNS} | {lv[2] for lv in _LEVELS} | {"S_NO", "AS_OF", "PO_NUMBER", "PEND_PO_QTY", "PEND_PO_VAL"}
                   | {c for c, _l in GAP_DIMS})

_read, _connect = make_reader("mis-tna-grc-explorer")
_META = {"at": 0.0, "val": None}
MONTHS = {}


def _heading(band):
    """A block name as a heading: the page splits "TOP / SUB" names into two heading rows, so " / " becomes " - "."""
    return (band or "OTHER").replace(" / ", " - ")


def _label(s):
    for t in TOKENS:
        s = s.replace("{" + t + "}", MONTHS.get(t) or t)
    return s


# 27-Nov-2026 (Pinku): TOTAL / SUB TOTAL of the ageing columns = the AVERAGE over the lines (was MAX); a single line is
# still its own value (the engine's _rowify strips AVG like MAX)
AVG_IDS = {"x_po_raised_del_ageing", "x_org_del_aging", "x_crnt_del_aging", "x_crnt_stat_over_aging"}


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEAS:
        sql = f"AVG({c['col']})" if c["id"] in AVG_IDS else c["sql"]
        groups.setdefault(_heading(c["band"]), []).append({"id": c["id"], "label": _label(c["label"]), "fmt": c["fmt"], "sql": sql})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    q = f"SELECT MAX(AS_OF), COUNT(*), ROUND(SUM(PEND_PO_VAL)), {', '.join('ANY_VALUE(' + t + '_LABEL)' for t in TOKENS)} FROM "
    try:
        names, rows = _read(q + VIEW_HIST)
        _USE["view"] = VIEW_HIST
    except Exception as e:  # noqa: BLE001 - the HIST view not made / not granted yet: the RPT view as before
        print("tna-grc explorer: HIST view not readable, using RPT:", e)
        _USE["view"] = VIEW_
        names, rows = _read(q + VIEW_)
    as_of, n, v = rows[0][:3] if rows else (None, 0, 0)
    for t, lab in zip(TOKENS, rows[0][3:] if rows else []):
        if lab:
            MONTHS[t] = str(lab)
    ready = None
    if as_of is not None and n:
        as_of = as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of)
        ready = {"run_id": as_of, "as_of": as_of, "status": "OK", "started_at": None, "finished_at": None, "rows": n,
                 "requested_by": None, "build_id": f"{as_of}:{n}:{v}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": ["One row per GRC-pending PO x article line of the T&A report (" + _USE["view"].split(".")[-1] + "), the columns of "
                       "the report's GRC PEND CLR sheet in the same order. The MIS Excel's columns show; the others are in the "
                       "folded column groups (+ above a heading). Refreshed every morning with the T&A report."]}
    _META.update(at=time.time(), val=val)
    return val


LEVELS = collections.OrderedDict((k, (lab, col, None)) for k, lab, col in _LEVELS)
# 01-Dec-2026 (Pinku: "filter by DEGREE RANGE and STD DEGREE"): the gap columns as filter levels too - a Filters pill and
# "Rows by DEGREE RANGE" (one row per range with counts / totals) on the ?rpt=overdue / ?rpt=revised views
LEVELS["OD_RANGE"] = ("DEGREE RANGE", "OD_DEGREE_RANGE", None)
LEVELS["OD_STD"] = ("STD DEGREE", "OD_STD_DEGREE", None)
LEVELS["RV_RANGE"] = ("DEGREE RANGE", "RV_DEGREE_RANGE", None)
LEVELS["RV_STD"] = ("STD DEGREE", "RV_STD_DEGREE", None)
LEVELS["RV2_RANGE"] = ("DEGREE RANGE", "RV2_DEGREE_RANGE", None)   # gap #4 PREVIEW buckets (04-Dec-2026)
LEVELS["RV2_STD"] = ("STD DEGREE", "RV2_STD_DEGREE", None)
LEVELS["AN_RANGE"] = ("DEGREE RANGE", "AN_DEGREE_RANGE", None)   # gap #19 ASN NOT REQUESTED
LEVELS["AN_STD"] = ("STD DEGREE", "AN_STD_DEGREE", None)
LEVELS["AR_RANGE"] = ("DEGREE RANGE", "AR_DEGREE_RANGE", None)   # gap #20 ASN RECEIVED BUT NOT APPROVED
LEVELS["AR_STD"] = ("STD DEGREE", "AR_STD_DEGREE", None)
LEVELS["AJ_STD"] = ("STD DEGREE", "AJ_STD_DEGREE", None)   # gap #21 ASN REJECTED (COUNT, no day ranges)
LEVELS["PA_RANGE"] = ("DEGREE RANGE", "PA_DEGREE_RANGE", None)   # gap #1 PO ACCEPTENCE DELAY (02-Dec-2026)
LEVELS["PA_STD"] = ("STD DEGREE", "PA_STD_DEGREE", None)
LEVELS["ID_RANGE"] = ("DEGREE RANGE", "ID_DEGREE_RANGE", None)   # gap #28 / #29 INITIAL DELIVERY VS ACTUAL DELIVERY (04-Dec-2026)
LEVELS["ID_STD"] = ("STD DEGREE", "ID_STD_DEGREE", None)
LEVELS["HD_RANGE"] = ("DEGREE RANGE", "HD_DEGREE_RANGE", None)   # T&A GAP - ASN ON HOLD (07-Dec-2026)
LEVELS["HD_STD"] = ("STD DEGREE", "HD_STD_DEGREE", None)
_RANGE_ORDER = {"OD_RANGE": "CASE K WHEN '1-5' THEN 1 WHEN '5-10' THEN 2 WHEN '10-15' THEN 3 WHEN '15-20' THEN 4 WHEN '> 20' THEN 5 ELSE 9 END",
                "RV_RANGE": "CASE K WHEN '0 OR EARLIER' THEN 1 WHEN '1-10' THEN 2 WHEN '10-20' THEN 3 WHEN '> 20' THEN 4 ELSE 9 END",
                "RV2_RANGE": "CASE K WHEN '2' THEN 1 WHEN '3-6' THEN 2 WHEN '7-10' THEN 3 WHEN '> 10' THEN 4 ELSE 9 END",
                "AN_RANGE": "CASE K WHEN '1-5' THEN 1 WHEN '5-10' THEN 2 WHEN '10-15' THEN 3 WHEN '15-20' THEN 4 WHEN '> 20' THEN 5 ELSE 9 END",
                "AR_RANGE": "CASE K WHEN '1-5' THEN 1 WHEN '5-10' THEN 2 WHEN '10-15' THEN 3 WHEN '15-20' THEN 4 WHEN '> 20' THEN 5 ELSE 9 END",
                "PA_RANGE": "CASE K WHEN '3-5' THEN 1 WHEN '5-7' THEN 2 WHEN '7-10' THEN 3 WHEN '10-15' THEN 4 WHEN '> 15' THEN 5 ELSE 9 END",
                "ID_RANGE": "CASE K WHEN '0 OR LESS' THEN 1 WHEN '1-2' THEN 2 WHEN '3-4' THEN 3 WHEN '10-20' THEN 4 WHEN '20-30' THEN 5 WHEN '> 30' THEN 6 ELSE 9 END",
                "ID_STD": "CASE K WHEN '< 5' THEN 1 WHEN '> 10' THEN 2 ELSE 9 END",
                "HD_RANGE": "CASE K WHEN '0-2 DAYS' THEN 1 WHEN '3-7 DAYS' THEN 2 WHEN 'ABOVE 7 DAYS' THEN 3 ELSE 9 END"}

for _t, _n, _k, _ti, _std, _st in STAGE_GAPS:   # gap S.NO 5-15 (03-Dec-2026)
    LEVELS[f"{_t}_RANGE"] = ("DEGREE RANGE", f"{_t}_DEGREE_RANGE", None)
    LEVELS[f"{_t}_STD"] = ("STD DEGREE", f"{_t}_STD_DEGREE", None)
    _RANGE_ORDER[f"{_t}_RANGE"] = "CASE K " + " ".join(f"WHEN '{r}' THEN {i + 1}" for i, r in enumerate(_stage_ranges(_std))) + " ELSE 9 END"

for _t, _k, _std, _c, _v, _r in P1_GAPS:   # T&A GAP (P1) reports (08-Dec-2026)
    LEVELS[f"{_t}_RANGE"] = ("DEGREE RANGE", f"{_t}_DEGREE_RANGE", None)
    LEVELS[f"{_t}_STD"] = ("STD DEGREE", f"{_t}_STD_DEGREE", None)
    _RANGE_ORDER[f"{_t}_RANGE"] = "CASE K " + " ".join(f"WHEN '{lab}' THEN {i + 1}" for i, (lab, _h) in enumerate(_r)) + " ELSE 9 END"

_EXP_KW = dict(
    key="tnagrc", prefix="/api/v1/mis/tna-grc-explorer", name="T&A GRC Pending Explorer", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: _src(), source_label="PULSE.V_BI_TNA_GRC_PEND_HIST (T&A GRC-PEND, Excel lines)",
    levels=LEVELS,
    presets={"store": ["DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY"], "product": ["VENDOR"]},
    cfg_table=f"{SCH}.TNA_GRC_EXP_CONFIG",          # made by the engine on an admin's first save (CREATE TABLE IF NOT EXISTS)
    default_cols=[c["id"] for c in COLUMNS],
    # one row per line: the grid reads rows as they are, so each tile is a per-row value summed (COUNT(S_NO) -> 1 a row;
    # a distinct-PO count cannot be summed that way, so there is no "Pending POs" tile)
    # 26-Nov-2026 (Pinku: "summary tiles should follow the grid's filters"): the V2Pulse report's 8 tiles, worked out over
    # the rows the filters leave (TOTAL / SUB TOTAL of /totals): POs = distinct PO, overdue = DEL-OVR-AGING > 3 / 7 / 15,
    # stage over-ageing = CRNT-STAT OVER-AGING > 0 (= the report's F_DEL_OVR_* / F_STAT_OVR, checked 26-Nov: 1,091/393/161/2,675)
    tile_sql={"T_LINES": "COUNT(S_NO)", "T_Q": "SUM(PEND_PO_QTY)", "T_V": "SUM(PEND_PO_VAL)",
              "T_PO": "COUNT(DISTINCT PO_NO)", "T_O3": "SUM(IFF(DEL_OVR_AGING > 3, 1, 0))", "T_O7": "SUM(IFF(DEL_OVR_AGING > 7, 1, 0))",
              "T_O15": "SUM(IFF(DEL_OVR_AGING > 15, 1, 0))", "T_SO": "SUM(IFF(CRNT_STAT_OVER_AGING > 0, 1, 0))",
              # 27-Nov-2026: tells the page the ageing totals are AVERAGES (AVG_IDS) - it shows them only when this is 1
              "T_AVG": "MAX(1)"},
    grain=["S_NO"],
    first_dims=[(c["col"], c["label"]) for c in DIMS] + GAP_DIMS,   # + the gap columns (01-Dec-2026)
    unique_grain=True,                               # one row per line: the grid reads rows as they are (no GROUP BY)
    detail_levels=[],                                # the filters are not extra grid columns
    level_order=dict({k: "1" for k in LEVELS}, **_RANGE_ORDER),   # ranges in their own order (01-Dec-2026)
    search=["VENDOR", "MAJOR_CATEGORY", "SUB_DIVISION", "STATUS", "SITE"], rank_sql="COUNT(*)",
    sort_re=r"^x_s_no$", file_stem="TNA_GRC_PEND")
EXP = Explorer(**_EXP_KW)
# PP GAP REPORTS (18-Dec-2026, user: "give PP reports their own layout, only V20888 saves"): the B&M > T&A > PP gap views
# (stmj-explorer.js PP_VIEWS: PP RECEIVE / APPROVAL / REJECTED / DISPATCH) read the same grid through this second explorer -
# same data, levels and rules, but its own "Save for everyone" layout (TNA_GRC_PP_EXP_CONFIG, started as a copy of
# TNA_GRC_EXP_CONFIG on 18-Dec) that only V20888 may save. The main GRC PEND report and the other gap views keep EXP's.
# 21-Dec-2026: the B&M > T&A > ASN gaps ASN APPLY > 1 DAYS BUT ASN NOT APPROVED (asnapply1d) and ASN APPROVED > 2 DAYS BUT
# GOODS NOT IN TRANSIT (asnappr2d), ASN ON HOLD > 2 DAYS (asnhold2d),
# ASN REJECTED > 2 DAYS (asnrej2d) and the B&M > T&A > QC gaps RFQC > 2 DAYS BUT GOODS NOT QC (rfqc2d),
# QC DONE > 1 DAYS BUT ASN NOT APPLY (qcdone1d) use this layout too (user: "like PP").
EXP_PP = Explorer(**dict(_EXP_KW, key="tnagrcpp", prefix="/api/v1/mis/tna-grc-pp-explorer",
                         name="T&A GRC Pending Explorer - PP gap reports", cfg_table=f"{SCH}.TNA_GRC_PP_EXP_CONFIG"))
EXP_PP.cfg_editors = {"V20888"}


def _default_layout():
    """The MIS Excel's opening view: blocks as headings, the hidden columns in column groups (folded per viewer by
    the page, P.oclDefault), PO NO .. VND NM frozen, the Excel's order."""
    groups = collections.OrderedDict()
    for c in COLUMNS:
        groups.setdefault(_heading(c["band"]), []).append(c["id"])
    return {"order": [c["id"] for c in COLUMNS], "groups": [{"name": g, "cols": ids} for g, ids in groups.items()],
            "outline": {c["id"]: 1 for c in COLUMNS if not c["shown"]},
            "frozen": {"_d_PO_NO": 1, "_d_SITE_CD": 1, "_d_VND_DZN_NO": 1, "_d_VENDOR_NAME": 1}}


def _with_default(engine_config):
    def _config(refresh=False):
        """Until an admin saves a layout of their own, the Excel's opening view is the layout (nothing is written)."""
        v = engine_config(refresh)
        if not v.get("updated_by"):
            v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
        return _place_new_cols(v)
    return _config


def _place_new_cols(v):
    """23-Dec-2026: a layout saved before the NEW_AFTER columns existed (PO TYPE (READY / PLAN), PROCESS DONE / PENDING) gets
    each right after its column (order, that column's heading group, the column list, frozen with it) instead of at the end,
    with its heading name. Only the served copy changes; nothing is written."""
    lab = dict(v.get("labels") or {})
    for c in COLUMNS:   # the heading names (the page falls back to the column name with "-" for a dim it has no name for)
        if c["id"] in NEW_AFTER and c["id"] not in lab:
            lab[c["id"]] = c["label"]
    v = dict(v, labels=lab)
    lay = dict(v.get("layout") or {})
    order = list(lay.get("order") or [])
    missing = [k for k in NEW_AFTER if k not in order]
    if not order or not missing:
        return v

    def _put(seq):
        seq = [c for c in seq if c not in missing]
        for k in missing:   # NEW_AFTER is in order, so a column that follows another new one finds it already placed
            if NEW_AFTER[k] in seq:
                i = seq.index(NEW_AFTER[k]) + 1
                seq[i:i] = [k]
        return seq

    def _has_anchor(seq):
        return any(NEW_AFTER[k] in seq for k in missing)
    lay["order"] = _put(order)
    if lay.get("groups"):
        lay["groups"] = [dict(g, cols=_put(g.get("cols") or [])) if _has_anchor(g.get("cols") or []) else g
                         for g in lay["groups"]]
    if isinstance(lay.get("frozen"), dict):
        lay["frozen"] = dict(lay["frozen"], **{k: 1 for k in missing if lay["frozen"].get(NEW_AFTER[k])})
    out = dict(v, layout=lay)
    if isinstance(v.get("cols"), list) and _has_anchor(v["cols"]):
        out["cols"] = _put(v["cols"])
    return out


EXP.config = _with_default(EXP.config)
EXP_PP.config = _with_default(EXP_PP.config)

# ── WARM-UP (19-Nov-2026): the first viewer of the day would pay Snowflake's cold start (3-5 s). After each T&A build
# (the report task runs 09:15 - 12:15 IST) the two opening views - GRC PEND CLR and REVALIDATION, page 1 sorted by PO -
# and their TOTAL / SUB TOTAL rows are asked for once here, exactly as the page asks, so they come from the cache.
import threading  # noqa: E402
from datetime import datetime, timedelta  # noqa: E402
from .mis_explorer_engine import RowsReq  # noqa: E402
from .mis_var_explorer import IST  # noqa: E402

# 03-Dec-2026: the T&A chain now builds by ~07:16 IST (PO_WISE 06:50, RPT 07:05, retries 07:50 / 08:50) - warm just after it
WARM_AT = [(7, 22), (8, 22), (9, 22), (10, 22)]
WARM_VIEWS = [{}, {"REVALIDATION": ["Yes"]}]          # ?rpt=clr, ?rpt=reval (the page's own opening filters)


def _warm_once():
    rows, totals = getattr(EXP, "rows_data", None), getattr(EXP, "totals_data", None)
    if rows is None or totals is None:
        return
    try:
        _meta(refresh=True)
        for f in WARM_VIEWS:
            rows(RowsReq(filters=f, sort="PO_NO", desc=False))
            totals(RowsReq(filters=f))
    except Exception as e:  # noqa: BLE001 - a warm-up never breaks the page
        print("tna-grc warm-up:", e)


def _warm_loop():
    time.sleep(100)
    _warm_once()
    while True:
        now = datetime.now(IST)
        nxt = min(now.replace(hour=h, minute=mi, second=0, microsecond=0) + timedelta(days=1)
                  if now.replace(hour=h, minute=mi, second=0, microsecond=0) <= now
                  else now.replace(hour=h, minute=mi, second=0, microsecond=0) for h, mi in WARM_AT)
        time.sleep(max(60.0, (nxt - now).total_seconds()))
        _warm_once()


threading.Thread(target=_warm_loop, name="tna-grc-warm", daemon=True).start()

router = EXP.router
router_pp = EXP_PP.router   # PP gap reports' own layout (18-Dec-2026)
