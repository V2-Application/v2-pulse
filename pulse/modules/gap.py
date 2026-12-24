"""Gap Reports (/gap, a section of the Library): one tab per gap data set. Each tab is an entry in TABS that names a
curated Snowflake view in V2RETAIL.PULSE and how to read it; the page and the API are generic, so a new gap report
is a new TABS entry (and its view), nothing else.

Every tab carries DIVISION, SUB-DIVISION and MAJOR CATEGORY columns (named per view in `cols`). All three are
mandatory on every run: one division, and one sub-division / major category or All ('*'), which keeps each result
inside one division. The picker values come from the tab's own
view, so a division or category with no rows in that data set is not offered. Store-level tabs (`store` set) are
limited to the caller's store scope like BI queries; article / PO tabs (MDM) are company level.
Queries go through the data gateway (cache, rate limit, query log). Gate: permission gap.view.

ACTIONS: every row can carry an action status (Open / To be reviewed / In progress / Resolved / Ignore) and a remark,
kept in Postgres ops.gap_action (+ ops.gap_action_log, migration 0014). A row is identified by row_key = md5 of its
three hierarchy columns and the tab's IDENT columns, computed in Snowflake (_rk), so the status stays on the row while
its figures change. Resolved / Ignored rows are hidden by default (status filter `st`); a Resolved row still in the
data REOPEN_DAYS later counts as Open again (reopened). Marking needs permission gap.action; viewing statuses gap.view."""
import hashlib
import io
import json
import re
import zipfile
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

from .. import audit, db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/gap")
VIEW = require("gap.view")
ACT = require("gap.action")
DB = "V2RETAIL.PULSE."
CACHE_SECONDS = 900
RATE_PER_HOUR = 900
ALL = "*"               # 'All' for sub-division / major category (division is always one value)
HIER_LABELS = ["Division", "Sub-division", "Major category"]
ROW_CAP = 3000          # rows sent to the page (totals and Excel cover all)
EXPORT_CAP = 150000     # rows in one Excel export
VALUES_CAP = 300        # values listed in a table column filter
CF_MAX_VALUES = 500     # values one text column filter may pick
SIDE_CHART = False      # breakdown chart beside the table: off on every tab, the table takes the full width

# Column types: t text, i whole number, n number (1 decimal), p ratio shown as %, pc already a percentage, d date.
# Filters: {"id", "label", "col"} = pick from the column's values; {"id", "label", "choices": [(label, sql), ...]};
# optional "default" = the choice the page starts on; "kind": "date" = a from / to date range on "col" (f_<id>=from,to);
# "search": True = a type-to-search box (long lists), "label_col" = the column shown beside the value (e.g. vendor name).
# "levels" renames the three hierarchy filters for a source whose
# hierarchy is not Division > Sub-division > Major category. A column may carry a 4th element: the SQL that computes it.
# fresh: SQL for the source's last refresh as an IST timestamp (or its data date when the source only has a date);
# optional asof_note: (label, SQL) for the data date when it differs (e.g. the fixture source file).
# store / store_nm: store code column(s) and their name column(s); the bar's Store filter picks one store.
# kpis: (label, aggregate SQL, type[, row condition]): with a condition the tile is a link that filters the rows, the
# Excel file and the column filter lists to it (query parameter k = tile index; the tiles themselves stay unfiltered).
# breakdown: column counted for the side chart (None = no chart, the table takes the full width). gap: condition for "gaps only".
# DC inward ASN views (GE pending / handover pending / in transit) share one column set and one set of figures.
DC_ASN_COLS = [("RDC", "RDC", "t"), ("PO_NO", "PO", "t"), ("VENDOR_NAME", "Vendor", "t"), ("VENDOR_CITY", "City", "t"),
               ("ARTICLE", "Article", "t"), ("ARTICLE_DESC", "Description", "t"), ("ASN_DATE_D", "ASN date", "d"),
               ("DAYS_SINCE_ASN", "Days since ASN", "i"), ("HANDOVER_STATUS", "Handover", "t"),
               ("HANDOVER_DATE_D", "Handover date", "d"), ("DAYS_IN_TRANSIT", "Days in transit", "i"),
               ("TRANSPORTER", "Transporter", "t"), ("LR_NO", "LR", "t"), ("EXPECTED_GE_D", "Expected GE", "d"),
               ("DAYS_OVER_TAT", "Days over TAT", "i"), ("GE_PLAN_STATUS", "GE plan", "t"),
               ("PENDING_QTY", "Pending qty", "i"), ("PENDING_VALUE", "Pending value", "i")]
DC_ASN_KPIS = [("POs", "count(distinct PO_NO)", "i"), ("Pending qty", "sum(PENDING_QTY)", "i"),
               ("Pending value", "sum(PENDING_VALUE)", "i"), ("Over TAT lines", "count_if(DAYS_OVER_TAT > 0)", "i")]

# Vendor tabs (V_GAP_VND_MJ) hold one row per vendor x category for EVERY period and plant group (stacked), so both
# filters are required: an empty choice falls back to the default instead of adding the overlapping periods up.
VND_PERIOD = {"id": "period", "label": "Period", "default": "Last 12 months", "required": True,
              "choices": [("Last 12 months", "PERIOD_CODE = 'L12M'"), ("Last 6 months", "PERIOD_CODE = 'L6M'"),
                          ("Last 3 months", "PERIOD_CODE = 'L3M'"), ("This FY to date", "PERIOD_CODE = 'FYTD'"),
                          ("Last FY", "PERIOD_CODE = 'LFY'"), ("This quarter", "PERIOD_CODE = 'TQ'"),
                          ("Last quarter", "PERIOD_CODE = 'LQ'"), ("This month", "PERIOD_CODE = 'TM'"),
                          ("Last month", "PERIOD_CODE = 'LM'")]}
VND_PLANT = {"id": "plant", "label": "Plant", "default": "All plants", "required": True,
             "choices": [("All plants", "PLANT_GRP = 'All plants'"), ("DH24 - FRK RDC", "PLANT_GRP = 'DH24 - FRK RDC'"),
                         ("DW01 - KOL DC", "PLANT_GRP = 'DW01 - KOL DC'"), ("Other DC (DK04, DH26)", "PLANT_GRP = 'Other DC'"),
                         ("Direct to store / HO", "PLANT_GRP = 'Direct to store / HO'")]}
VND_HEAD = [("PERIOD_RANGE", "Period", "t"), ("VND", "Vendor code", "t"), ("VND_NM", "Vendor", "t"),
            ("VND_CITY", "City", "t"), ("PLANTS", "Plants", "t")]

LOY_LEVELS = ["Program", "Zone", "Region"]
LOY_FRESH = ("max((select convert_timezone('Asia/Kolkata', max(LAST_ALTERED))::timestamp_ntz "
             "from V2RETAIL.INFORMATION_SCHEMA.TABLES where TABLE_SCHEMA = 'PULSE' and TABLE_NAME = 'LOY_GAP_BILL'))")

# Master OTP Usage (loy-otp): HIDDEN 23-Nov-2026 at Marketing's request. To show it again, put
# LOY_OTP_TAB back into TABS after loy-cancel (view PULSE.V_GAP_LOY_OTP and the IDENT entry are kept).
LOY_OTP_TAB = {"key": "loy-otp", "name": "Master OTP Usage", "group": "Loyalty",
     "description": "Membership-card discount bills where the store used the master OTP instead of the OTP sent to the customer "
                    "(Marketing's Membership Card V4 OTP check, latest run; data from 10-Nov-2026). Discount = card discount only.",
     "src": "V_GAP_LOY_OTP", "grain": "Bill", "cols": ("PROGRAM", "ZONE", "REGION"), "levels": LOY_LEVELS,
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": "max(RUN_DATE)", "asof_note": ("Latest bill", "max(BILL_DATE)"), "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("BILL_DATE", "Bill date", "d"), ("BILL_TIME", "Time", "t"),
                 ("RECEIPTID", "Receipt", "t"), ("MOB_MASK", "Mobile", "t"), ("CARD_TIER", "Card", "t"), ("EMPLOYEE", "Employee no.", "t"),
                 ("BILL_AMT", "Bill amount", "i"), ("DISC_AMT", "Card discount", "i"), ("OTP_STATUS", "Customer OTP", "t")],
     "filters": [{"id": "dt", "label": "Bill date", "col": "BILL_DATE", "kind": "date"},
                 {"id": "tier", "label": "Card", "col": "CARD_TIER"}, {"id": "otp", "label": "Customer OTP", "col": "OTP_STATUS"},
                 {"id": "emp", "label": "Employee no.", "col": "EMPLOYEE"}],
     "kpis": [("Bills", "count(*)", "i"), ("Stores", "count(distinct STORE)", "i"), ("Card discount", "sum(DISC_AMT)", "i"),
              ("No OTP sent", "count_if(OTP_STATUS = 'No OTP sent')", "i", "OTP_STATUS = 'No OTP sent'"),
              ("Employee numbers", "count_if(EMPLOYEE = 'Yes')", "i", "EMPLOYEE = 'Yes'")],
     "breakdown": None, "order": "BILL_DATE desc, BILL_TIME desc, RECEIPTID"}

TABS = [
    {"key": "mdm-rsg", "name": "MDM · Range Segment", "group": "MDM",
     "description": "Articles whose range segment (E / V / P / SP) does not match the band their MRP falls in, or is blank.",
     "src": "V_MST_MDM_RSG_GAP", "grain": "Variant article", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(LAST_REFRESHED)", "gap": None,
     "columns": [("GEN_ARTICLE", "Gen article", "t"), ("VAR_ARTICLE", "Variant", "t"), ("ARTICLE_DESC", "Description", "t"),
                 ("COLOR", "Colour", "t"), ("SIZE_", "Size", "t"), ("CURRENT_MRP", "MRP", "i"),
                 ("CURRENT_SEGMENT", "Tagged", "t"), ("SEGMENT_TO_BE", "Should be", "t"), ("MOVE", "Move", "t"),
                 ("GAP_REMARK", "Gap remark", "t"), ("STK_QTY_ALL_LOC", "Stock (all loc)", "i"),
                 ("PO_PENDING_QTY", "PO pending", "i"), ("NEW_GAP_TODAY", "New today", "t"),
                 ("GAP_FIRST_SEEN", "First seen", "d"), ("ARTICLE_CREATED_ON", "Created on", "d")],
     "filters": [{"id": "move", "label": "Move", "col": "MOVE"}, {"id": "stock", "label": "Stock status", "col": "STOCK_STATUS"}],
     "kpis": [("Articles with a gap", "count(*)", "i"), ("To upgrade", "count_if(MOVE='UPGRADE')", "i"),
              ("To downgrade", "count_if(MOVE='DOWNGRADE')", "i"), ("Segment blank", "count_if(MOVE='BLANK')", "i"),
              ("Stock qty", "sum(STK_QTY_ALL_LOC)", "i"), ("PO pending qty", "sum(PO_PENDING_QTY)", "i")],
     "breakdown": "GAP_REMARK", "order": "coalesce(STK_QTY_ALL_LOC,0)+coalesce(PO_PENDING_QTY,0) desc, GEN_ARTICLE"},

    {"key": "mdm-markdown", "name": "MDM · Markdown", "group": "MDM",
     "description": "Open PO lines whose markdown (MRP vs cost) is outside the allowed band: above 45% or below 20%.",
     "src": "V_RPT_MDM_MD_GAP", "grain": "PO line", "cols": ("DIV", "SUB_DIV", "MJ_CAT"), "store": None,
     "fresh": "max(LOADED_AT)", "gap": None,
     "columns": [("CRITERIA", "Criteria", "t"), ("PO_NO", "PO", "t"), ("PO_DATE", "PO date", "d"), ("PO_STATUS", "PO status", "t"),
                 ("PO_VDR_NM", "Vendor", "t"), ("VAR_ART", "Variant", "t"), ("GEN_ART_DESC", "Description", "t"),
                 ("SIZE", "Size", "t"), ("MRP", "MRP", "i"), ("PER_PC_COST", "Cost / pc", "n"),
                 ("MARKDOWN_PCT", "Markdown", "pc"), ("MD_BAND", "Band", "t"), ("PO_Q", "PO qty", "i"),
                 ("PO_VALUE", "PO value", "i"), ("MDM_REMARK", "MDM remark", "t"), ("ASSIGNED_TO", "Assigned to", "t"),
                 ("WEEK_STATUS", "Week status", "t"), ("WEEKS_OPEN", "Weeks open", "i"), ("FIRST_SEEN", "First seen", "d")],
     "filters": [{"id": "crit", "label": "Criteria", "col": "CRITERIA"}, {"id": "band", "label": "Markdown band", "col": "MD_BAND"}],
     "kpis": [("PO lines with a gap", "count(*)", "i"), ("POs", "count(distinct PO_NO)", "i"),
              ("PO qty", "sum(PO_Q)", "i"), ("PO value", "sum(PO_VALUE)", "i")],
     "breakdown": "MD_BAND", "order": "PO_VALUE desc nulls last, PO_NO"},

    {"key": "mdm-po-vendor", "name": "MDM · Article vs PO Vendor", "group": "MDM",
     "description": "POs raised on a vendor other than the article's vendor in the master, or where the article vendor is blank.",
     "src": "V_RPT_MDM_ART_PO_VDR_GAP", "grain": "PO × article", "cols": ("DIV", "SUB_DIV", "MJ_CAT"), "store": None,
     "fresh": "max(convert_timezone('Asia/Kolkata', LOADED_AT))::timestamp_ntz", "gap": None,
     "columns": [("PO_NO", "PO", "t"), ("PO_DATE", "PO date", "d"), ("PO_MONTH", "PO month", "t"), ("GEN_ART", "Gen article", "t"),
                 ("GEN_ART_DESC", "Description", "t"), ("PO_VDR_CD", "PO vendor", "t"), ("PO_VDR_NM", "PO vendor name", "t"),
                 ("ART_VDR_CD", "Article vendor", "t"), ("ART_VDR_NM", "Article vendor name", "t"),
                 ("GAP_REMARK", "Gap remark", "t"), ("PO_Q", "PO qty", "i"), ("PO_VALUE", "PO value", "i")],
     "filters": [{"id": "remark", "label": "Gap remark", "col": "GAP_REMARK"}, {"id": "month", "label": "PO month", "col": "PO_MONTH"}],
     "kpis": [("Lines with a gap", "count(*)", "i"), ("POs", "count(distinct PO_NO)", "i"),
              ("Articles", "count(distinct GEN_ART)", "i"), ("PO value", "sum(PO_VALUE)", "i")],
     "breakdown": "GAP_REMARK", "order": "PO_DATE desc, PO_NO"},

    {"key": "gondola", "name": "Gondola Allocation", "group": "Store",
     "description": "Gondolas planned for the month against last month, the same month last year (LYSP) and the auto plan.",
     "src": "V_BI_BM_DISPLAY_GAP", "grain": "Store × major category", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"),
     "store": "STORE_CODE", "store_nm": "STORE_NAME", "fresh": "max(convert_timezone('America/Los_Angeles', 'Asia/Kolkata', (select max(BUILT_AT) from V2RETAIL.PULSE.V_RPT_BM_DISPLAY_GAP)))", "asof_note": ("Plan month", "max(REPORT_MONTH)"), "gap": "ANY_GAP_F = 1",
     "columns": [("STORE_CODE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("ZONE_CODE", "Zone", "t"),
                 ("REGION_CODE", "Region", "t"), ("ST_STATUS", "Status", "t"), ("PLAN_MONTH", "Plan month", "t"),
                 ("FIX_PLAN", "Plan", "n"), ("FIX_PRIOR", "Last month", "n"), ("GAP_FIX_PRIOR", "vs last month", "p"),
                 ("FIX_LYSP", "LYSP", "n"), ("GAP_FIX_LYSP", "vs LYSP", "p"), ("FIX_AUTO", "Auto", "n"),
                 ("GAP_FIX_AUTO", "vs auto", "p"), ("MBQ_PLAN", "MBQ plan", "i"), ("MBQ_LYSP", "MBQ LYSP", "i"),
                 ("GAP_QTY_LYSP", "MBQ vs LYSP", "p"), ("GAP_STATUS", "Status", "t")],
     "filters": [{"id": "zone", "label": "Zone", "col": "ZONE_CODE"},
                 {"id": "type", "label": "Gap against", "choices": [("Last month", "GAP_PRIOR_F = 1"), ("LYSP", "GAP_LYSP_F = 1"),
                                                                   ("Auto plan", "GAP_AUTO_F = 1"), ("MBQ vs LYSP", "GAP_QTY_F = 1")]}],
     "kpis": [("Stores with a gap", "count(distinct STORE_CODE)", "i"), ("vs last month", "sum(GAP_PRIOR_F)", "i"),
              ("vs LYSP", "sum(GAP_LYSP_F)", "i"), ("vs auto plan", "sum(GAP_AUTO_F)", "i"),
              ("Gondolas planned", "sum(FIX_PLAN)", "n"), ("Gondolas last month", "sum(FIX_PRIOR)", "n")],
     "breakdown": "ZONE_CODE", "order": "abs(coalesce(GAP_FIX_PRIOR,0)) + abs(coalesce(GAP_FIX_LYSP,0)) desc, STORE_CODE"},

    {"key": "fixture", "name": "Fixture", "group": "Store",
     "description": "Fixtures installed in the store against the month's budget for purchase and for allocation.",
     "src": "V_BI_FIXGAP_ST_MAJCAT", "grain": "Store × floor × major category", "cols": ("DIV", "SUB_DIV", "MAJCAT"),
     "store": "ST_CD", "store_nm": "STORE_NAME", "fresh": "max(convert_timezone('Asia/Kolkata', LOADED_AT))::timestamp_ntz", "asof_note": ("Source file dated", "max(SOURCE_FILE_DATE)"),
     "gap": "(coalesce(DIFF_ALLOCATION,0) <> 0 or coalesce(DIFF_PURCHASE,0) <> 0)",
     "columns": [("ST_CD", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("ZONE", "Zone", "t"), ("REGION", "Region", "t"),
                 ("ST_STAT", "Status", "t"), ("FLR", "Floor", "t"), ("SSN", "Season", "t"), ("ST_FIX", "Installed", "n"),
                 ("OCT_BGT", "Budget", "n"), ("FRESH_FIX", "Fresh", "n"), ("BS_FIX", "Best seller", "n"),
                 ("C_ART_FIX", "Core article", "n"), ("SEPT_BGT_PURCHASE", "Budget (purchase)", "n"),
                 ("SEPT_BGT_ALLOCATION", "Budget (allocation)", "n"), ("DIFF_PURCHASE", "Gap (purchase)", "n"),
                 ("DIFF_ALLOCATION", "Gap (allocation)", "n")],
     "filters": [{"id": "zone", "label": "Zone", "col": "ZONE"},
                 {"id": "dir", "label": "Allocation gap", "choices": [("Short (gap < 0)", "DIFF_ALLOCATION < 0"),
                                                                     ("Excess (gap > 0)", "DIFF_ALLOCATION > 0")]}],
     "kpis": [("Stores with a gap", "count(distinct ST_CD)", "i"), ("Installed", "sum(ST_FIX)", "n"),
              ("Allocation budget", "sum(SEPT_BGT_ALLOCATION)", "n"), ("Net gap (allocation)", "sum(DIFF_ALLOCATION)", "n"),
              ("Net gap (purchase)", "sum(DIFF_PURCHASE)", "n")],
     "breakdown": "ZONE", "order": "abs(coalesce(DIFF_ALLOCATION,0)) desc, ST_CD"},

    {"key": "ars", "name": "ARS Allocation", "group": "Store",
     "description": "Store categories still short of MBQ, or over it, after the latest ARS allocation run.",
     "src": "V_BI_BM_ARS_GAP", "grain": "Store × major category", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"),
     "store": "STORE_CODE", "store_nm": "STORE_NAME", "fresh": "max(AS_OF)", "gap": "(SHORT_F = 1 or EXCESS_F = 1)",
     "columns": [("STORE_CODE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("ZONE_CODE", "Zone", "t"),
                 ("ST_STATUS", "Status", "t"), ("SSN", "Season", "t"), ("MBQ", "MBQ", "i"), ("DISP_Q", "Display qty", "i"),
                 ("STOCK_BEFORE", "Stock before", "i"), ("ALLOCATED", "Allocated", "i"), ("STOCK_AFTER", "Stock after", "i"),
                 ("SHORT_AFTER", "Short after", "i"), ("EXCESS_AFTER", "Excess after", "i"), ("FILL_BEFORE", "Fill before", "pc"),
                 ("FILL_AFTER", "Fill after", "pc"), ("FILL_BAND", "Fill band", "t"), ("SALE_Q_L7D", "Sale qty L7D", "i"),
                 ("DC_STOCK_LEFT", "DC stock left", "i"), ("HOLD_Q", "Hold qty", "i")],
     "filters": [{"id": "zone", "label": "Zone", "col": "ZONE_CODE"}, {"id": "band", "label": "Fill band", "col": "FILL_BAND"}],
     "kpis": [("Store categories short", "sum(SHORT_F)", "i"), ("Short qty", "sum(SHORT_AFTER)", "i"),
              ("Store categories in excess", "sum(EXCESS_F)", "i"), ("Excess qty", "sum(EXCESS_AFTER)", "i"),
              ("Allocated qty", "sum(ALLOCATED)", "i")],
     "breakdown": "FILL_BAND", "order": "coalesce(SHORT_AFTER,0) + coalesce(EXCESS_AFTER,0) desc, STORE_CODE"},

    {"key": "sale", "name": "Sale", "group": "Store",
     "description": "Store category sales against budget (last 7 days, last 4 weeks) and against last year.",
     "src": "V_BI_BM_SALE_GAP", "grain": "Store × major category", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"),
     "store": "STORE_CODE", "store_nm": "STORE_NAME", "fresh": "max(AS_OF)",
     "gap": "(GAP_L7D_F = 1 or GAP_L4W_F = 1 or GAP_L7D_LY_F = 1 or GAP_L4W_LY_F = 1 or GAP_SSN_F = 1)",
     "columns": [("STORE_CODE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("ZONE_CODE", "Zone", "t"),
                 ("ST_STATUS", "Status", "t"), ("SSN", "Season", "t"), ("SALE_L7D", "Sale L7D", "i"), ("BGT_L7D", "Budget L7D", "i"),
                 ("SALE_L4WK", "Sale L4W", "i"), ("BGT_L4WK", "Budget L4W", "i"), ("AVG_L7D_M", "Avg/day L7D", "n"),
                 ("AVG_L7D_LY", "Avg/day L7D LY", "n"), ("AVG_L4W_M", "Avg/day L4W", "n"), ("AVG_L4W_LY", "Avg/day L4W LY", "n"),
                 ("ACH_BAND", "Achievement", "t"), ("FLAG_L7D", "L7D", "t"), ("FLAG_L4W", "L4W", "t")],
     "filters": [{"id": "zone", "label": "Zone", "col": "ZONE_CODE"}, {"id": "band", "label": "Achievement", "col": "ACH_BAND"}],
     "kpis": [("Stores with a gap", "count(distinct STORE_CODE)", "i"), ("Sale L7D", "sum(SALE_L7D)", "i"),
              ("Budget L7D", "sum(BGT_L7D)", "i"), ("Achievement L7D", "100 * sum(SALE_L7D) / nullif(sum(BGT_L7D), 0)", "pc"),
              ("Achievement L4W", "100 * sum(SALE_L4WK) / nullif(sum(BGT_L4WK), 0)", "pc")],
     "breakdown": "ACH_BAND", "order": "coalesce(BGT_L7D,0) - coalesce(SALE_L7D,0) desc, STORE_CODE"},

    {"key": "mrst", "name": "MR-ST Allocation Checks", "group": "Store",
     "description": "Store × article exceptions from the latest MR-ST allocation checks (MSA available but not allocated, and so on).",
     "src": "V_BI_ALC_MRST_GAPS", "grain": "Check × store × article", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"),
     "store": "ST_CD", "store_nm": "ST_NM", "latest": "REPORT_DATE", "fresh": "max(REPORT_DATE)", "gap": None,
     "columns": [("CHECK_NO", "Check", "t"), ("CHECK_NAME", "Check name", "t"), ("LEVEL", "Level", "t"), ("ST_CD", "Store", "t"),
                 ("ST_NM", "Store name", "t"), ("ZONE_CODE", "Zone", "t"), ("ST_STAT", "Status", "t"),
                 ("GEN_ART", "Gen article", "t"), ("CLR", "Colour", "t"), ("VENDOR", "Vendor", "t"), ("GAP_QTY", "Gap qty", "i")],
     "filters": [{"id": "check", "label": "Check", "col": "CHECK_NAME"}, {"id": "zone", "label": "Zone", "col": "ZONE_CODE"}],
     "kpis": [("Exceptions", "count(*)", "i"), ("Stores", "count(distinct ST_CD)", "i"),
              ("Articles", "count(distinct GEN_ART)", "i"), ("Gap qty", "sum(GAP_QTY)", "i")],
     "breakdown": "CHECK_NAME", "order": "abs(coalesce(GAP_QTY,0)) desc, ST_CD"},

    # ------------------------------------------------ Store (GM review: fill rate, allocation checks, inter-store transfer)
    {"key": "fill-rate", "name": "Fill Rate < 85%", "group": "Store",
     "description": "Selling store categories holding less than 85% of MBQ in stock: short quantity and value, with RDC stock to fill from.",
     "src": "V_BI_STORE_FILL_RATE", "grain": "Store × major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"),
     "store": "ST_CD", "store_nm": "ST_NM", "latest": "AS_OF_DT", "fresh": "max(convert_timezone('America/Los_Angeles', 'Asia/Kolkata', BUILT_AT))", "asof_note": ("Stock snapshot", "max(AS_OF_DT)"), "gap": "BELOW85_F = 1 and SELLING_F = 1",
     "columns": [("ST_CD", "Store", "t"), ("ST_NM", "Store name", "t"), ("ZONE_CODE", "Zone", "t"), ("ST_STATUS", "Status", "t"),
                 ("MBQ", "MBQ", "i"), ("STOCK_Q", "Stock", "i"), ("FR", "Fill rate", "p"), ("FR_BAND", "Fill band", "t"),
                 ("SHORT_Q", "Short qty", "i"), ("SHORT_V", "Short value", "i"), ("SALE_Q_L7D", "Sale qty L7D", "i"),
                 ("SALE_Q_L30D", "Sale qty L30D", "i"), ("RDC_CD", "RDC", "t"), ("RDC_STK_Q", "RDC stock", "i")],
     "filters": [{"id": "zone", "label": "Zone", "col": "ZONE_CODE"}, {"id": "band", "label": "Fill band", "col": "FR_BAND"}],
     "kpis": [("Store categories below 85%", "count(*)", "i"), ("Short value", "sum(SHORT_V)", "i"),
              ("Short qty", "sum(SHORT_Q)", "i"), ("Stores", "count(distinct ST_CD)", "i"),
              ("Fill rate (stock / MBQ)", "100 * sum(STOCK_Q) / nullif(sum(MBQ), 0)", "pc")],
     "breakdown": "FR_BAND", "order": "SHORT_V desc nulls last, ST_CD"},

    {"key": "alc-checks", "name": "Allocation Gap Checks", "group": "Store",
     "restrict": "hidden",  # 09-Dec-2026 (Nikhil): hidden from the Gap Reports page for everyone, for now (not deleted). Remove this line to show it again.
     "description": "Latest ARS allocation run checked for gaps: zero allocation, MSA available but not allocated, display vs "
                    "allocation, pack size, fill rate and more. Company / RDC-level checks are visible to everyone.",
     "src": "V_BI_ALC_GAP", "grain": "Check × store / article × major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"),
     "store": "ST_CD", "store_nm": "ST_NM", "store_null_ok": True, "latest": "RUN_DATE", "fresh": "max(RUN_DATE)", "gap": "IS_GAP = 1",
     "columns": [("REPORT_CODE", "Check", "t"), ("REPORT_NAME", "Check name", "t"), ("LEVEL", "Level", "t"),
                 ("ST_CD", "Store", "t"), ("ST_NM", "Store name", "t"), ("ZONE_CODE", "Zone", "t"), ("RDC", "RDC", "t"),
                 ("GEN_ART", "Gen article", "t"), ("CLR", "Colour", "t"), ("BGT_DISP", "Budget display", "i"),
                 ("ALC_DISP", "Allocated display", "i"), ("MBQ", "MBQ", "i"), ("BEFORE_STK", "Stock before", "i"),
                 ("ALC_Q", "Allocated", "i"), ("AFTER_STK", "Stock after", "i"), ("SHORT_AFT", "Short after", "i"),
                 ("EXCESS_AFT", "Excess after", "i"), ("TTL_MSA", "MSA stock", "i"), ("HOLD_MSA", "Hold MSA", "i"),
                 ("PAK_SZ", "Pack size", "i"), ("GAP_QTY", "Gap qty", "i"), ("GAP_FLAG", "Gap", "t")],
     "filters": [{"id": "check", "label": "Check", "col": "REPORT_NAME"}, {"id": "level", "label": "Level", "col": "LEVEL"}],
     "kpis": [("Gaps found", "count(*)", "i"), ("Gap qty", "sum(GAP_QTY)", "i"),
              ("Stores", "count(distinct ST_CD)", "i"), ("Checks with gaps", "count(distinct REPORT_CODE)", "i")],
     "breakdown": "REPORT_NAME", "order": "abs(coalesce(GAP_QTY, 0)) desc, REPORT_CODE, ST_CD"},

    {"key": "ist", "name": "IST Opportunity", "group": "Store",
     "description": "Official inter-store transfer plan: excess stock in one store moved to a short store within 150 km "
                    "(10 units or more), with the extra 30-day sale it should bring. Shown when either store is yours.",
     "src": "V_CO_IST_TRANSFER", "grain": "Donor store → receiver store × major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"),
     "store": ("FROM_ST_CD", "TO_ST_CD"), "store_nm": ("FROM_ST_NM", "TO_ST_NM"), "latest": "AS_OF_DT", "fresh": "max(AS_OF_DT)", "gap": "KM <= 150 and QTY >= 10",
     "columns": [("FROM_ST_CD", "From store", "t"), ("FROM_ST_NM", "From name", "t"), ("FROM_ZONE", "From zone", "t"),
                 ("TO_ST_CD", "To store", "t"), ("TO_ST_NM", "To name", "t"), ("TO_ZONE", "To zone", "t"),
                 ("KM", "Km", "n"), ("KM_BAND", "Distance", "t"), ("QTY", "Transfer qty", "i"),
                 ("FROM_EXCESS", "Donor excess", "i"), ("TO_SHORT", "Receiver short", "i"), ("TO_ASP", "ASP", "i"),
                 ("EXTRA_SALE_30D", "Extra sale 30D", "i"), ("CLUSTER_MATCH", "Same cluster", "t")],
     "filters": [{"id": "km", "label": "Distance", "col": "KM_BAND"}, {"id": "zone", "label": "From zone", "col": "FROM_ZONE"}],
     "kpis": [("Transfers", "count(*)", "i"), ("Transfer qty", "sum(QTY)", "i"),
              ("Donor stores", "count(distinct FROM_ST_CD)", "i"), ("Extra sale 30D", "sum(EXTRA_SALE_30D)", "i")],
     "breakdown": "KM_BAND", "order": "QTY desc, FROM_ST_CD, TO_ST_CD"},

    # ------------------------------------------------ Buying & OTB (sub-division review sheet: PR-PO, NEG OTB, GRC)
    {"key": "otb-negative", "name": "Negative OTB", "group": "Buying & OTB",
     "description": "Major categories bought beyond plan: PO + GRC above the revised PR for the month (negative open-to-buy).",
     "src": "V_BI_PRPO_OTB", "grain": "Major category × month", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(try_to_timestamp(replace(LAST_REFRESHED, ' IST', ''), 'DD-MM-YYYY HH24:MI'))", "gap": "OTB_NEG < 0",
     "columns": [("MONTH_LABEL", "Month", "t"), ("HORIZON", "Horizon", "t"), ("SSN", "Season", "t"),
                 ("BUDGET", "Revised PR", "i"), ("PO", "PO raised", "i"), ("GRC", "GRC", "i"),
                 ("OTB_ADJ", "OTB", "i"), ("OTB_NEG", "Negative OTB", "i")],
     "filters": [{"id": "month", "label": "Month", "default": "Current month",
                  "choices": [("Current month", "MONTH_IDX = 0"), ("Next month", "MONTH_IDX = 1"),
                              ("Current + next 2 months", "MONTH_IDX between 0 and 2"),
                              ("Months 4-6 (future buying)", "MONTH_IDX between 3 and 5")]},
                 {"id": "horizon", "label": "Horizon", "col": "HORIZON"}],
     "kpis": [("Categories over-bought", "count(distinct MAJ_CAT)", "i"), ("Negative OTB qty", "sum(OTB_NEG)", "i"),
              ("Revised PR qty", "sum(BUDGET)", "i"), ("PO raised qty", "sum(PO)", "i")],
     "breakdown": "MONTH_LABEL", "order": "OTB_NEG, MAJ_CAT, MONTH_IDX"},

    {"key": "otb-closure", "name": "PR to PO (OTB closure)", "group": "Buying & OTB",
     "description": "Revised PR against PO raised: open-to-buy still pending per category and month, and how much is closed.",
     "src": "V_BI_PRPO_OTB", "grain": "Major category × month", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(try_to_timestamp(replace(LAST_REFRESHED, ' IST', ''), 'DD-MM-YYYY HH24:MI'))", "gap": "OTB_POS > 0",
     "columns": [("MONTH_LABEL", "Month", "t"), ("HORIZON", "Horizon", "t"), ("SSN", "Season", "t"),
                 ("BUDGET", "Revised PR", "i"), ("PO", "PO raised", "i"), ("GRC", "GRC", "i"),
                 ("OTB_POS", "Pending OTB", "i"),
                 ("CLOSURE", "Closure", "pc", "100 * (1 - coalesce(OTB_POS, 0) / nullif(BUDGET, 0))"),
                 ("OTB_NEG", "Negative OTB", "i")],
     "filters": [{"id": "window", "label": "Buying window", "default": "Current buying (this + next 2 months)",
                  "choices": [("Current buying (this + next 2 months)", "MONTH_IDX between 0 and 2"),
                              ("Future buying (months 4-5)", "MONTH_IDX between 3 and 4"),
                              ("Next 6 months", "MONTH_IDX between 0 and 5")]},
                 {"id": "month", "label": "Month", "col": "MONTH_LABEL"}],
     "kpis": [("Pending OTB qty", "sum(OTB_POS)", "i"), ("Revised PR qty", "sum(BUDGET)", "i"),
              ("PO raised qty", "sum(PO)", "i"),
              ("OTB closure", "100 * (1 - sum(OTB_POS) / nullif(sum(BUDGET), 0))", "pc")],
     "breakdown": "MONTH_LABEL", "order": "OTB_POS desc, MAJ_CAT, MONTH_IDX"},

    {"key": "grc-ach", "name": "GRC Achievement", "group": "Buying & OTB",
     "description": "GRC done this month against the revised PR (counted up to the PR), by major category. Quantities in thousands.",
     "src": "V_BI_PRGRC_PR_VS_PO", "grain": "Major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(try_to_timestamp(replace(LAST_REFRESHED, ' IST', ''), 'DD-MON-YYYY HH24:MI'))", "gap": "coalesce(MJ_GRC_ACH_PCT, 0) < 1 and coalesce(M0_REV_PR, 0) > 0",
     "columns": [("SSN", "Season", "t"), ("M0_LABEL", "Month", "t"), ("M0_REV_PR", "Revised PR (K)", "n"),
                 ("MTD_GRC", "GRC MTD (K)", "n"), ("MJ_MIN_GRC_PR", "GRC within PR (K)", "n"),
                 ("MJ_GRC_ACH_PCT", "Achievement", "p"), ("WK_GRC", "GRC this week (K)", "n"), ("TD_GRC", "GRC today (K)", "n"),
                 ("ACH_BAND", "Band", "t"), ("PR_STATUS", "PR status", "t")],
     "filters": [{"id": "band", "label": "Achievement band", "col": "ACH_BAND"}, {"id": "status", "label": "PR status", "col": "PR_STATUS"}],
     "kpis": [("GRC achievement", "100 * sum(MJ_MIN_GRC_PR) / nullif(sum(M0_REV_PR), 0)", "pc"),
              ("Revised PR (K)", "sum(M0_REV_PR)", "n"), ("GRC within PR (K)", "sum(MJ_MIN_GRC_PR)", "n"),
              ("Categories below 100%", "count(*)", "i")],
     "breakdown": "ACH_BAND", "order": "coalesce(M0_REV_PR,0) - coalesce(MJ_MIN_GRC_PR,0) desc, MAJ_CAT"},

    # ------------------------------------------------ Sourcing & T&A (T&A dashboard: overdue, status overageing, routing, PPT)
    # 08-Dec-2026 (MASTER V2Pulse finding, reports/2026-12-08_gap_tna_pages_source/): the 3 T&A pages read PULSE.V_BI_TNA_GRC_PEND,
    # which since 06-Nov is the B&M history copy without STATUS / AS_OF / DIVISION / VENDOR_* (pages failed: invalid identifier
    # 'STATUS'). They now read the T&A report's own view PULSE.V_BI_TNA_GRC_PEND_RPT (every column they use is there).
    {"key": "tna-overdue", "name": "Overdue PO", "group": "Sourcing & T&A",
     "description": "Open PO lines past their ex-factory delivery date with quantity still pending.",
     "src": "V_BI_TNA_GRC_PEND_RPT", "grain": "PO × article", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"), "store": None,
     "fresh": "max(try_to_timestamp(replace(LAST_REFRESHED, ' IST', ''), 'DD-MM-YYYY HH24:MI'))", "gap": "EX_FACTORY_DEL_DT < AS_OF and coalesce(PEND_PO_QTY, 0) > 0",
     "columns": [("PO_NUMBER", "PO", "t"), ("VENDOR_NAME", "Vendor", "t"), ("VND_CITY", "City", "t"), ("TA_NAME", "T&A", "t"),
                 ("GEN_ART", "Gen article", "t"), ("GEN_ART_DESC", "Description", "t"), ("PO_TYPE", "PO type", "t"),
                 ("DOC_DT", "PO date", "d"), ("EX_FACTORY_DEL_DT", "Ex-factory date", "d"),
                 ("CUR_DELIVERY_DATE", "Current delivery", "d"), ("DEL_OVR_AGING", "Days overdue", "i"),
                 ("STATUS", "Current status", "t"), ("PEND_PO_QTY", "Pending qty", "i"), ("PEND_PO_VAL", "Pending value", "i")],
     "filters": [{"id": "band", "label": "Overdue by", "col": "OVR_BAND"}, {"id": "status", "label": "Current status", "col": "STATUS"}],
     "kpis": [("Overdue POs", "count(distinct PO_NUMBER)", "i"), ("Pending qty", "sum(PEND_PO_QTY)", "i"),
              ("Pending value", "sum(PEND_PO_VAL)", "i"), ("Vendors", "count(distinct VENDOR_CODE)", "i")],
     "breakdown": "VENDOR_NAME", "order": "PEND_PO_QTY desc nulls last, PO_NUMBER"},

    {"key": "tna-status-age", "name": "Status Overageing > 7 days", "group": "Sourcing & T&A",
     "description": "PO lines stuck in their current production status more than 7 days beyond the routing TAT.",
     "src": "V_BI_TNA_GRC_PEND_RPT", "grain": "PO × article", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"), "store": None,
     "fresh": "max(try_to_timestamp(replace(LAST_REFRESHED, ' IST', ''), 'DD-MM-YYYY HH24:MI'))", "gap": "CRNT_STAT_OVER_AGING > 7 and coalesce(PEND_PO_QTY, 0) > 0",
     "columns": [("PO_NUMBER", "PO", "t"), ("VENDOR_NAME", "Vendor", "t"), ("TA_NAME", "T&A", "t"), ("GEN_ART_DESC", "Description", "t"),
                 ("STATUS", "Current status", "t"), ("C_STAT_DATE", "Status since", "d"), ("CRNT_STAT_AGEING", "Days in status", "i"),
                 ("ROUTING_BGT_TAT", "TAT (days)", "i"), ("CRNT_STAT_OVER_AGING", "Days over TAT", "i"),
                 ("CUR_DELIVERY_DATE", "Delivery date", "d"), ("DELIVERY_MONTH", "Delivery month", "t"),
                 ("PEND_PO_QTY", "Pending qty", "i"), ("PEND_PO_VAL", "Pending value", "i")],
     "filters": [{"id": "status", "label": "Current status", "col": "STATUS"},
                 {"id": "due", "label": "Delivery", "default": "Due within 21 days",
                  "choices": [("Due within 21 days", "CUR_DELIVERY_DATE <= dateadd(day, 21, AS_OF)"),
                              ("Due this month", "DELIVERY_MONTH = to_char(AS_OF, 'YYYY-MM')"),
                              ("Due later", "CUR_DELIVERY_DATE > dateadd(day, 21, AS_OF)")]}],
     "kpis": [("POs", "count(distinct PO_NUMBER)", "i"), ("Pending qty", "sum(PEND_PO_QTY)", "i"),
              ("Pending value", "sum(PEND_PO_VAL)", "i"), ("Vendors", "count(distinct VENDOR_CODE)", "i")],
     "breakdown": "STATUS", "order": "CRNT_STAT_OVER_AGING desc, PEND_PO_QTY desc, PO_NUMBER"},

    {"key": "tna-routing", "name": "Routing Gap", "group": "Sourcing & T&A",
     "description": "Stage-wise stuck quantity: ASN approved / QC done / RFQC over 2 days, ASN on hold or rejected, and early "
                    "stages (PO created, fabric, cutting) for deliveries due within 21 days.",
     "src": "V_BI_TNA_GRC_PEND_RPT", "grain": "PO × article", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"), "store": None,
     "fresh": "max(try_to_timestamp(replace(LAST_REFRESHED, ' IST', ''), 'DD-MM-YYYY HH24:MI'))",
     # 08-Dec-2026 (SRM Phase 2, Shubham "make the case change in pulse"): stage names compared UPPER(TRIM) and each old name
     # also as SRM's FINAL name (upper case: ASN APPROVAL DONE, QC PASS DONE, RFQC DONE, PO CREATE DONE, FABRIC ORDER DONE,
     # FABRIC RECEIVE DONE, CUTTING DONE; ASN ON HOLD / ASN REJECTED keep their words), so the report works before and after
     # the switch-on. Note: SRM merges PO ACKNOWLEDGED into PO CREATE DONE.
     "gap": "coalesce(PEND_PO_QTY, 0) > 0 and ((upper(trim(STATUS)) in ('ASN APPROVED', 'ASN APPROVAL DONE', 'QC DONE', 'QC PASS DONE', "
            "'RFQC', 'RFQC DONE') and CRNT_STAT_AGEING > 2)"
            " or upper(trim(STATUS)) in ('ASN ON HOLD', 'ASN REJECTED')"
            " or (upper(trim(STATUS)) in ('PO CREATED', 'PO CREATE DONE', 'FABRIC ORDERED', 'FABRIC ORDER DONE', 'FABRIC RECEIVED', "
            "'FABRIC RECEIVE DONE', 'CUTTING', 'CUTTING DONE') and CUR_DELIVERY_DATE <= dateadd(day, 21, AS_OF)))",
     "columns": [("STATUS", "Stage", "t"), ("PO_NUMBER", "PO", "t"), ("VENDOR_NAME", "Vendor", "t"), ("TA_NAME", "T&A", "t"),
                 ("GEN_ART_DESC", "Description", "t"), ("C_STAT_DATE", "In stage since", "d"),
                 ("CRNT_STAT_AGEING", "Days in stage", "i"), ("CUR_DELIVERY_DATE", "Delivery date", "d"),
                 ("PEND_PO_QTY", "Pending qty", "i"), ("PEND_PO_VAL", "Pending value", "i")],
     "filters": [{"id": "stage", "label": "Stage",
                  "choices": [("ASN approved > 2 days", "upper(trim(STATUS)) in ('ASN APPROVED', 'ASN APPROVAL DONE') and CRNT_STAT_AGEING > 2"),
                              ("QC done > 2 days", "upper(trim(STATUS)) in ('QC DONE', 'QC PASS DONE') and CRNT_STAT_AGEING > 2"),
                              ("RFQC > 2 days", "upper(trim(STATUS)) in ('RFQC', 'RFQC DONE') and CRNT_STAT_AGEING > 2"),
                              ("ASN on hold / rejected", "upper(trim(STATUS)) in ('ASN ON HOLD', 'ASN REJECTED')"),
                              ("PO created (due ≤ 21 days)", "upper(trim(STATUS)) in ('PO CREATED', 'PO CREATE DONE')"),
                              ("Fabric ordered (due ≤ 21 days)", "upper(trim(STATUS)) in ('FABRIC ORDERED', 'FABRIC ORDER DONE')"),
                              ("Fabric received (due ≤ 21 days)", "upper(trim(STATUS)) in ('FABRIC RECEIVED', 'FABRIC RECEIVE DONE')"),
                              ("Cutting (due ≤ 21 days)", "upper(trim(STATUS)) in ('CUTTING', 'CUTTING DONE')")]},
                 {"id": "vendor", "label": "Vendor", "col": "VENDOR_NAME"}],
     "kpis": [("Pending qty stuck", "sum(PEND_PO_QTY)", "i"), ("POs", "count(distinct PO_NUMBER)", "i"),
              ("ASN approved > 2 days qty", "sum(iff(upper(trim(STATUS)) in ('ASN APPROVED', 'ASN APPROVAL DONE'), PEND_PO_QTY, 0))", "i"),
              ("Vendors", "count(distinct VENDOR_CODE)", "i")],
     "breakdown": "STATUS", "order": "PEND_PO_QTY desc nulls last, PO_NUMBER"},

    {"key": "srm-ppt", "name": "PPT Overageing > 3 days", "group": "Sourcing & T&A",
     "description": "PPTs pending more than 3 days at their current step (costing, article creation, PO creation, approvals).",
     "src": "V_BI_SRM_PPT_PENDING_14", "grain": "PPT", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"), "store": None,
     "fresh": "max(AS_OF)", "gap": "PROCESS_AGEING > 3",
     "columns": [("PPT_NUMBER", "PPT", "t"), ("PPT_TYPE", "Type", "t"), ("VENDOR_NAME", "Vendor", "t"), ("STEP", "Pending at", "t"),
                 ("SRM_STATUS", "SRM status", "t"), ("PROCESS_AGEING", "Days at step", "i"), ("LOT_AGEING", "Days since lot", "i"),
                 ("STEPS_DONE", "Steps done", "i"), ("AGE_BAND", "Age band", "t")],
     "filters": [{"id": "step", "label": "Pending at", "col": "STEP"}, {"id": "band", "label": "Age band", "col": "AGE_BAND"}],
     "kpis": [("PPTs pending", "count(distinct PPT_NUMBER)", "i"), ("Over 30 days", "count_if(PROCESS_AGEING > 30)", "i"),
              ("Vendors", "count(distinct VENDOR_CODE)", "i"), ("Average days at step", "avg(PROCESS_AGEING)", "n")],
     "breakdown": "STEP", "order": "PROCESS_AGEING desc, PPT_NUMBER"},

    {"key": "srm-fabric", "name": "Fabric Routing", "group": "Sourcing & T&A",
     "description": "Fabric routing for approved PPTs pending more than 15 days, with the step and who it is pending with.",
     "src": "V_BI_SRM_FABRIC_ROUTING", "grain": "PPT", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"), "store": None,
     # This source carries the FABRIC hierarchy (Knits/Woven > K_Upper/W_Upper > Interlock/Poplin), not the merchandise one.
     "levels": ["Fabric division", "Fabric group", "Fabric type"],
     "fresh": "max(AS_OF)", "gap": "OVER15_F = 1",
     "columns": [("PPT_NO", "PPT", "t"), ("VENDOR_NAME", "Vendor", "t"), ("CITY", "City", "t"), ("DESIGN_NO", "Design", "t"),
                 ("FABRIC", "Fabric", "t"), ("PRICE", "Price", "i"), ("CURRENT_STEP", "Current step", "t"),
                 ("PENDING_WITH", "Pending with", "t"), ("PENDING_PORTAL", "Portal", "t"), ("PCT_COMPLETE", "Complete", "pc"),
                 ("AGEING_DAYS", "Days pending", "i"), ("AGE_BAND", "Age band", "t")],
     "filters": [{"id": "with", "label": "Pending with", "col": "PENDING_WITH"}, {"id": "band", "label": "Age band", "col": "AGE_BAND"}],
     "kpis": [("PPTs pending", "count(distinct PPT_NO)", "i"), ("Vendors", "count(distinct VENDOR_CODE)", "i"),
              ("Average days pending", "avg(AGEING_DAYS)", "n"), ("Over 30 days", "count_if(AGEING_DAYS > 30)", "i")],
     "breakdown": "PENDING_WITH", "order": "AGEING_DAYS desc, PPT_NO"},
    {"key": "srm-asn-ready", "name": "ASN Ready, Not Dispatched", "group": "Sourcing & T&A",
     "description": "Goods packed at the vendor with the ASN ready but not yet dispatched to the DC for more than 15 days.",
     "src": "V_BI_SRM_ASN_READY", "grain": "PO", "cols": ("DIVISION", "SUB_DIV", "MAJOR_CATEGORY"), "store": None,
     "fresh": "max(AS_OF)", "gap": "OVER15_F = 1",
     "columns": [("PO_NUMBER", "PO", "t"), ("PO_TYPE", "PO type", "t"), ("VENDOR_NAME", "Vendor", "t"), ("VENDOR_CITY", "City", "t"),
                 ("TOTAL_QTY", "Qty", "i"), ("ARTICLE_COUNT", "Articles", "i"), ("SAP_STATUS", "SAP status", "t"),
                 ("PACKING_LIST", "Packing list", "t"), ("DAYS_READY", "Days ready", "i"), ("READY_BUCKET", "Age band", "t")],
     "filters": [{"id": "band", "label": "Age band", "col": "READY_BUCKET"}, {"id": "sap", "label": "SAP status", "col": "SAP_STATUS"}],
     "kpis": [("POs waiting", "count(distinct PO_NUMBER)", "i"), ("Qty waiting", "sum(TOTAL_QTY)", "i"),
              ("Vendors", "count(distinct VENDOR_CODE)", "i"), ("Average days ready", "avg(DAYS_READY)", "n")],
     "breakdown": "VENDOR_NAME", "order": "DAYS_READY desc, TOTAL_QTY desc, PO_NUMBER"},

    # ------------------------------------------------ Vendor (vendor x major category scorecard + PR vs vendor orders)
    {"key": "vnd-top", "name": "Top Vendors (Value & Frequency)", "group": "Vendor",
     "description": "Vendors making up the first 80% of each category's PO value in the period: value, PO frequency, rank and "
                    "share, delivery and capacity, with every gap they carry. Merchandise POs (ZMNB / ZMNT) by PO date.",
     "src": "V_GAP_VND_MJ", "grain": "Vendor × major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(BUILT_AT_IST)", "gap": "TOP_F = 1",
     "columns": VND_HEAD + [("MJ_RANK", "Rank", "i"), ("MJ_SHARE", "Share of category", "p"),
                            ("MJ_CUM_SHARE", "Cumulative share", "p"), ("PO_VAL", "PO value", "i"), ("PO_CNT", "POs", "i"),
                            ("POS_PER_MONTH", "POs / month", "n"), ("MONTHS_ORDERED", "Months ordered", "i"),
                            ("AVG_PO_VAL", "Avg PO value", "i"), ("PO_QTY", "PO qty", "i"), ("COST_PC", "Cost / pc", "n"),
                            ("LAST_PO_DT", "Last PO", "d"), ("FILL_RATE", "Fill rate", "p"), ("OTD_RATE", "On time", "p"),
                            ("CAP_MONTH", "Capacity / month", "i"), ("VND_MJ_CNT", "Categories supplied", "i"),
                            ("GAP_LIST", "Gaps", "t")],
     "filters": [VND_PERIOD, VND_PLANT],
     "kpis": [("Vendors", "count(distinct VND)", "i"), ("PO value", "sum(PO_VAL)", "i"), ("POs", "sum(PO_CNT)", "i"),
              ("Value with a gap", "sum(iff(GAP_COUNT > 0, PO_VAL, 0))", "i")],
     "breakdown": "VND_CITY", "order": "PO_VAL desc, VND"},

    {"key": "vnd-depend", "name": "Single-Vendor Dependency", "group": "Vendor",
     "description": "Categories where one vendor holds 50% or more of the PO value in the period: supply risk if that "
                    "vendor slips, and no price competition.",
     "src": "V_GAP_VND_MJ", "grain": "Vendor × major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(BUILT_AT_IST)", "gap": "DEPEND_F = 1",
     "columns": VND_HEAD + [("MJ_SHARE", "Share of category", "p"), ("MJ_VND_CNT", "Vendors in category", "i"),
                            ("PO_VAL", "PO value", "i"), ("MJ_VAL", "Category value", "i"), ("PO_CNT", "POs", "i"),
                            ("CAP_MONTH", "Capacity / month", "i"), ("FWD_UTIL", "Load vs capacity (next 3 months)", "p"),
                            ("FILL_RATE", "Fill rate", "p"), ("OTD_RATE", "On time", "p"), ("GAP_LIST", "Gaps", "t")],
     "filters": [VND_PERIOD, VND_PLANT],
     "kpis": [("Categories dependent on one vendor", "count(distinct MAJ_CAT)", "i"), ("Vendors", "count(distinct VND)", "i"),
              ("Value with the one vendor", "sum(PO_VAL)", "i"), ("Category value", "sum(MJ_VAL)", "i")],
     "breakdown": "VND_CITY", "order": "MJ_SHARE desc, PO_VAL desc, VND"},

    {"key": "vnd-capacity", "name": "Vendor Capacity", "group": "Vendor",
     "description": "Vendors booked beyond their monthly production capacity (SAP vendor capacity master): open load in the "
                    "peak of the next 3 delivery months, or the peak month in the period, above capacity. Also top vendors "
                    "with no capacity on file. Load counts the vendor's pieces across all categories and plants. APP / GM only.",
     "src": "V_GAP_VND_MJ", "grain": "Vendor × major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(BUILT_AT_IST)", "gap": "(OVERCAP_F = 1 or NOCAP_F = 1)",
     "columns": VND_HEAD + [("CAP_STATUS", "Capacity master", "t"), ("VEND_TYPE", "Vendor type", "t"),
                            ("CAP_MONTH", "Capacity / month", "i"), ("CAP_V2", "Committed to V2", "i"),
                            ("AVG_MONTH_LOAD", "Avg monthly load", "i"), ("PEAK_MONTH_LOAD", "Peak monthly load", "i"),
                            ("PEAK_UTIL", "Peak vs capacity", "p"), ("FWD_PEAK_MONTH", "Busiest coming month", "t"),
                            ("FWD_PEAK_QTY", "Open load that month", "i"), ("FWD_UTIL", "Coming load vs capacity", "p"),
                            ("OPEN_QTY", "Open qty (this category)", "i"), ("PO_VAL", "PO value", "i"),
                            ("MJ_SHARE", "Share of category", "p"), ("GAP_LIST", "Gaps", "t")],
     "filters": [VND_PERIOD, VND_PLANT],
     "kpis": [("Vendors over capacity", "count(distinct iff(OVERCAP_F = 1, VND, null))", "i"),
              ("Top vendors without capacity", "count(distinct iff(NOCAP_F = 1, VND, null))", "i"),
              ("Open qty", "sum(OPEN_QTY)", "i"), ("PO value", "sum(PO_VAL)", "i")],
     "breakdown": "CAP_STATUS", "order": "coalesce(FWD_UTIL, PEAK_UTIL, 0) desc, PO_VAL desc, VND"},

    {"key": "vnd-delivery", "name": "Vendor Delivery (Fill / On Time)", "group": "Vendor",
     "description": "Vendors short on what was due: fill rate (GRC / qty due) under 85%, under 70% received by the delivery "
                    "date + 7 days, or 20%+ of open qty more than 30 days past due (deliver or short-close).",
     "src": "V_GAP_VND_MJ", "grain": "Vendor × major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(BUILT_AT_IST)", "gap": "(LOWFILL_F = 1 or LATE_F = 1 or OVERDUE_F = 1)",
     "columns": VND_HEAD + [("PO_VAL", "PO value", "i"), ("PO_CNT", "POs", "i"), ("DUE_QTY", "Qty due", "i"),
                            ("DUE_GRC_QTY", "Received", "i"), ("FILL_RATE", "Fill rate", "p"), ("OTD_RATE", "On time", "p"),
                            ("LEAD_DAYS", "Avg days PO to GRC", "n"), ("OPEN_QTY", "Open qty", "i"),
                            ("OPEN_VAL", "Open value", "i"), ("OVERDUE_QTY", "Open 30+ days late", "i"),
                            ("MJ_RANK", "Rank", "i"), ("GAP_LIST", "Gaps", "t")],
     "filters": [VND_PERIOD, VND_PLANT],
     "kpis": [("Vendors", "count(distinct VND)", "i"), ("Fill rate", "100 * sum(DUE_GRC_QTY) / nullif(sum(DUE_QTY), 0)", "pc"),
              ("Short qty", "sum(DUE_QTY) - sum(DUE_GRC_QTY)", "i"), ("Open 30+ days late", "sum(OVERDUE_QTY)", "i")],
     "breakdown": "GAP_LIST", "order": "coalesce(DUE_QTY, 0) - coalesce(DUE_GRC_QTY, 0) + coalesce(OVERDUE_QTY, 0) desc, VND"},

    {"key": "vnd-pattern", "name": "Vendor Cost & Ordering Pattern", "group": "Vendor",
     "description": "Cost per piece 15%+ above the category average (3+ vendors), many small POs (6+ POs averaging under 300 "
                    "pcs), a new vendor's first category order of Rs 10 lakh+, and a top-5 vendor (10%+ share) with no "
                    "PO for 90 days while the category is still being bought.",
     "src": "V_GAP_VND_MJ", "grain": "Vendor × major category", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(BUILT_AT_IST)", "gap": "(COST_F = 1 or FRAG_F = 1 or NEW_F = 1 or DORMANT_F = 1)",
     "columns": VND_HEAD + [("PO_VAL", "PO value", "i"), ("PO_QTY", "PO qty", "i"), ("COST_PC", "Cost / pc", "n"),
                            ("MJ_COST_PC", "Category cost / pc", "n"), ("COST_IDX", "Cost index (1 = average)", "n"),
                            ("PO_CNT", "POs", "i"), ("AVG_PO_QTY", "Avg PO qty", "i"), ("POS_PER_MONTH", "POs / month", "n"),
                            ("FIRST_PO_MJ", "First PO in category", "d"), ("LAST_PO_MJ", "Last PO in category", "d"),
                            ("DAYS_SINCE_LAST_PO", "Days since last PO", "i"), ("MJ_RANK", "Rank", "i"),
                            ("MJ_SHARE", "Share of category", "p"), ("GAP_LIST", "Gaps", "t")],
     "filters": [VND_PERIOD, VND_PLANT],
     "kpis": [("Vendors", "count(distinct VND)", "i"), ("Cost above category", "sum(COST_F)", "i"),
              ("Many small POs", "sum(FRAG_F)", "i"), ("Top vendors gone quiet", "sum(DORMANT_F)", "i")],
     "breakdown": "GAP_LIST", "order": "PO_VAL desc, VND"},

    {"key": "vnd-pr", "name": "PR vs Vendor Orders", "group": "Vendor",
     "description": "Each category's PR for a delivery month (PRPO plan) and the vendors it is ordered on: PR not yet ordered "
                    "(20%+ open, next 3 months), ordered beyond PR, no vendor yet, and vendors whose load that month is "
                    "above capacity. The PR row is company level; the plant filter applies to the vendor rows.",
     "src": "V_GAP_VND_PR", "grain": "Major category × delivery month × vendor", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"),
     "store": None, "fresh": "max(BUILT_AT_IST)", "gap": "GAP_COUNT > 0",
     "columns": [("MONTH_LABEL", "Delivery month", "t"), ("VND_NM", "Vendor", "t"), ("VND_CITY", "City", "t"),
                 ("PR_QTY", "Category PR", "i"), ("PRPO_GRC", "GRC so far", "i"), ("PRPO_OPEN_PO", "Open PO (plan)", "i"),
                 ("OTB_POS", "PR still to order", "i"), ("OTB_NEG", "Ordered beyond PR", "i"),
                 ("SCHED_QTY", "Ordered for the month", "i"), ("OPEN_QTY", "Still to deliver", "i"),
                 ("SCHED_VS_PR", "Ordered vs PR", "p"), ("VND_SHARE_OF_MJ", "Vendor share", "p"), ("VND_CNT", "Vendors", "i"),
                 ("VND_MONTH_LOAD", "Vendor load that month (all categories)", "i"), ("CAP_MONTH", "Capacity / month", "i"),
                 ("MONTH_UTIL", "Load vs capacity", "p"), ("CAP_STATUS", "Capacity master", "t"), ("GAP_LIST", "Gaps", "t")],
     "filters": [{"id": "month", "label": "Delivery month", "default": "Current + next 2 months",
                  "choices": [("Current + next 2 months", "MONTH_IDX between 0 and 2"), ("Current month", "MONTH_IDX = 0"),
                              ("Next month", "MONTH_IDX = 1"), ("Months 4-6", "MONTH_IDX between 3 and 5")]},
                 {"id": "plant", "label": "Plant", "default": "All plants", "required": True,
                  "choices": [(label, "(ROW_KIND = 'PR' or %s)" % cond) for label, cond in VND_PLANT["choices"]]}],
     "kpis": [("Category PR", "sum(iff(ROW_KIND = 'PR', PR_QTY, 0))", "i"),
              ("Ordered on vendors", "sum(iff(ROW_KIND = 'PO', SCHED_QTY, 0))", "i"),
              ("PR still to order", "sum(iff(ROW_KIND = 'PR', OTB_POS, 0))", "i"),
              ("Ordered beyond PR", "sum(iff(ROW_KIND = 'PR', OTB_NEG, 0))", "i"),
              ("Vendors", "count(distinct VND)", "i")],
     "breakdown": "MONTH_LABEL", "order": "MONTH_IDX, MAJ_CAT, iff(ROW_KIND = 'PR', 0, 1), SCHED_QTY desc nulls last, VND"},

    {"key": "po-ext", "name": "PO Extension & Penalty", "group": "Sourcing & T&A",
     "description": "PO lines whose delivery date was extended: how many times and by how many days, by the vendor (SRM) or "
                    "the V2 team (SAP), and the late-delivery penalty on the vendor's delay: 1-15 days 2%, 16-30 days 5%, "
                    "over 30 days 10% of the late value (GRC value; pending value while the line is open). POs since Oct-2025.",
     "src": "V_RPT_PO_EXT_GAP", "grain": "PO line", "cols": ("DIV", "SUB_DIV", "MAJ_CAT"), "store": None,
     "fresh": "max(LOADED_AT)", "gap": "VENDOR_DELAY_DAYS > 0",
     "columns": [("PO_NUMBER", "PO", "t"), ("PO_LINE_NO", "Line", "t"), ("PO_DATE", "PO date", "d"),
                 ("VENDOR_CODE", "Vendor code", "t"), ("VENDOR_NAME", "Vendor", "t"), ("SITE", "Site", "t"),
                 ("GEN_ART", "Gen article", "t"), ("GEN_ART_DESC", "Description", "t"), ("LINE_STATUS", "Status", "t"),
                 ("PO_QTY", "PO qty", "i"), ("PO_VAL", "PO value", "i"), ("GRC_QTY", "GRC qty", "i"),
                 ("ORIG_DEL_DATE", "Original delivery", "d"), ("CUR_DEL_DATE", "Current delivery", "d"),
                 ("TOTAL_SHIFT_DAYS", "Total shift (days)", "i"), ("TOTAL_EXT_N", "Extensions", "i"),
                 ("VENDOR_EXT_N", "By vendor", "i"), ("VENDOR_EXT_DAYS", "Vendor ext. days", "i"),
                 ("V2_EXT_N", "By V2 team", "i"), ("V2_EXT_DAYS", "V2 ext. days", "i"), ("V2_USERS", "V2 users", "t"),
                 ("EXTENDED_BY", "Extended by", "t"), ("LAST_EXT_BY", "Last extended by", "t"),
                 ("LAST_EXT_AT", "Last extended", "d"), ("FIRST_GRC", "First GRC", "d"),
                 ("LATE_NOW_DAYS", "Days past current date", "i"), ("VENDOR_DELAY_DAYS", "Vendor delay (days)", "i"),
                 ("DELAY_SLAB", "Penalty slab", "t"), ("PENALTY_PCT", "Penalty %", "p"), ("PENALTY_BASIS", "Penalty on", "t"),
                 ("PENALTY_BASE", "Late value", "i"), ("PENALTY_VAL", "Penalty", "i"),
                 ("BOOKED_PENALTY_VAL", "Booked in SAP", "i"),
                 ("PENALTY_GAP", "Penalty not booked", "i", "greatest(coalesce(PENALTY_VAL, 0) - coalesce(BOOKED_PENALTY_VAL, 0), 0)")],
     "filters": [{"id": "vnd", "label": "Vendor", "col": "VENDOR_CODE", "label_col": "VENDOR_NAME", "search": True},
                 {"id": "podt", "label": "PO date", "col": "PO_DATE", "kind": "date"},
                 {"id": "by", "label": "Extended by", "col": "EXTENDED_BY"}, {"id": "status", "label": "Line status", "col": "LINE_STATUS"},
                 {"id": "slab", "label": "Penalty slab", "col": "DELAY_SLAB"}],
     "kpis": [("POs extended", "count(distinct PO_NUMBER)", "i", "TOTAL_EXT_N > 0"),
              ("POs extended 2+ times", "count(distinct iff(TOTAL_EXT_N > 1, PO_NUMBER, null))", "i", "TOTAL_EXT_N > 1"),
              ("PO-line extensions by vendor", "sum(VENDOR_EXT_N)", "i", "VENDOR_EXT_N > 0"),
              ("PO-line extensions by V2 team", "sum(V2_EXT_N)", "i", "V2_EXT_N > 0"),
              ("Penalty (calculated)", "sum(PENALTY_VAL)", "i", "PENALTY_VAL > 0"),
              ("Booked in SAP", "sum(BOOKED_PENALTY_VAL)", "i", "BOOKED_PENALTY_VAL > 0"),
              ("Penalty not booked", "sum(greatest(coalesce(PENALTY_VAL, 0) - coalesce(BOOKED_PENALTY_VAL, 0), 0))", "i",
               "coalesce(PENALTY_VAL, 0) > coalesce(BOOKED_PENALTY_VAL, 0)")],
     "breakdown": None, "order": "PENALTY_VAL desc nulls last, PO_NUMBER, PO_LINE_NO"},

    # ------------------------------------------------ DC Inward (vendor ASN -> handover -> in transit -> gate entry -> GRC)
    {"key": "dc-asn-ge", "name": "ASN → Gate Entry Pending", "group": "DC Inward",
     "description": "Approved ASNs not yet gate-entered at the DC (handover pending plus in transit), against the GE TAT.",
     "src": "V_WM_ASN_GE_PENDING_DETAIL", "grain": "PO × article", "cols": ("DIVISION", "SUB_DIVISION", "MAJ_CATEGORY"),
     "store": None, "fresh": "max(try_to_timestamp(LAST_REFRESHED, 'DD-MM-YYYY HH24:MI'))", "gap": "DAYS_OVER_TAT > 0",
     "columns": DC_ASN_COLS,
     "filters": [{"id": "ho", "label": "Handover", "col": "HANDOVER_STATUS"}, {"id": "plan", "label": "GE plan", "col": "GE_PLAN_STATUS"}],
     "kpis": DC_ASN_KPIS, "breakdown": "RDC", "order": "DAYS_OVER_TAT desc, PENDING_QTY desc, PO_NO"},

    {"key": "dc-handover", "name": "ASN Handover Pending", "group": "DC Inward",
     "description": "ASNs approved but not yet handed over to the transporter (more than 2 days since the ASN).",
     "src": "V_WM_ASN_HANDOVER_PEND_DETAIL", "grain": "PO × article", "cols": ("DIVISION", "SUB_DIVISION", "MAJ_CATEGORY"),
     "store": None, "fresh": "max(try_to_timestamp(LAST_REFRESHED, 'DD-MM-YYYY HH24:MI'))", "gap": "DAYS_SINCE_ASN > 2",
     "columns": DC_ASN_COLS,
     "filters": [{"id": "age", "label": "Age band", "col": "ASN_AGE_BUCKET"}, {"id": "rdc", "label": "RDC", "col": "RDC"}],
     "kpis": DC_ASN_KPIS, "breakdown": "VENDOR_NAME", "order": "DAYS_SINCE_ASN desc, PENDING_QTY desc, PO_NO"},

    {"key": "dc-intransit", "name": "In Transit → Gate Entry Pending", "group": "DC Inward",
     "description": "Handed over and on the road but not yet gate-entered at the DC, past the transit TAT.",
     "src": "V_WM_ASN_INTRANSIT_GE_PEND_DETAIL", "grain": "PO × article", "cols": ("DIVISION", "SUB_DIVISION", "MAJ_CATEGORY"),
     "store": None, "fresh": "max(try_to_timestamp(LAST_REFRESHED, 'DD-MM-YYYY HH24:MI'))", "gap": "DAYS_OVER_TAT > 0",
     "columns": DC_ASN_COLS,
     "filters": [{"id": "plan", "label": "GE plan", "col": "GE_PLAN_STATUS"}, {"id": "age", "label": "Transit age", "col": "TRANSIT_AGE_BUCKET"}],
     "kpis": DC_ASN_KPIS, "breakdown": "TRANSPORTER", "order": "DAYS_OVER_TAT desc, PENDING_QTY desc, PO_NO"},

    {"key": "dc-ge-grc", "name": "Gate Entry → GRC Pending", "group": "DC Inward",
     "description": "Goods gate-entered at the DC but not yet GRC'd, more than 2 days after gate entry.",
     "src": "V_WM_GE_GRC_PENDING_DETAIL", "grain": "Gate entry × article", "cols": ("DIVISION", "SUB_DIVISION", "MAJ_CATEGORY"),
     "store": None, "fresh": "max(try_to_timestamp(LAST_REFRESHED, 'DD-MM-YYYY HH24:MI'))", "gap": "PENDING_DAYS > 2",
     "columns": [("RDC", "RDC", "t"), ("GATE_ENTRY_NO", "Gate entry", "t"), ("GATE_ENTRY_DATE_D", "GE date", "d"),
                 ("PENDING_DAYS", "Days pending", "i"), ("PENDING_BUCKET", "Age band", "t"), ("GRC_STATUS", "GRC status", "t"),
                 ("CRATES_SCANNED", "Crates scanned", "i"), ("PO_NO", "PO", "t"), ("VENDOR_NAME", "Vendor", "t"),
                 ("VENDOR_INVOICE_NO", "Invoice", "t"), ("ARTICLE", "Article", "t"), ("ARTICLE_DESC", "Description", "t"),
                 ("PO_QTY", "PO qty", "i"), ("GRC_QTY_TILL_DATE", "GRC so far", "i"), ("PENDING_QTY", "Pending qty", "i"),
                 ("PENDING_VALUE", "Pending value", "i")],
     "filters": [{"id": "age", "label": "Age band", "col": "PENDING_BUCKET"}, {"id": "rdc", "label": "RDC", "col": "RDC"}],
     "kpis": [("Gate entries pending", "count(distinct GATE_ENTRY_NO)", "i"), ("Pending qty", "sum(PENDING_QTY)", "i"),
              ("Pending value", "sum(PENDING_VALUE)", "i"), ("Oldest (days)", "max(PENDING_DAYS)", "i")],
     "breakdown": "RDC", "order": "PENDING_DAYS desc, PENDING_QTY desc, GATE_ENTRY_NO"},
    # ------------------------------------------------ Loyalty (VIP Club membership card: Silver Rs.200 = 2%, Gold Rs.500 = 5%, Platinum Rs.1,000 = 11%)
    # Bills from Axapta POS (completed bills only) since 1-Sep-2026, built into PULSE.LOY_GAP_BILL / LOY_GAP_CARD by
    # PULSE.SP_LOY_GAP_BUILD (task TASK_LOY_GAP_BUILD 09:30 / 13:30 / 18:30 IST). Card discount = line manual discount of
    # exactly 2 / 5 / 11 %. Mobiles are masked. Hierarchy = Program > Zone > Region (Program is the one 'division').
    {"key": "loy-emp", "name": "Employee Using Loyalty", "group": "Loyalty",
     "description": "Bills where the customer mobile is an active employee's mobile in HRMS: card bought or card discount "
                    "taken on an employee number. Emp status starts on Active; pick Left to see former employees.",
     "src": "V_GAP_LOY_EMP", "grain": "Bill", "cols": ("PROGRAM", "ZONE", "REGION"), "levels": LOY_LEVELS,
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": LOY_FRESH, "asof_note": ("Latest bill", "max(BILL_DATE)"), "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("BILL_DATE", "Bill date", "d"), ("BILL_TIME", "Time", "t"),
                 ("RECEIPTID", "Receipt", "t"), ("MOB_MASK", "Mobile", "t"), ("EMP_CODE", "Emp code", "t"), ("EMP_NAME", "Employee", "t"),
                 ("EMP_DESIG", "Designation", "t"), ("EMP_LOCATION", "Emp location", "t"), ("EMP_STATUS", "Emp status", "t"),
                 ("USAGE_TYPE", "Usage", "t"), ("CARD_TIER", "Card", "t"), ("BILL_AMT", "Bill amount", "i"),
                 ("LOY_DISC", "Card discount", "i"), ("DISC_PCT", "Discount %", "pc")],
     "filters": [{"id": "dt", "label": "Bill date", "col": "BILL_DATE", "kind": "date"},
                 {"id": "use", "label": "Usage", "col": "USAGE_TYPE"}, {"id": "est", "label": "Emp status", "default": "Active",
                  "choices": [("Active", "EMP_STATUS = 'Active'"), ("Left", "EMP_STATUS = 'Left'")]},
                 {"id": "tier", "label": "Card", "col": "CARD_TIER"}],
     "kpis": [("Employees", "count(distinct EMP_CODE)", "i"), ("Bills", "count(*)", "i"),
              ("Cards bought", "count_if(USAGE_TYPE <> 'Discount taken')", "i", "USAGE_TYPE <> 'Discount taken'"),
              ("Discount bills", "count_if(LOY_DISC > 0)", "i", "LOY_DISC > 0"), ("Card discount", "sum(LOY_DISC)", "i"),
              ("Active employees", "count(distinct iff(EMP_STATUS = 'Active', EMP_CODE, null))", "i", "EMP_STATUS = 'Active'")],
     "breakdown": None, "order": "BILL_DATE desc, BILL_TIME desc, RECEIPTID"},

    {"key": "loy-leak", "name": "Discount Leakage", "group": "Loyalty",
     "description": "Membership-card discount given beyond the rule: (1) card % above the customer's card (e.g. Silver Rs.200 "
                    "card given Gold 5% or Platinum 11%), (2) card discount on a number with no card. Other offers are not counted.",
     "src": "V_GAP_LOY_LEAK", "grain": "Bill", "cols": ("PROGRAM", "ZONE", "REGION"), "levels": LOY_LEVELS,
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": LOY_FRESH, "asof_note": ("Latest bill", "max(BILL_DATE)"), "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("BILL_DATE", "Bill date", "d"), ("BILL_TIME", "Time", "t"),
                 ("RECEIPTID", "Receipt", "t"), ("MOB_MASK", "Mobile", "t"), ("LEAK_TYPE", "Leak type", "t"), ("CARD_TIER", "Card held", "t"),
                 ("ENTITLED_PCT", "Entitled %", "pc"), ("GIVEN_PCT", "Given %", "pc"), ("BILL_AMT", "Amount paid", "i"),
                 ("DISC_AMT", "Card discount", "i"), ("EXCESS_DISC", "Excess discount", "i"), ("EMPLOYEE", "Employee no.", "t")],
     "filters": [{"id": "dt", "label": "Bill date", "col": "BILL_DATE", "kind": "date"},
                 {"id": "lt", "label": "Leak type", "col": "LEAK_TYPE"}, {"id": "tier", "label": "Card held", "col": "CARD_TIER"},
                 {"id": "emp", "label": "Employee no.", "col": "EMPLOYEE"}],
     "kpis": [("Bills", "count(*)", "i"), ("Stores", "count(distinct STORE)", "i"),
              ("Above card benefit", "count_if(LEAK_TYPE = 'Discount above card benefit')", "i", "LEAK_TYPE = 'Discount above card benefit'"),
              ("Without a card", "count_if(LEAK_TYPE = 'Card discount without a card')", "i", "LEAK_TYPE = 'Card discount without a card'"),
              ("Excess discount", "sum(EXCESS_DISC)", "i")],
     "breakdown": None, "order": "EXCESS_DISC desc nulls last, BILL_DATE desc, RECEIPTID"},

    {"key": "loy-sameday", "name": "Multiple Usage Same Day", "group": "Loyalty",
     "description": "One mobile taking the card discount on 2 or more bills on the same day. 'Gaps only' = 3+ bills or "
                    "different stores the same day.",
     "src": "V_GAP_LOY_SAMEDAY", "grain": "Mobile × day", "cols": ("PROGRAM", "ZONE", "REGION"), "levels": LOY_LEVELS,
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": LOY_FRESH, "asof_note": ("Latest bill", "max(BILL_DATE)"),
     "gap": "(STORES > 1 or BILLS >= 3)",
     "columns": [("STORE", "Store (first bill)", "t"), ("STORE_NAME", "Store name", "t"), ("BILL_DATE", "Date", "d"),
                 ("MOB_MASK", "Mobile", "t"), ("CARD_TIER", "Card", "t"), ("BILLS", "Bills", "i"), ("STORES", "Stores", "i"),
                 ("PATTERN", "Pattern", "t"), ("STORE_LIST", "Store list", "t"), ("FIRST_TIME", "First", "t"), ("LAST_TIME", "Last", "t"),
                 ("RECEIPTS", "Receipts", "t"), ("BILL_AMT", "Bill amount", "i"), ("DISC_AMT", "Card discount", "i"),
                 ("EMPLOYEE", "Employee no.", "t")],
     "filters": [{"id": "dt", "label": "Date", "col": "BILL_DATE", "kind": "date"},
                 {"id": "pat", "label": "Pattern", "col": "PATTERN"}, {"id": "tier", "label": "Card", "col": "CARD_TIER"},
                 {"id": "emp", "label": "Employee no.", "col": "EMPLOYEE"}],
     "kpis": [("Mobile-days", "count(*)", "i"), ("Mobiles", "count(distinct MOB_KEY)", "i"), ("Bills", "sum(BILLS)", "i"),
              ("3+ bills a day", "count_if(BILLS >= 3)", "i", "BILLS >= 3"),
              ("Different stores", "count_if(STORES > 1)", "i", "STORES > 1"), ("Card discount", "sum(DISC_AMT)", "i")],
     "breakdown": None, "order": "BILLS desc, STORES desc, DISC_AMT desc, BILL_DATE desc"},

    {"key": "loy-shared", "name": "Card Sharing (30 days)", "group": "Loyalty",
     "description": "Mobiles using the card discount at 3 or more stores, or on 10 or more bills, in the last 30 days - a "
                    "number shared with other shoppers or used by staff for walk-ins.",
     "src": "V_GAP_LOY_SHARED", "grain": "Mobile", "cols": ("PROGRAM", "ZONE", "REGION"), "levels": LOY_LEVELS,
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": LOY_FRESH, "asof_note": ("Latest bill", "max(LAST_DATE)"), "gap": None,
     "columns": [("STORE", "Main store", "t"), ("STORE_NAME", "Store name", "t"), ("MOB_MASK", "Mobile", "t"), ("CARD_TIER", "Card", "t"),
                 ("PATTERN", "Pattern", "t"), ("BILLS", "Bills", "i"), ("DAYS", "Days", "i"), ("STORES", "Stores", "i"),
                 ("STORE_LIST", "Store list", "t"), ("FIRST_DATE", "First", "d"), ("LAST_DATE", "Last", "d"),
                 ("BILL_AMT", "Bill amount", "i"), ("DISC_AMT", "Card discount", "i"), ("EMPLOYEE", "Employee no.", "t")],
     "filters": [{"id": "pat", "label": "Pattern", "col": "PATTERN"}, {"id": "tier", "label": "Card", "col": "CARD_TIER"},
                 {"id": "emp", "label": "Employee no.", "col": "EMPLOYEE"}],
     "kpis": [("Mobiles", "count(*)", "i"), ("3+ stores", "count_if(STORES >= 3)", "i", "STORES >= 3"),
              ("10+ bills", "count_if(BILLS >= 10)", "i", "BILLS >= 10"), ("Bills", "sum(BILLS)", "i"),
              ("Card discount", "sum(DISC_AMT)", "i")],
     "breakdown": None, "order": "STORES desc, BILLS desc, DISC_AMT desc"},

    {"key": "loy-multi", "name": "Multiple Membership Same Number", "group": "Loyalty",
     "description": "Mobiles that bought more than one membership card (any tier). 'Gaps only' = holding 2 or more cards now; "
                    "the rest re-bought after returning one.",
     "src": "V_GAP_LOY_MULTI", "grain": "Mobile", "cols": ("PROGRAM", "ZONE", "REGION"), "levels": LOY_LEVELS,
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": LOY_FRESH, "asof_note": ("Latest card bill", "max(LAST_DATE)"),
     "gap": "CARDS_HELD >= 2",
     "columns": [("STORE", "First store", "t"), ("STORE_NAME", "Store name", "t"), ("MOB_MASK", "Mobile", "t"), ("PATTERN", "Pattern", "t"),
                 ("CARDS_NOW", "Cards now", "t"), ("CARDS_BOUGHT", "Bought", "i"), ("CARDS_RETURNED", "Returned", "i"),
                 ("CARDS_HELD", "Held", "i"), ("STORES", "Stores", "i"), ("FIRST_DATE", "First bought", "d"),
                 ("LAST_DATE", "Last card bill", "d"), ("CARD_AMT", "Card amount", "i"), ("HISTORY", "History", "t"),
                 ("EMPLOYEE", "Employee no.", "t")],
     "filters": [{"id": "pat", "label": "Pattern", "col": "PATTERN"}, {"id": "emp", "label": "Employee no.", "col": "EMPLOYEE"}],
     "kpis": [("Mobiles", "count(*)", "i"), ("Holding 2+ cards", "count_if(CARDS_HELD >= 2)", "i", "CARDS_HELD >= 2"),
              ("2+ tiers", "count_if(PATTERN = 'Holds 2+ tiers')", "i", "PATTERN = 'Holds 2+ tiers'"),
              ("Cards bought", "sum(CARDS_BOUGHT)", "i"), ("Card amount", "sum(CARD_AMT)", "i")],
     "breakdown": None, "order": "CARDS_HELD desc, CARDS_BOUGHT desc, LAST_DATE desc"},

    {"key": "loy-cancel", "name": "Membership Cancellation", "group": "Loyalty",
     "description": "Membership cards returned / refunded at the till (not allowed): when and where it was bought, days held, "
                    "card discount enjoyed before the return, and whether the number holds a card now.",
     "src": "V_GAP_LOY_CANCEL", "grain": "Card return", "cols": ("PROGRAM", "ZONE", "REGION"), "levels": LOY_LEVELS,
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": LOY_FRESH, "asof_note": ("Latest return", "max(RETURN_DATE)"), "gap": None,
     "columns": [("STORE", "Return store", "t"), ("STORE_NAME", "Store name", "t"), ("RETURN_DATE", "Return date", "d"),
                 ("RETURN_TIME", "Time", "t"), ("RETURN_RECEIPT", "Return receipt", "t"), ("MOB_MASK", "Mobile", "t"),
                 ("CARD_TIER", "Card", "t"), ("CARDS_RETURNED", "Cards", "i"), ("REFUND_AMT", "Refund", "i"),
                 ("BUY_DATE", "Bought on", "d"), ("BUY_STORE", "Bought at", "t"), ("BUY_RECEIPT", "Purchase receipt", "t"),
                 ("DAYS_HELD", "Days held", "i"), ("RETURNED_AT", "Returned at", "t"),
                 ("DISC_BILLS_BEFORE_RETURN", "Discount bills before return", "i"),
                 ("DISC_BEFORE_RETURN", "Discount before return", "i"), ("STATUS_NOW", "Now", "t"), ("EMPLOYEE", "Employee no.", "t")],
     "filters": [{"id": "dt", "label": "Return date", "col": "RETURN_DATE", "kind": "date"},
                 {"id": "tier", "label": "Card", "col": "CARD_TIER"}, {"id": "now", "label": "Now", "col": "STATUS_NOW"},
                 {"id": "at", "label": "Returned at", "col": "RETURNED_AT"}],
     "kpis": [("Cards returned", "sum(CARDS_RETURNED)", "i"), ("Refund", "sum(REFUND_AMT)", "i"),
              ("Used discount first", "count_if(DISC_BILLS_BEFORE_RETURN > 0)", "i", "DISC_BILLS_BEFORE_RETURN > 0"),
              ("Discount before return", "sum(DISC_BEFORE_RETURN)", "i"),
              ("Cardless now", "count_if(STATUS_NOW = 'Cardless now')", "i", "STATUS_NOW = 'Cardless now'"),
              ("Stores", "count(distinct STORE)", "i")],
     "breakdown": None, "order": "RETURN_DATE desc, DISC_BEFORE_RETURN desc"},


    # ------------------------------------------------ Fraud Detection (24-Nov-2026)
    # Rule-based leakage checks only (no aging / amount thresholds): every row is money or goods that left, or a control
    # that was bypassed. Built into PULSE.FRD_* by PULSE.SP_FRD_GAP_BUILD (task TASK_FRD_GAP_BUILD 09:45 / 13:45 / 18:45
    # IST); views PULSE.V_GAP_FRD_*. HR tabs carry "restrict": "hr_audit" (only HR + Audit see them, see _allowed).
    {"key": "frd-fin-dup-inv", "name": "Duplicate Vendor Invoice", "group": "Fraud · Finance",
     "description": "Same vendor + same bill reference + same amount + same service month booked twice as separate non-PO invoices "
                    "(KR/KA). Documents reversed (FB08 / reversal flag, either side) or offset by a credit memo are left out; rent bills "
                    "that reuse one bill number for different months are not duplicates. 'Both paid' = the money has gone twice.",
     "src": "V_GAP_FRD_FIN_DUP_INV", "grain": "Duplicate document", "cols": ("L1", "L2", "L3"),
     "levels": ["Vendor type", "Account group", "Company / business area"], "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("VENDOR_CODE", "Vendor", "t"), ("VENDOR_NAME", "Vendor name", "t"), ("VENDOR_INV_REF", "Bill ref", "t"),
                 ("INV_DATE", "Bill date", "d"), ("ORIG_DOC", "First doc", "t"), ("ORIG_POST_DATE", "First posted", "d"),
                 ("ORIG_USER", "First by", "t"), ("ORIG_STATUS", "First status", "t"), ("DUP_DOC", "Duplicate doc", "t"),
                 ("DUP_POST_DATE", "Duplicate posted", "d"), ("DUP_USER", "Duplicate by", "t"), ("DUP_STATUS", "Duplicate status", "t"),
                 ("DUP_CLEARING_DOC", "Payment doc", "t"), ("AMOUNT_AT_RISK", "Amount", "i"), ("PAY_STATUS", "Pay status", "t"),
                 ("LINE_TEXT", "Text", "t")],
     "filters": [{"id": "dt", "label": "Duplicate posted", "col": "DUP_POST_DATE", "kind": "date"},
                 {"id": "ps", "label": "Pay status", "col": "PAY_STATUS"}],
     "kpis": [("Duplicates", "count(*)", "i"), ("Amount", "sum(AMOUNT_AT_RISK)", "i"),
              ("Both paid", "count_if(PAY_STATUS = 'Both paid')", "i", "PAY_STATUS = 'Both paid'"),
              ("Paid twice (Rs)", "sum(iff(PAY_STATUS = 'Both paid', AMOUNT_AT_RISK, 0))", "i"),
              ("Still open - stop payment", "count_if(DUP_STATUS = 'OPEN')", "i", "DUP_STATUS = 'OPEN'")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-fin-cash", "name": "Cash Collected, Not Posted (FBCJ)", "group": "Fraud · Finance",
     "description": "Store-days (last 90 days, up to 2 days ago) where the POS took cash sales but not a single cash receipt was "
                    "posted in the SAP cash journal (FBCJ) for the whole store. 'Never posted' = the store has no FBCJ posting "
                    "in 90 days (check if its cash journal is set up).",
     "src": "V_GAP_FRD_FIN_CASH_UNPOSTED", "grain": "Store × day", "cols": ("L1", "L2", "L3"), "levels": ["Stores", "Zone", "Region"],
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("BIZ_DATE", "Date", "d"), ("TILLS", "Tills", "i"),
                 ("BILLS", "Bills", "i"), ("POS_CASH_SALE", "POS cash sale", "i"), ("AMOUNT_AT_RISK", "Cash payable", "i"),
                 ("FBCJ_POSTED", "FBCJ posted", "i"), ("LAST_FBCJ_POSTED_DATE", "Last FBCJ posting", "d"),
                 ("STORE_HISTORY", "Store history", "t"), ("CASHIERS", "Cashiers", "t")],
     "filters": [{"id": "dt", "label": "Date", "col": "BIZ_DATE", "kind": "date"},
                 {"id": "hist", "label": "Store history", "col": "STORE_HISTORY"}],
     "kpis": [("Store-days", "count(*)", "i"), ("Stores", "count(distinct STORE)", "i"), ("Cash not posted", "sum(AMOUNT_AT_RISK)", "i"),
              ("Stores never posted", "count(distinct iff(STORE_HISTORY = 'Never posted', STORE, null))", "i", "STORE_HISTORY = 'Never posted'")],
     "breakdown": None, "order": "BIZ_DATE desc, AMOUNT_AT_RISK desc"},

    {"key": "frd-fin-vendor-emp", "name": "Vendor Linked to Employee", "group": "Fraud · Finance",
     "description": "Trade / service vendors (not employee or store accounts) whose contact mobile or bank account belongs to a V2 "
                    "employee, with payments, invoices, POs or an open balance in FY26-27. Conflict of interest / ghost vendor risk.",
     "src": "V_GAP_FRD_FIN_VENDOR_EMP", "grain": "Vendor", "cols": ("L1", "L2", "L3"),
     "levels": ["Link", "Vendor group", "Employee dept"], "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("VENDOR_CODE", "Vendor", "t"), ("VENDOR_NAME", "Vendor name", "t"), ("VENDOR_CITY", "City", "t"),
                 ("VENDOR_CREATED_ON", "Created on", "t"), ("VENDOR_CREATED_BY", "Created by", "t"), ("MATCH_TYPE", "Match", "t"),
                 ("MATCH_ON", "Matched on", "t"), ("EMPLOYEES", "Employee(s)", "t"), ("EMP_STATUS", "Emp status", "t"),
                 ("AMOUNT_AT_RISK", "Paid FY26-27", "i"), ("INVOICED_FY", "Invoiced FY26-27", "i"), ("OPEN_PAYABLE", "Open payable", "i"),
                 ("LAST_PAY", "Last payment", "d"), ("PO_CNT_FY", "POs", "i"), ("PO_USERS", "PO users", "t")],
     "filters": [{"id": "mt", "label": "Match", "col": "MATCH_TYPE"}, {"id": "es", "label": "Emp status", "col": "EMP_STATUS"}],
     "kpis": [("Vendors", "count(*)", "i"), ("Paid FY26-27", "sum(AMOUNT_AT_RISK)", "i"),
              ("Bank a/c match", "count_if(MATCH_TYPE = 'Bank a/c')", "i", "MATCH_TYPE = 'Bank a/c'"),
              ("Active employees", "count_if(EMP_STATUS = 'Active')", "i", "EMP_STATUS = 'Active'"),
              ("Open payable", "sum(OPEN_PAYABLE)", "i")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-fin-same-period", "name": "Same Month Billed Twice (Different Bill No.)", "group": "Fraud · Finance",
     "description": "Same vendor + same business area + same amount + same service month (read from the line text, e.g. RENT NOV-26 / "
                    "01.11.26-30.11.26) booked again under a DIFFERENT bill number in FY26-27. Reversed documents and amounts offset by a "
                    "credit memo are left out. 'Same narration' = the two texts are identical apart from numbers - strongest signal.",
     "src": "V_GAP_FRD_FIN_SAME_PERIOD", "grain": "Second document", "cols": ("L1", "L2", "L3"),
     "levels": ["Narration", "Account group", "Company / business area"], "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("VENDOR_CODE", "Vendor", "t"), ("VENDOR_NAME", "Vendor name", "t"), ("SERVICE_MONTH", "Service month", "t"),
                 ("ORIG_DOC", "First doc", "t"), ("ORIG_REF", "First bill no.", "t"), ("ORIG_POST_DATE", "First posted", "d"),
                 ("ORIG_STATUS", "First status", "t"), ("ORIG_TEXT", "First text", "t"), ("DUP_DOC", "Second doc", "t"),
                 ("DUP_REF", "Second bill no.", "t"), ("DUP_POST_DATE", "Second posted", "d"), ("DUP_USER", "Second by", "t"),
                 ("DUP_STATUS", "Second status", "t"), ("DUP_TEXT", "Second text", "t"), ("DUP_CLEARING_DOC", "Payment doc", "t"),
                 ("AMOUNT_AT_RISK", "Amount", "i"), ("PAY_STATUS", "Pay status", "t"), ("NARRATION", "Narration", "t")],
     "filters": [{"id": "dt", "label": "Second posted", "col": "DUP_POST_DATE", "kind": "date"},
                 {"id": "ps", "label": "Pay status", "col": "PAY_STATUS"},
                 {"id": "vnd", "label": "Vendor", "col": "VENDOR_CODE", "search": True, "label_col": "VENDOR_NAME"}],
     "kpis": [("Documents", "count(*)", "i"), ("Amount", "sum(AMOUNT_AT_RISK)", "i"),
              ("Same narration", "count_if(NARRATION = 'Same narration')", "i", "NARRATION = 'Same narration'"),
              ("Both paid", "count_if(PAY_STATUS = 'Both paid')", "i", "PAY_STATUS = 'Both paid'"),
              ("Still open - stop payment", "count_if(DUP_STATUS = 'OPEN')", "i", "DUP_STATUS = 'OPEN'")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-pur-inv-no-gr", "name": "Invoice on Reversed Goods Receipt", "group": "Fraud · Purchase (B&M)",
     "description": "PO invoices (MIRO / MRRL) whose quantity is above the net goods received on the referenced GRN, because the GRN "
                    "was reversed or returned after invoicing and no credit memo followed: the vendor is paid for goods V2 does not hold.",
     "src": "V_GAP_FRD_PUR_INV_NO_GR", "grain": "PO line × GRN", "cols": ("L1", "L2", "L3"), "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("PO_NO", "PO", "t"), ("PO_ITEM", "Item", "t"), ("BSART", "PO type", "t"), ("VENDOR_CODE", "Vendor", "t"),
                 ("VENDOR_NAME", "Vendor name", "t"), ("SITE", "Site", "t"), ("ARTICLE", "Article", "t"), ("PO_CREATED_BY", "PO by", "t"),
                 ("GR_DOC", "GRN", "t"), ("GR_MVTS", "GR movements", "t"), ("GR_USERS", "GR users", "t"), ("IR_DOC", "Invoice", "t"),
                 ("IR_DATE", "Invoice date", "d"), ("IR_USER", "Invoice by", "t"), ("IR_QTY", "Invoiced qty", "i"), ("GR_QTY", "Net GR qty", "i"),
                 ("AMOUNT_AT_RISK", "Over-invoiced", "i"), ("PAY_STATUS", "Pay status", "t"), ("PAYMENT_DOC", "Payment doc", "t"),
                 ("PAID_ON", "Paid on", "d")],
     "filters": [{"id": "dt", "label": "Invoice date", "col": "IR_DATE", "kind": "date"},
                 {"id": "ps", "label": "Pay status", "col": "PAY_STATUS"},
                 {"id": "vnd", "label": "Vendor", "col": "VENDOR_CODE", "search": True, "label_col": "VENDOR_NAME"}],
     "kpis": [("Lines", "count(*)", "i"), ("POs", "count(distinct PO_NO)", "i"), ("Over-invoiced", "sum(AMOUNT_AT_RISK)", "i"),
              ("Already paid", "count_if(PAY_STATUS = 'Paid')", "i", "PAY_STATUS = 'Paid'")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-pur-deldate", "name": "Delivery Date Changed After GRC", "group": "Fraud · Purchase (B&M)",
     "description": "Merchandise POs whose delivery date was pushed back AFTER the goods were fully received, from a date before the "
                    "first GRC (late) to one on / after it (looks on time) - the late-delivery penalty is avoided. Penalty at the "
                    "V2 slabs (1-15 days 2%, 16-30 5%, >30 10% of GRC value). 'Vendor portal (SRM)' = changed via SRM (POWERBI user).",
     "src": "V_GAP_FRD_PUR_DELDATE", "grain": "PO × changing user", "cols": ("L1", "L2", "L3"), "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("PO_NO", "PO", "t"), ("VENDOR_CODE", "Vendor", "t"), ("VENDOR_NAME", "Vendor name", "t"), ("SITE", "Site", "t"),
                 ("PO_CREATED_BY", "PO by", "t"), ("CHANGED_BY", "Changed by", "t"), ("CHANGER_TYPE", "Changer", "t"), ("TCODE", "T-code", "t"),
                 ("CHANGED_ON", "Changed on", "d"), ("ORIG_DEL_MIN", "Original del. date", "d"), ("FIRST_GR", "First GRC", "d"),
                 ("LAST_GR", "Last GRC", "d"), ("NEW_DEL_MAX", "New del. date", "d"), ("MAX_LATE_DAYS", "Days late hidden", "i"),
                 ("LINES", "Lines", "i"), ("GRC_VAL", "GRC value", "i"), ("AMOUNT_AT_RISK", "Penalty avoided", "i")],
     "filters": [{"id": "dt", "label": "Changed on", "col": "CHANGED_ON", "kind": "date"},
                 {"id": "ct", "label": "Changer", "col": "CHANGER_TYPE"}, {"id": "cb", "label": "Changed by", "col": "CHANGED_BY"},
                 {"id": "vnd", "label": "Vendor", "col": "VENDOR_CODE", "search": True, "label_col": "VENDOR_NAME"}],
     "kpis": [("POs", "count(distinct PO_NO)", "i"), ("Penalty avoided", "sum(AMOUNT_AT_RISK)", "i"),
              ("By V2 users", "count_if(CHANGER_TYPE = 'V2 user')", "i", "CHANGER_TYPE = 'V2 user'"),
              ("Via vendor portal", "count_if(CHANGER_TYPE = 'Vendor portal (SRM)')", "i", "CHANGER_TYPE = 'Vendor portal (SRM)'"),
              ("GRC value", "sum(GRC_VAL)", "i")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-pur-sod", "name": "Same User: PO + GRN / Invoice", "group": "Fraud · Purchase (B&M)",
     "description": "Vendor POs (FY26-27 activity, service / stock-transfer POs left out) where the user who created the PO also "
                    "posted its goods receipt and / or invoice - no segregation of duties. Shared IDs (FMS_HO0x, MDM_TEAMx) make this blind "
                    "for most POs.",
     "src": "V_GAP_FRD_PUR_SOD", "grain": "PO", "cols": ("L1", "L2", "L3"), "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("PO_NO", "PO", "t"), ("BSART", "PO type", "t"), ("PO_DATE", "PO date", "t"), ("VENDOR_CODE", "Vendor", "t"),
                 ("VENDOR_NAME", "Vendor name", "t"), ("PO_USER", "User", "t"), ("GR_DOCS_SAME", "GRNs by same user", "t"),
                 ("IR_DOCS_SAME", "Invoices by same user", "t"), ("GR_VAL", "GR value", "i"), ("AMOUNT_AT_RISK", "Invoice value", "i"),
                 ("FIRST_DT", "First", "d"), ("LAST_DT", "Last", "d")],
     "filters": [{"id": "u", "label": "User", "col": "PO_USER"}],
     "kpis": [("POs", "count(*)", "i"), ("Invoice value", "sum(AMOUNT_AT_RISK)", "i"), ("Users", "count(distinct PO_USER)", "i")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-pur-po-after-doc", "name": "PO Raised After Vendor Bill", "group": "Fraud · Purchase (B&M)",
     "description": "GRNs / invoices posted in FY26-27 whose vendor document (delivery note or invoice) is dated BEFORE the PO was created - "
                    "goods or services were bought first and the PO raised afterwards to regularise it. Reversed GRNs / invoices are left out.",
     "src": "V_GAP_FRD_PUR_PO_AFTER_DOC", "grain": "PO × document", "cols": ("L1", "L2", "L3"), "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("PO_NO", "PO", "t"), ("BSART", "PO type", "t"), ("PO_DATE", "PO created", "d"), ("PO_CREATED_BY", "PO by", "t"),
                 ("VENDOR_CODE", "Vendor", "t"), ("VENDOR_NAME", "Vendor name", "t"), ("SITE", "Site", "t"), ("DOC_TYPE", "Document", "t"),
                 ("DOC_NO", "Doc no.", "t"), ("VENDOR_REF", "Vendor ref", "t"), ("VENDOR_DOC_DATE", "Vendor doc date", "d"),
                 ("DAYS_BEFORE_PO", "Days before PO", "i"), ("POSTED_ON", "Posted on", "d"), ("POSTED_BY", "Posted by", "t"),
                 ("AMOUNT_AT_RISK", "Value", "i")],
     "filters": [{"id": "dt", "label": "PO created", "col": "PO_DATE", "kind": "date"}, {"id": "dtp", "label": "Document", "col": "DOC_TYPE"},
                 {"id": "vnd", "label": "Vendor", "col": "VENDOR_CODE", "search": True, "label_col": "VENDOR_NAME"}],
     "kpis": [("Documents", "count(*)", "i"), ("POs", "count(distinct PO_NO)", "i"), ("Value", "sum(AMOUNT_AT_RISK)", "i"),
              ("PO users", "count(distinct PO_CREATED_BY)", "i")],
     "breakdown": None, "order": "DAYS_BEFORE_PO desc"},

    {"key": "frd-hr-after-exit", "name": "Salary Paid After Leaving", "group": "Fraud · HR", "restrict": "hr_audit",
     "description": "Left employees paid by bank (real UTR) for 3+ days beyond their leaving date in the 26th-25th pay cycle, with no "
                    "punch or leave after the exit. Amount = pay pro-rated for the excess days. [ABSCONDED] = exit reason Absconding. "
                    "Not netted against FnF recovery.",
     "src": "V_GAP_FRD_HR_AFTER_EXIT", "grain": "Employee × month", "cols": ("L1", "L2", "L3"), "levels": ["HR", "Zone", "Region"],
     "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("E_CODE", "Emp code", "t"), ("NAME", "Name", "t"), ("DESIGNATION", "Designation", "t"), ("LOCATION", "Location", "t"),
                 ("SALARY_MONTH", "Salary month", "t"), ("LEAVING_DATE", "Leaving date", "d"), ("EXIT_TYPE", "Exit type", "t"),
                 ("PAY_CYCLE", "Pay cycle", "t"), ("PAYABLE_DAYS", "Payable days", "n"), ("ELIGIBLE_DAYS", "Eligible days", "n"),
                 ("EXCESS_DAYS", "Excess days", "n"), ("PAID_BY_BANK", "Paid by bank", "i"), ("AMOUNT_AT_RISK", "Overpaid", "i"),
                 ("UTR", "UTR", "t"), ("PAID_ON", "Paid on", "d")],
     "filters": [{"id": "m", "label": "Salary month", "col": "SALARY_MONTH"}, {"id": "x", "label": "Exit type", "col": "EXIT_TYPE"}],
     "kpis": [("Employees", "count(distinct E_CODE)", "i"), ("Overpaid", "sum(AMOUNT_AT_RISK)", "i"), ("Salary paid", "sum(PAID_BY_BANK)", "i"),
              ("Absconders", "count_if(EXIT_TYPE = 'Absconding')", "i", "EXIT_TYPE = 'Absconding'"),
              ("Full cycle after exit", "count_if(ELIGIBLE_DAYS = 0)", "i", "ELIGIBLE_DAYS = 0")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-hr-ghost", "name": "Ghost Pay (No Attendance)", "group": "Fraud · HR", "restrict": "hr_audit",
     "description": "Salary paid by bank for 10+ payable days while the HRMS attendance shows 2 or fewer punch / leave days in that "
                    "26th-25th cycle (employee had not left). Drivers may not punch on the road - check trip logs.",
     "src": "V_GAP_FRD_HR_GHOST", "grain": "Employee × month", "cols": ("L1", "L2", "L3"), "levels": ["HR", "Zone", "Region"],
     "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("E_CODE", "Emp code", "t"), ("NAME", "Name", "t"), ("DESIGNATION", "Designation", "t"), ("LOCATION", "Location", "t"),
                 ("CURRENT_STATUS", "Status", "t"), ("SALARY_MONTH", "Salary month", "t"), ("PAY_CYCLE", "Pay cycle", "t"),
                 ("PAYABLE_DAYS", "Payable days", "n"), ("PUNCH_DAYS", "Punch days", "i"), ("LEAVE_DAYS", "Leave days", "i"),
                 ("PAID_BY_BANK", "Paid by bank", "i"), ("AMOUNT_AT_RISK", "At risk", "i"), ("UTR", "UTR", "t"), ("PAID_ON", "Paid on", "d")],
     "filters": [{"id": "m", "label": "Salary month", "col": "SALARY_MONTH"}, {"id": "loc", "label": "Location", "col": "LOCATION"}],
     "kpis": [("Employees", "count(distinct E_CODE)", "i"), ("Emp-months", "count(*)", "i"), ("At risk", "sum(AMOUNT_AT_RISK)", "i"),
              ("Zero punches", "count_if(PUNCH_DAYS = 0 and LEAVE_DAYS = 0)", "i", "PUNCH_DAYS = 0 and LEAVE_DAYS = 0")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-hr-wrong-ac", "name": "Paid to Another Employee's Account", "group": "Fraud · HR", "restrict": "hr_audit",
     "description": "Salary / FnF bank credits (since Dec-2025, real UTR) to an account that is not the payee's own but is registered in "
                    "HRMS to a different person (not the same name, DOB or mobile). Most rows are the 16-Jul-26 FnF upload, whose account "
                    "column looks mis-sorted - verify those UTRs with the bank statement.",
     "src": "V_GAP_FRD_HR_WRONG_AC", "grain": "Bank credit", "cols": ("L1", "L2", "L3"), "levels": ["HR", "Zone", "Region"],
     "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("PAY_ID", "Payment id", "t"), ("E_CODE", "Payee code", "t"), ("NAME", "Payee", "t"), ("DESIGNATION", "Designation", "t"),
                 ("LOCATION", "Location", "t"), ("PAYMENT_DATE", "Paid on", "d"), ("PAYMENT_REMARK", "Remark", "t"),
                 ("AMOUNT_AT_RISK", "Amount", "i"), ("CREDITED_ACCOUNT", "Credited a/c", "t"), ("UTR", "UTR", "t"),
                 ("ACCOUNT_REGISTERED_TO", "A/c belongs to", "t"), ("ACCOUNT_OWNER_NAME", "A/c owner", "t"),
                 ("ACCOUNT_OWNER_LOCATION", "Owner location", "t"), ("BATCH", "Batch", "t")],
     "filters": [{"id": "dt", "label": "Paid on", "col": "PAYMENT_DATE", "kind": "date"}, {"id": "b", "label": "Batch", "col": "BATCH"}],
     "kpis": [("Credits", "count(*)", "i"), ("Amount", "sum(AMOUNT_AT_RISK)", "i"),
              ("16-Jul FnF upload", "count_if(BATCH = '16-Jul-26 FnF upload')", "i", "BATCH = '16-Jul-26 FnF upload'"),
              ("Other", "count_if(BATCH = 'Other')", "i", "BATCH = 'Other'")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},

    {"key": "frd-hr-double", "name": "Same Amount Paid Twice", "group": "Fraud · HR", "restrict": "hr_audit",
     "description": "Two bank credits with different real UTRs of the same amount (Rs 500+) to the same employee within 20 days, "
                    "since Jun-2025 (arrear / FnF / incentive / bonus / reimbursement / re-process / return remarks left out). "
                    "A bounced first credit re-sent would also show - check the bank return file.",
     "src": "V_GAP_FRD_HR_DOUBLE", "grain": "Second credit", "cols": ("L1", "L2", "L3"), "levels": ["HR", "Zone", "Region"],
     "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("PAY_ID", "Payment id", "t"), ("E_CODE", "Emp code", "t"), ("NAME", "Name", "t"), ("DESIGNATION", "Designation", "t"),
                 ("LOCATION", "Location", "t"), ("FIRST_PAYMENT_DATE", "First paid", "d"), ("FIRST_UTR", "First UTR", "t"),
                 ("PAYMENT_DATE", "Paid again", "d"), ("UTR", "Second UTR", "t"), ("AMOUNT_AT_RISK", "Amount", "i"),
                 ("BANK_ACCOUNT", "A/c", "t"), ("PAYMENT_REMARK", "Remark", "t")],
     "filters": [{"id": "dt", "label": "Paid again", "col": "PAYMENT_DATE", "kind": "date"}, {"id": "loc", "label": "Location", "col": "LOCATION"}],
     "kpis": [("Credits", "count(*)", "i"), ("Employees", "count(distinct E_CODE)", "i"), ("Amount", "sum(AMOUNT_AT_RISK)", "i"),
              ("Since Dec-2025", "count_if(PAYMENT_DATE >= '2025-12-01')", "i", "PAYMENT_DATE >= '2025-12-01'")],
     "breakdown": None, "order": "PAYMENT_DATE desc, AMOUNT_AT_RISK desc"},

    {"key": "frd-hr-shared-ac", "name": "One Bank A/c, Two Active Employees", "group": "Fraud · HR", "restrict": "hr_audit",
     "description": "Bank account registered in HRMS to two or more ACTIVE employees who are not the same person (different name, DOB, "
                    "mobile and PAN) - one person can draw two salaries. Amount = bank credits to this employee in FY26-27.",
     "src": "V_GAP_FRD_HR_SHARED_AC", "grain": "Employee", "cols": ("L1", "L2", "L3"), "levels": ["HR", "Zone", "Region"],
     "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("E_CODE", "Emp code", "t"), ("NAME", "Name", "t"), ("DESIGNATION", "Designation", "t"), ("LOCATION", "Location", "t"),
                 ("BANK_ACCOUNT", "Bank a/c", "t"), ("BANK_NAME", "Bank", "t"), ("OTHER_EMPLOYEES", "Same a/c also for", "t"),
                 ("AMOUNT_AT_RISK", "Paid FY26-27", "i"), ("LAST_PAID", "Last paid", "d")],
     "filters": [{"id": "loc", "label": "Location", "col": "LOCATION"}],
     "kpis": [("Employees", "count(*)", "i"), ("Accounts", "count(distinct BANK_ACCOUNT)", "i"), ("Paid FY26-27", "sum(AMOUNT_AT_RISK)", "i")],
     "breakdown": None, "order": "BANK_ACCOUNT, E_CODE"},

    {"key": "frd-hr-reactivated", "name": "Re-activated After Absconding / Blacklist", "group": "Fraud · HR", "restrict": "hr_audit",
     "description": "Employees marked Absconding or Blacklisted in HRMS who were made active again - same employee code re-activated, or "
                    "re-joined under a new code with the same Aadhaar / PAN. Amount = salary paid by bank since re-activation. Check who "
                    "re-activated and why (remark).",
     "src": "V_GAP_FRD_HR_REACTIVATED", "grain": "Employee", "cols": ("L1", "L2", "L3"), "levels": ["HR", "Zone", "Region"],
     "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("E_CODE", "Emp code", "t"), ("NAME", "Name", "t"), ("DESIGNATION", "Designation", "t"), ("LOCATION", "Location", "t"),
                 ("CURRENT_STATUS", "Status now", "t"), ("HOW", "How", "t"), ("PREV_E_CODE", "Earlier code", "t"), ("EXIT_TYPE", "Exit", "t"),
                 ("LEAVING_DATE", "Leaving date", "d"), ("EXIT_MARKED_ON", "Exit marked on", "d"), ("EXIT_MARKED_BY", "Exit by (HRMS user id)", "t"),
                 ("EXIT_REMARK", "Exit remark", "t"), ("REACTIVATED_ON", "Re-activated on", "d"), ("REACTIVATED_BY", "Re-activated by (HRMS user id)", "t"),
                 ("REACTIVATION_REMARK", "Re-activation remark", "t"), ("DAYS_OUT", "Days out", "i"), ("AMOUNT_AT_RISK", "Salary since", "i")],
     "filters": [{"id": "dt", "label": "Re-activated on", "col": "REACTIVATED_ON", "kind": "date"}, {"id": "x", "label": "Exit", "col": "EXIT_TYPE"},
                 {"id": "sn", "label": "Status now", "col": "CURRENT_STATUS"}],
     "kpis": [("Employees", "count(*)", "i"), ("Active now", "count_if(CURRENT_STATUS = 'ACTIVE')", "i", "CURRENT_STATUS = 'ACTIVE'"),
              ("Blacklisted", "count_if(EXIT_TYPE like 'Blacklisted%')", "i", "EXIT_TYPE like 'Blacklisted%'"),
              ("Salary since", "sum(AMOUNT_AT_RISK)", "i")],
     "breakdown": None, "order": "REACTIVATED_ON desc"},

    {"key": "frd-st-void", "name": "Bill Voided After Payment", "group": "Fraud · Stores",
     "description": "POS bills (last 90 days) voided although cash / UPI / card covering the full amount was tendered, with no "
                    "re-bill the same day at the store for the same amount or customer mobile - customer paid and left, money pocketed.",
     "src": "V_GAP_FRD_ST_VOID", "grain": "Bill", "cols": ("L1", "L2", "L3"), "levels": ["Stores", "Zone", "Region"],
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("BILL_DATE", "Date", "d"), ("BILL_TIME", "Time", "t"),
                 ("TXN_ID", "Bill", "t"), ("TERMINAL", "Till", "t"), ("CASHIER", "Cashier", "t"), ("CUST_MOBILE", "Customer mobile", "t"),
                 ("AMOUNT_AT_RISK", "Bill amount", "i"), ("CASH_TENDERED", "Cash tendered", "i"), ("PAY_MODE", "Paid by", "t")],
     "filters": [{"id": "dt", "label": "Date", "col": "BILL_DATE", "kind": "date"}, {"id": "pm", "label": "Paid by", "col": "PAY_MODE"},
                 {"id": "c", "label": "Cashier", "col": "CASHIER"}],
     "kpis": [("Bills", "count(*)", "i"), ("Stores", "count(distinct STORE)", "i"), ("Amount", "sum(AMOUNT_AT_RISK)", "i"),
              ("Cash", "count_if(PAY_MODE = 'Cash')", "i", "PAY_MODE = 'Cash'")],
     "breakdown": None, "order": "BILL_DATE desc, AMOUNT_AT_RISK desc"},

    {"key": "frd-st-cashref", "name": "Cash Refund on Digital Bill", "group": "Fraud · Stores",
     "description": "Returns (last 90 days) refunded in cash above the cash actually paid on the original bill - the original was "
                    "paid by UPI / card, always the same day. Returns are normally refunded by credit voucher; a same-day 'return' "
                    "refunded in cash on a UPI / card bill is the pattern where the customer left with the goods and the till cash was taken.",
     "src": "V_GAP_FRD_ST_CASHREF", "grain": "Return bill", "cols": ("L1", "L2", "L3"), "levels": ["Stores", "Zone", "Region"],
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("RETURN_DATE", "Return date", "d"), ("RETURN_TXN", "Return bill", "t"),
                 ("CASHIER", "Cashier", "t"), ("CUST_MOBILE", "Customer mobile", "t"), ("ORIG_TXN", "Original bill", "t"),
                 ("ORIG_DATE", "Original date", "d"), ("ORIG_TENDERS", "Original paid by", "t"), ("ORIG_CASH_PAID", "Original cash", "i"),
                 ("CASH_REFUNDED", "Cash refunded", "i"), ("AMOUNT_AT_RISK", "Excess cash out", "i")],
     "filters": [{"id": "dt", "label": "Return date", "col": "RETURN_DATE", "kind": "date"}, {"id": "c", "label": "Cashier", "col": "CASHIER"}],
     "kpis": [("Returns", "count(*)", "i"), ("Stores", "count(distinct STORE)", "i"), ("Excess cash out", "sum(AMOUNT_AT_RISK)", "i"),
              ("Cashiers", "count(distinct CASHIER)", "i")],
     "breakdown": None, "order": "RETURN_DATE desc, AMOUNT_AT_RISK desc"},

    {"key": "frd-st-ret-emp", "name": "Return Credited to Employee Mobile", "group": "Fraud · Stores",
     "description": "Returns (last 90 days) where the credit voucher went to an employee's mobile (HRMS, active or left) while the "
                    "original bill belonged to a different customer - staff returning customers' purchases for themselves. Junk / "
                    "placeholder mobiles left out.",
     "src": "V_GAP_FRD_ST_RET_EMP", "grain": "Return bill", "cols": ("L1", "L2", "L3"), "levels": ["Stores", "Zone", "Region"],
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("RETURN_DATE", "Return date", "d"), ("RETURN_TXN", "Return bill", "t"),
                 ("CASHIER", "Cashier", "t"), ("RETURN_MOBILE", "Credited mobile", "t"), ("EMP_CODE", "Emp code", "t"), ("EMP_NAME", "Employee", "t"),
                 ("EMP_STATUS", "Emp status", "t"), ("EMP_LOC", "Emp location", "t"), ("EMP_AT_STORE", "Emp of this store", "t"),
                 ("ORIG_TXN", "Original bill", "t"), ("ORIG_DATE", "Original date", "d"), ("ORIG_MOBILE", "Original mobile", "t"),
                 ("AMOUNT_AT_RISK", "Return value", "i")],
     "filters": [{"id": "dt", "label": "Return date", "col": "RETURN_DATE", "kind": "date"}, {"id": "es", "label": "Emp status", "col": "EMP_STATUS"},
                 {"id": "own", "label": "Emp of this store", "col": "EMP_AT_STORE"}],
     "kpis": [("Returns", "count(*)", "i"), ("Employees", "count(distinct EMP_CODE)", "i"), ("Return value", "sum(AMOUNT_AT_RISK)", "i"),
              ("Own store", "count_if(EMP_AT_STORE = 'Own store')", "i", "EMP_AT_STORE = 'Own store'"),
              ("Active employees", "count_if(EMP_STATUS = 'ACTIVE')", "i", "EMP_STATUS = 'ACTIVE'")],
     "breakdown": None, "order": "RETURN_DATE desc, AMOUNT_AT_RISK desc"},

    {"key": "frd-st-over-ret", "name": "Returned More Than Sold", "group": "Fraud · Stores",
     "description": "Bill lines (FY26-27) where the quantity returned across all valid return bills is more than the quantity sold "
                    "on that original bill - a second return issued an extra credit voucher for goods never sold.",
     "src": "V_GAP_FRD_ST_OVER_RET", "grain": "Original bill × article", "cols": ("L1", "L2", "L3"), "levels": ["Stores", "Zone", "Region"],
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("ORIG_TXN", "Original bill", "t"), ("ORIG_DATE", "Sold on", "d"),
                 ("ARTICLE", "Article", "t"), ("SOLD_QTY", "Sold", "i"), ("RETURNED_QTY", "Returned", "i"), ("SOLD_VALUE", "Sold value", "i"),
                 ("REFUNDED_VALUE", "Refunded", "i"), ("AMOUNT_AT_RISK", "Excess refund", "i"), ("RETURN_TXNS", "Return bills", "t"),
                 ("CASHIERS", "Cashiers", "t"), ("LAST_RETURN_DATE", "Last return", "d")],
     "filters": [{"id": "dt", "label": "Last return", "col": "LAST_RETURN_DATE", "kind": "date"}],
     "kpis": [("Bill lines", "count(*)", "i"), ("Stores", "count(distinct STORE)", "i"), ("Excess refund", "sum(AMOUNT_AT_RISK)", "i")],
     "breakdown": None, "order": "LAST_RETURN_DATE desc, AMOUNT_AT_RISK desc"},

    {"key": "frd-st-cv-over", "name": "Credit Voucher Redeemed Above Value", "group": "Fraud · Stores",
     "description": "Credit vouchers redeemed in FY26-27 for more than they were issued for: the same CV tendered twice on one bill, or "
                    "used in full on two bills. Voided bills are left out on both sides. Amount = redeemed minus issued.",
     "src": "V_GAP_FRD_ST_CV_OVER", "grain": "Credit voucher", "cols": ("L1", "L2", "L3"), "levels": ["Stores", "Zone", "Region"],
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("CV_NO", "Credit voucher", "t"), ("ISSUE_TXN", "Issued on bill", "t"),
                 ("ISSUE_STORE", "Issued at", "t"), ("ISSUE_DATE", "Issued", "d"), ("ISSUED_VALUE", "Issued value", "i"),
                 ("REDEEMED_VALUE", "Redeemed", "i"), ("AMOUNT_AT_RISK", "Excess redeemed", "i"), ("REDEMPTIONS", "Times used", "i"),
                 ("REDEEM_BILLS", "Redeemed on bills", "t"), ("LAST_REDEEMED", "Last used", "d"), ("CASHIERS", "Cashiers", "t"),
                 ("CUST_MOBILES", "Customer mobile", "t"), ("PATTERN", "Pattern", "t")],
     "filters": [{"id": "dt", "label": "Last used", "col": "LAST_REDEEMED", "kind": "date"}, {"id": "pt", "label": "Pattern", "col": "PATTERN"},
                 {"id": "c", "label": "Cashier", "col": "CASHIERS"}],
     "kpis": [("Vouchers", "count(*)", "i"), ("Stores", "count(distinct STORE)", "i"), ("Excess redeemed", "sum(AMOUNT_AT_RISK)", "i"),
              ("Tendered twice on one bill", "count_if(PATTERN = 'Same bill, tendered twice')", "i", "PATTERN = 'Same bill, tendered twice'")],
     "breakdown": None, "order": "LAST_REDEEMED desc, AMOUNT_AT_RISK desc"},

    {"key": "frd-st-ret-nobill", "name": "Return Against a Bill Not in POS", "group": "Fraud · Stores",
     "description": "Returns (FY26-27) refunded against an original bill number that does not exist in POS, although the number falls "
                    "inside that till's own bill range - the sale was never completed (suspended / cancelled), so the refund has no sale behind it.",
     "src": "V_GAP_FRD_ST_RET_NO_BILL", "grain": "Return bill", "cols": ("L1", "L2", "L3"), "levels": ["Stores", "Zone", "Region"],
     "store": "STORE", "store_nm": "STORE_NAME", "fresh": "max(BUILT_AT)", "gap": None,
     "columns": [("STORE", "Store", "t"), ("STORE_NAME", "Store name", "t"), ("RETURN_DATE", "Return date", "d"), ("RETURN_TXN", "Return bill", "t"),
                 ("TERMINAL", "Till", "t"), ("CASHIER", "Cashier", "t"), ("CUST_MOBILE", "Customer mobile", "t"), ("ORIG_BILL_REF", "Original bill (missing)", "t"),
                 ("ARTICLES", "Articles", "i"), ("QTY", "Qty", "i"), ("AMOUNT_AT_RISK", "Refund value", "i"), ("CASH_REFUNDED", "Cash refunded", "i"),
                 ("CV_ISSUED", "CV issued", "i"), ("REFUND_MODE", "Refund mode", "t")],
     "filters": [{"id": "dt", "label": "Return date", "col": "RETURN_DATE", "kind": "date"}, {"id": "rm", "label": "Refund mode", "col": "REFUND_MODE"},
                 {"id": "c", "label": "Cashier", "col": "CASHIER"}],
     "kpis": [("Returns", "count(*)", "i"), ("Stores", "count(distinct STORE)", "i"), ("Refund value", "sum(AMOUNT_AT_RISK)", "i"),
              ("Cash refunds", "count_if(REFUND_MODE = 'Cash')", "i", "REFUND_MODE = 'Cash'")],
     "breakdown": None, "order": "RETURN_DATE desc, AMOUNT_AT_RISK desc"},

    {"key": "frd-scm-no-exit", "name": "Gate Entry Without Gate Exit", "group": "Fraud · SCM",
     "description": "HUs gate-entered at the receiving site with no gate pass / gate exit at the sender - goods left the sender gate "
                    "without an exit record. Live snapshot: an HU drops out once its GRC is done.",
     "src": "V_GAP_FRD_SCM_NO_EXIT", "grain": "HU", "cols": ("L1", "L2", "L3"), "levels": ["SCM", "Sender type", "Sending site"],
     "store": ("SENDING_PLANT", "RECEIVING_PLANT"), "store_nm": ("SENDING_PLANT_NAME", "RECEIVING_PLANT_NAME"),
     "fresh": "max(LAST_REFRESHED)", "gap": None,
     "columns": [("SENDING_PLANT", "From", "t"), ("SENDING_PLANT_NAME", "From name", "t"), ("RECEIVING_PLANT", "To", "t"),
                 ("RECEIVING_PLANT_NAME", "To name", "t"), ("HU", "HU", "t"), ("DELIVERY", "Delivery", "t"), ("STO", "STO", "t"),
                 ("INV_NO", "Invoice", "t"), ("GATE_ENTRY_NO", "Gate entry", "t"), ("GATE_ENTRY_DATE", "Entered on", "t"),
                 ("VEHICLE_NO", "Vehicle", "t"), ("TRANSPORTER", "Transporter", "t"), ("QTY", "Qty", "i"), ("AMOUNT_AT_RISK", "Value", "i")],
     "filters": [{"id": "to", "label": "To", "col": "RECEIVING_PLANT"}],
     "kpis": [("HUs", "count(*)", "i"), ("Value", "sum(AMOUNT_AT_RISK)", "i"), ("Senders", "count(distinct SENDING_PLANT)", "i")],
     "breakdown": None, "order": "AMOUNT_AT_RISK desc"},
]
# 24-Dec-2026 (user): Fraud Detection is its own library (/fraud, sidebar next to Gap Reports), no longer on /gap.
# Every frd-* tab belongs to it and is visible only to FRAUD_USERS (more people to be added later by the user).
# 24-Dec-2026 (user): a fraud degree on every row - High / Medium / Low / Data issue - with a one-line reason, so data
# problems (e.g. a mis-aligned HRMS bank upload) show apart from real cases. The rules live in the Snowflake views
# PULSE.V_GAP_FRD_* (FRAUD_DEGREE, DEGREE_RANK 1-4, DEGREE_WHY); rows sort High first, tiles count each degree.
FRAUD_DEGREES = ("High", "Medium", "Low", "Data issue")
for _t in TABS:
    if _t["key"].startswith("frd-"):
        _t["lib"] = "fraud"
        _t["restrict"] = "fraud"
        _t["columns"] = [("FRAUD_DEGREE", "Degree", "g"), ("DEGREE_WHY", "Why this degree", "t")] + list(_t["columns"])
        _t["filters"] = [{"id": "deg", "label": "Degree", "col": "FRAUD_DEGREE"}] + list(_t["filters"])
        _t["kpis"] = list(_t["kpis"]) + [(g, "count_if(FRAUD_DEGREE = '%s')" % g, "i", "FRAUD_DEGREE = '%s'" % g) for g in FRAUD_DEGREES]
        _t["order"] = "DEGREE_RANK, " + _t["order"]
BY_KEY = {t["key"]: t for t in TABS}

# ----------------------------------------------------------------- row actions
# What identifies one row of each tab, beyond its three hierarchy columns (checked unique on the 27-Oct-2026 data,
# except a few rows the source itself repeats in fixture / srm-fabric / vnd-pr: a status then covers both copies).
# A tab missing here has no actions. Period / plant are left out on purpose: a vendor x category status holds across them.
IDENT = {
    "mdm-rsg": ("VAR_ARTICLE",), "mdm-markdown": ("CRITERIA", "PO_NO", "VAR_ART"), "mdm-po-vendor": ("PO_NO", "GEN_ART"),
    "gondola": ("STORE_CODE",), "fixture": ("ST_CD", "FLR"), "ars": ("STORE_CODE",), "sale": ("STORE_CODE",),
    "mrst": ("CHECK_NO", "LEVEL", "ST_CD", "GEN_ART", "CLR"), "fill-rate": ("ST_CD",),
    "alc-checks": ("REPORT_CODE", "LEVEL", "ST_CD", "RDC", "GEN_ART", "CLR"), "ist": ("FROM_ST_CD", "TO_ST_CD"),
    "otb-negative": ("MONTH_LABEL", "HORIZON"), "otb-closure": ("MONTH_LABEL", "HORIZON"), "grc-ach": ("M0_LABEL",),
    "tna-overdue": ("PO_NUMBER", "GEN_ART"), "tna-status-age": ("PO_NUMBER", "GEN_ART"), "tna-routing": ("PO_NUMBER", "GEN_ART"),
    "srm-ppt": ("PPT_NUMBER",), "srm-fabric": ("PPT_NO",), "srm-asn-ready": ("PO_NUMBER",),
    "vnd-top": ("VND",), "vnd-depend": ("VND",), "vnd-capacity": ("VND",), "vnd-delivery": ("VND",), "vnd-pattern": ("VND",),
    "vnd-pr": ("MONTH_LABEL", "VND_NM"),
    "dc-asn-ge": ("RDC", "PO_NO", "ARTICLE"), "dc-handover": ("RDC", "PO_NO", "ARTICLE"), "dc-intransit": ("RDC", "PO_NO", "ARTICLE"),
    "dc-ge-grc": ("GATE_ENTRY_NO", "ARTICLE"), "po-ext": ("PO_NUMBER", "PO_LINE_NO"),
    "loy-emp": ("TRANSACTIONID",), "loy-leak": ("RECEIPTID", "LEAK_TYPE"), "loy-sameday": ("MOB_KEY", "BILL_DATE"),
    "loy-shared": ("MOB_KEY",), "loy-multi": ("MOB_KEY",), "loy-cancel": ("RETURN_RECEIPT", "CARD_TIER"), "loy-otp": ("RECEIPTID",),
    "frd-fin-dup-inv": ("BUKRS", "GJAHR", "DUP_DOC"), "frd-fin-cash": ("STORE", "BIZ_DATE"), "frd-fin-vendor-emp": ("VENDOR_CODE",),
    "frd-pur-inv-no-gr": ("PO_NO", "PO_ITEM", "GR_DOC", "GR_ITEM", "GR_YEAR"), "frd-pur-deldate": ("PO_NO", "CHANGED_BY"),
    "frd-pur-sod": ("PO_NO",), "frd-hr-after-exit": ("E_CODE", "SALARY_MONTH"), "frd-hr-ghost": ("E_CODE", "SALARY_MONTH"),
    "frd-hr-wrong-ac": ("PAY_ID",), "frd-hr-double": ("PAY_ID",), "frd-st-void": ("STORE", "TXN_ID"),
    "frd-st-cashref": ("STORE", "RETURN_TXN"), "frd-st-ret-emp": ("STORE", "RETURN_TXN"), "frd-st-over-ret": ("ORIG_TXN", "ARTICLE"),
    "frd-scm-no-exit": ("HU",),
    "frd-fin-same-period": ("BUKRS", "GJAHR", "DUP_DOC"), "frd-pur-po-after-doc": ("PO_NO", "DOC_NO"),
    "frd-hr-shared-ac": ("E_CODE",), "frd-hr-reactivated": ("E_CODE", "PREV_E_CODE"),
    "frd-st-cv-over": ("CV_NO",), "frd-st-ret-nobill": ("STORE", "RETURN_TXN"),
}
STATUSES = [("open", "Open"), ("review", "To be reviewed"), ("progress", "In progress"), ("resolved", "Resolved"),
            ("ignored", "Ignore")]
STATUS_LABEL = dict(STATUSES)
HIDDEN = ("resolved", "ignored")    # left out of the default view (st=active)
ST_VIEWS = ("active", "all") + tuple(STATUS_LABEL)
REOPEN_DAYS = 7
ACT_MAX = 500                       # rows one action may mark
REMARK_MAX = 500
_RK_RE = re.compile(r"^[0-9a-f]{32}$")
IST = ZoneInfo("Asia/Kolkata")


def _rk(t: dict) -> str:
    """SQL for the row key: md5 of the hierarchy and identity columns (blank = '~')."""
    return "md5(concat_ws('|', %s))" % ", ".join("coalesce(to_varchar(%s), '~')" % c
                                                 for c in list(t["cols"]) + list(IDENT[t["key"]]))


def _effective(a: dict) -> dict:
    """A stored action as the page sees it: Resolved more than REOPEN_DAYS ago counts as Open again (reopened)."""
    st, reopened = a["status"], a["reopened"]
    if st == "resolved" and a["updated_at"] < datetime.now(timezone.utc) - timedelta(days=REOPEN_DAYS):
        st, reopened = "open", True
    return {"status": st, "label": STATUS_LABEL[st], "remark": a["remark"], "reopened": reopened, "by": a["updated_by"],
            "by_name": a["updated_by_name"], "at": a["updated_at"].astimezone(IST).isoformat(),
            "stale_resolved": st != a["status"]}


def _actions(key: str, div: str) -> dict:
    """{row_key: effective action} for one tab and division (every run is inside one division)."""
    if key not in IDENT:
        return {}
    with db.tx() as cur:
        rows = db.rows(cur, "select row_key, status, remark, reopened, updated_by, updated_by_name, updated_at"
                            " from ops.gap_action where tab = %s and div = %s", (key, div))
    return {r["row_key"]: _effective(r) for r in rows}


def _stfilter(t: dict, st: str, acts: dict, binds: dict) -> tuple[list[str], list]:
    """The action-status view as SQL on the row key: active (default) hides Resolved and Ignored rows; all shows every
    row; a status shows rows with that status (open = rows nobody marked, or marked Open). The keys go in as ONE
    bound JSON array, so a long list stays one bind."""
    if st not in ST_VIEWS:
        raise HTTPException(422, "Unknown action status.")
    if t["key"] not in IDENT or st == "all":
        return [], [st]
    if st == "active":
        keys, keep = [k for k, a in acts.items() if a["status"] in HIDDEN], False
    elif st == "open":
        keys, keep = [k for k, a in acts.items() if a["status"] != "open"], False
    else:
        keys, keep = [k for k, a in acts.items() if a["status"] == st], True
    keys.sort()
    if not keys:
        return (["1=0"] if keep else []), [st]
    binds["st_keys"] = json.dumps(keys)
    cond = "array_contains(%s::variant, parse_json(%%(st_keys)s))" % _rk(t)
    # 08-Dec-2026 security: sha1 here is only a cache-key fingerprint (usedforsecurity=False, for scanners).
    return [cond if keep else "not " + cond], [st, hashlib.sha1(binds["st_keys"].encode(), usedforsecurity=False).hexdigest()[:16]]


def _reopen(key: str, rks: list[str]):
    """Write the automatic reopen of Resolved rows that are still gaps (shown by a run) to the table and the log."""
    if not rks:
        return
    with db.tx() as cur:
        cur.execute("update ops.gap_action set status = 'open', reopened = true, updated_by = 'system',"
                    " updated_by_name = 'Reopened: still a gap %d days after Resolved', updated_at = now()"
                    " where tab = %%s and row_key = any(%%s) and status = 'resolved'"
                    " and updated_at < now() - interval '%d days' returning row_key" % (REOPEN_DAYS, REOPEN_DAYS), (key, rks))
        done = [r["row_key"] for r in cur.fetchall()]
        for rk in done:
            cur.execute("insert into ops.gap_action_log (tab, row_key, status, prev_status, remark, by_code, by_name)"
                        " values (%s,%s,'open','resolved',%s,'system','V2Pulse')",
                        (key, rk, "Still a gap %d days after it was marked Resolved" % REOPEN_DAYS))


def _sel(c: tuple) -> str:
    """Select-list entry for a column: plain name, or 'expression NAME' for a computed column (4th element)."""
    return "%s %s" % (c[3], c[0]) if len(c) > 3 else c[0]


# Restricted tabs ("restrict" in the TABS entry). "hr_audit" = salary / bank / payroll data: only HR and Audit see the
# tab (not even in the catalog). HR = Pulse role HR or an HR-function HRMS department; Audit = role AUDITOR or an audit
# HRMS department (Loss Prevention is the Audit team). Other gap.view holders (incl. company-scope and admin users) get 404 on these tabs.
HR_AUDIT_ROLES = {"HR", "AUDITOR"}
HR_AUDIT_DEPTS = {"HR", "HUMAN RESOURCE", "HR & TRAINING", "PAYROLL", "INTERNAL AUDIT", "AUDIT", "LOSS PREVENTION"}  # L&P = Audit (user 24-Nov)
HR_AUDIT_USERS = {"V60755"}  # report owner (CIO) - must see what HR/L&P see (user 25-Nov)
FRAUD_USERS = {"V60755"}  # Fraud Detection library: only this employee code (user 24-Dec: "Keep fraud detection access only with V60755, remove from all others")


def _emp(ctx: Ctx) -> str:
    return str(getattr(ctx, "emp_code", "") or (ctx.user or {}).get("emp_code") or "").strip().upper()


def fraud_allowed(ctx: Ctx | None) -> bool:
    """Fraud Detection library (/fraud): named employee codes only."""
    return ctx is not None and _emp(ctx) in FRAUD_USERS


def _allowed(t: dict, ctx: Ctx | None) -> bool:
    r = t.get("restrict")
    if not r:
        return True
    if ctx is None:
        return False
    if r == "fraud":
        return fraud_allowed(ctx)
    if r == "hr_audit":
        dept = str((ctx.user or {}).get("hr_department") or "").strip().upper()
        emp = str(getattr(ctx, "emp_code", "") or (ctx.user or {}).get("emp_code") or "").strip().upper()
        return bool(HR_AUDIT_ROLES.intersection(ctx.roles)) or dept in HR_AUDIT_DEPTS or emp in HR_AUDIT_USERS
    return False


def _tab(key: str, ctx: Ctx | None = None) -> dict:
    t = BY_KEY.get(key)
    if not t or not _allowed(t, ctx):
        raise HTTPException(404, "No such gap report.")
    return t


def _run(code: str, sql: str, binds: dict, key: list, ctx: Ctx, max_rows: int) -> tuple[list[dict], str | None]:
    # The gateway caches by key, not by SQL text: a fingerprint of the SQL makes a changed query (new deploy) skip
    # results cached by the old one.
    # 08-Dec-2026 security: sha1 here is only a cache-key fingerprint (usedforsecurity=False, for scanners).
    key = list(key) + [hashlib.sha1(sql.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]]
    try:
        res = gateway.run_sql("gap:" + code, sql, binds, key, ctx.user_id, cache_seconds=CACHE_SECONDS,
                              max_rows=max_rows, bucket="bi", limit=RATE_PER_HOUR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e)) from e
    names = [str(c).upper() for c in res["columns"]]   # the gateway may return column names in lower case
    return [dict(zip(names, r)) for r in res["rows"]], res.get("as_of")


def _base(t: dict, ctx: Ctx, binds: dict) -> tuple[list[str], list]:
    """Conditions every query of the tab carries: the caller's stores (store tabs) and the latest snapshot.
    `store` is one store column, or a tuple of them (a row is in scope when ANY is one of the caller's stores, e.g. the
    donor or the receiver of a transfer). `store_null_ok`: rows without a store (company / RDC level) stay visible."""
    where, key = [], []
    if t.get("store"):
        cols = t["store"] if isinstance(t["store"], tuple) else (t["store"],)
        if ctx.scope.all:
            key.append("ALL")
        else:
            sites = sorted(ctx.scope.sites or [])
            names = []
            for i, s in enumerate(sites):
                binds["site%d" % i] = s
                names.append("%%(site%d)s" % i)
            conds = ["%s in (%s)" % (c, ", ".join(names)) for c in cols] if names else []
            if t.get("store_null_ok"):
                conds.append(" and ".join("%s is null" % c for c in cols))
            where.append("(%s)" % " or ".join(conds) if conds else "1=0")
            key.append(sites or "NONE")
    if t.get("latest"):
        where.append("%s = (select max(%s) from %s%s)" % (t["latest"], t["latest"], DB, t["src"]))
    return where, key


def _wide(sub: str, mc: str) -> list[int]:
    """Which hierarchy levels a run spans more than one value of: 1 = sub-division, 2 = major category."""
    return ([1, 2] if mc == ALL else [1]) if sub == ALL else [2] if mc == ALL else []


def _filters(t: dict, request: Request, div: str, sub: str, mc: str, gaps: bool, binds: dict) -> tuple[list[str], list]:
    """The three mandatory hierarchy filters, 'gaps only', and the tab's optional filters from the query string.
    Sub-division and major category accept ALL ('*'); one major category may be picked under all sub-divisions.
    store: one store (store-level tabs), from the Store filter in the bar."""
    if not (div and div != ALL and sub and mc):
        raise HTTPException(422, "Choose a division, then a sub-division and a major category (or All).")
    c_div, c_sub, c_mc = t["cols"]
    binds["div"] = div
    where = ["%s = %%(div)s" % c_div]
    if sub != ALL:
        binds["sub"] = sub
        where.append("%s = %%(sub)s" % c_sub)
    if mc != ALL:
        binds["mc"] = mc
        where.append("%s = %%(mc)s" % c_mc)
    key = [div, sub, mc, bool(gaps and t["gap"])]
    if gaps and t["gap"]:
        where.append(t["gap"])
    store = request.query_params.get("store")
    if store and t.get("store"):
        binds["store"] = store
        cols = t["store"] if isinstance(t["store"], tuple) else (t["store"],)
        where.append("(%s)" % " or ".join("%s = %%(store)s" % c for c in cols))
        key.append(["store", store])
    for f in t["filters"]:
        v = request.query_params.get("f_" + f["id"])
        if not v and f.get("required"):
            v = f["default"]     # e.g. stacked periods: 'All' would add overlapping periods up
        if not v:
            continue
        if f.get("kind") == "date":
            ends = v.split(",")
            if len(ends) != 2 or not all(re.fullmatch(r"(\d{4}-\d{2}-\d{2})?", e) for e in ends) or not any(ends):
                raise HTTPException(422, "Check the %s range." % f["label"])
            for e, op, nm in ((ends[0], ">=", "from"), (ends[1], "<=", "to")):
                if e:
                    binds["f_%s_%s" % (f["id"], nm)] = e
                    where.append("%s %s %%(f_%s_%s)s::date" % (f["col"], op, f["id"], nm))
        elif "col" in f:
            binds["f_" + f["id"]] = v
            where.append("%s = %%(f_%s)s" % (f["col"], f["id"]))
        else:
            cond = dict(f["choices"]).get(v)
            if cond is None:
                raise HTTPException(422, "Unknown choice for %s." % f["label"])
            where.append(cond)
        key.append([f["id"], v])
    return where, key


def _tile(t: dict, request) -> tuple[list[str], list]:
    """The headline tile the rows are filtered to (query parameter k = its index), when that tile has a condition."""
    k = request.query_params.get("k")
    if not k:
        return [], []
    if not k.isdigit() or int(k) >= len(t["kpis"]) or len(t["kpis"][int(k)]) < 4:
        raise HTTPException(422, "Unknown tile.")
    return ["(%s)" % t["kpis"][int(k)][3]], [["k", int(k)]]


_NUM_OPS = {"eq": "=", "gt": ">", "ge": ">=", "lt": "<", "le": "<="}


def _colmap(t: dict) -> dict:
    """Columns the table filters may use: key -> (SQL expression, type), the three hierarchy levels included."""
    m = {c: (c, "t") for c in t["cols"]}
    for c in t["columns"]:
        m[c[0]] = (c[3] if len(c) > 3 else c[0], c[2])
    return m


def _colfilters(t: dict, request, binds: dict) -> tuple[list[str], list]:
    """Table column filters from the query string, one per column:
         c_<COLUMN>=in:<JSON list>          text: any of these values ('(blank)' = empty)
         c_<COLUMN>=<op>:<value>            number or date: op = eq gt ge lt le
         c_<COLUMN>=bt:<from>,<to>          number or date: between, both ends included
    A ratio column (type p) is filtered in the percentage the page shows. Values are always bound, never pasted."""
    cmap = _colmap(t)
    where, key = [], []
    for n, (name, raw) in enumerate(sorted((k, v) for k, v in request.query_params.items() if k.startswith("c_"))):
        col = name[2:]
        if col not in cmap:
            raise HTTPException(422, "Unknown column filter: %s." % col)
        expr, ty = cmap[col]
        op, _, val = raw.partition(":")
        bad = HTTPException(422, "Check the filter on %s." % col)
        if op == "in":
            try:
                vals = json.loads(val)
            except ValueError:
                raise bad
            if not isinstance(vals, list) or not vals or len(vals) > CF_MAX_VALUES:
                raise bad
            names, blank = [], False
            for i, v in enumerate(vals):
                if v == "(blank)":
                    blank = True
                    continue
                b = "cf%d_%d" % (n, i)
                binds[b] = str(v)
                names.append("%%(%s)s" % b)
            parts = ((["to_varchar(%s) in (%s)" % (expr, ", ".join(names))] if names else [])
                     + (["%s is null" % expr] if blank else []))
            where.append("(%s)" % " or ".join(parts))
        elif op in _NUM_OPS or op == "bt":
            vals = [v.strip() for v in val.split(",")]
            if len(vals) != (2 if op == "bt" else 1):
                raise bad
            names = []
            for i, v in enumerate(vals):
                b = "cf%d_%d" % (n, i)
                if ty == "d":
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                        raise bad
                    binds[b] = v
                    names.append("%%(%s)s::date" % b)
                else:
                    try:
                        f = float(v)
                    except ValueError:
                        raise bad
                    binds[b] = f / 100 if ty == "p" else f
                    names.append("%%(%s)s" % b)
            where.append("%s between %s and %s" % (expr, names[0], names[1]) if op == "bt"
                         else "%s %s %s" % (expr, _NUM_OPS[op], names[0]))
        else:
            raise bad
        key.append([col, raw])
    return where, key


@router.get("/catalog")
def catalog(lib: str = "", ctx: Ctx = Depends(VIEW)):
    # lib = "" -> Gap Reports page (/gap); lib = "fraud" -> Fraud Detection page (/fraud).
    lib = (lib or "").strip().lower()
    tabs = [{"key": t["key"], "name": t["name"], "group": t["group"], "description": t["description"], "grain": t["grain"],
             "source": DB + t["src"], "store_level": bool(t.get("store")), "has_gap_filter": bool(t["gap"]),
             "levels": list(t.get("levels", HIER_LABELS)),
             "columns": [{"key": c[0], "label": c[1], "type": c[2]} for c in t["columns"]],
             "filters": [{"id": f["id"], "label": f["label"], "choices": [c for c, _ in f.get("choices", [])] or None,
                          "default": f.get("default"), "required": bool(f.get("required")),
                          "kind": f.get("kind"), "search": bool(f.get("search"))}
                         for f in t["filters"]],
             "kpis": [{"label": k[0], "type": k[2], "link": len(k) > 3} for k in t["kpis"]],
             "actions": t["key"] in IDENT} for t in TABS if _allowed(t, ctx) and t.get("lib", "") == lib]
    return {"data": tabs, "user": {"name": ctx.display_name, "scope": ctx.scope_label, "can_act": ctx.can("gap.action")},
            "statuses": [{"key": k, "label": l} for k, l in STATUSES], "reopen_days": REOPEN_DAYS}


@router.get("/{key}/hierarchy")
def hierarchy(key: str, gaps: bool = True, ctx: Ctx = Depends(VIEW)):
    """Division > sub-division > major category values present in the tab's data (within scope), with row counts."""
    t = _tab(key, ctx)
    binds: dict = {}
    where, skey = _base(t, ctx, binds)
    if gaps and t["gap"]:
        where.append(t["gap"])
    c_div, c_sub, c_mc = t["cols"]
    sql = ("select %s H_DIV, %s H_SUB, %s H_MC, count(*) N, %s FRESH from %s%s where %s and %s is not null and %s is not null"
           " and %s is not null group by 1, 2, 3 order by 1, 2, 3"
           % (c_div, c_sub, c_mc, t["fresh"], DB, t["src"], " and ".join(where or ["1=1"]), c_div, c_sub, c_mc))
    rows, _ = _run(key + ":h", sql, binds, ["h", skey, bool(gaps and t["gap"])], ctx, 20000)
    fresh = max((str(r["FRESH"]) for r in rows if r.get("FRESH") is not None), default=None)
    note = None
    if t.get("asof_note"):
        nb: dict = {}
        nw, _ = _base(t, ctx, nb)
        nr, _ = _run(key + ":note", "select %s V from %s%s where %s" % (t["asof_note"][1], DB, t["src"], " and ".join(nw or ["1=1"])),
                     nb, ["note", skey], ctx, 1)
        if nr and nr[0].get("V") is not None:
            note = {"label": t["asof_note"][0], "value": str(nr[0]["V"])}
    stores = []
    if t.get("store"):
        cols = t["store"] if isinstance(t["store"], tuple) else (t["store"],)
        nms = t.get("store_nm") or ()
        nms = nms if isinstance(nms, tuple) else (nms,)
        parts = ["select to_varchar(%s) C, %s M from %s%s where %s and %s is not null"
                 % (c, nms[i] if i < len(nms) else "null", DB, t["src"], " and ".join(where or ["1=1"]), c)
                 for i, c in enumerate(cols)]
        sr, _ = _run(key + ":st", "select C, max(M) M, count(*) N from (%s) group by 1 order by 1" % " union all ".join(parts),
                     binds, ["st", skey, bool(gaps and t["gap"])], ctx, 5000)
        stores = [{"code": r["C"], "name": r["M"], "n": r["N"]} for r in sr]
    return {"data": [{"div": r["H_DIV"], "sub": r["H_SUB"], "mc": r["H_MC"], "n": r["N"]} for r in rows],
            "as_of": fresh, "as_of_note": note, "stores": stores}


@router.get("/{key}/run")
def run(key: str, request: Request, div: str = "", sub: str = "", mc: str = "", gaps: bool = True, st: str = "active",
        ctx: Ctx = Depends(VIEW)):
    t = _tab(key, ctx)
    binds: dict = {}
    base, skey = _base(t, ctx, binds)
    hw, hkey = _filters(t, request, div, sub, mc, gaps, binds)
    cw, ckey = _colfilters(t, request, binds)
    kw, kkey = _tile(t, request)
    acts = _actions(key, div)
    sw, stkey = _stfilter(t, st, acts, binds)
    where = " and ".join(base + hw + cw + sw + kw)
    ck = [skey, hkey, ckey, stkey, kkey]
    src = DB + t["src"]
    has_act = key in IDENT
    # A run over several categories gets the hierarchy level(s) it spans as leading columns. With SIDE_CHART on, the
    # breakdown chart counts by the highest of them (sub-division for 'all sub-divisions', else major category).
    wide = _wide(sub, mc)
    columns = [(t["cols"][i], t.get("levels", HIER_LABELS)[i], "t") for i in wide] + list(t["columns"])
    breakdown = None if not (SIDE_CHART and t["breakdown"]) else t["cols"][wide[0]] if wide else t["breakdown"]
    cols = ", ".join(_sel(c) for c in columns) + (", %s RK__" % _rk(t) if has_act else "")
    rows, cached = _run(key + ":rows", "select %s from %s where %s order by %s limit %d"
                        % (cols, src, where, t["order"], ROW_CAP + 1), binds, ["rows"] + ck, ctx, ROW_CAP + 1)
    # The tiles: under every filter but the tile picked (so they still show the whole picture); TOTAL = the rows shown.
    aggs = ", ".join("%s K%d" % (k[1], i) for i, k in enumerate(t["kpis"]))
    tot, _ = _run(key + ":kpi", "select count(*) TOTAL, %s, %s FRESH from %s where %s"
                  % (aggs, t["fresh"], src, " and ".join(base + hw + cw + sw)), binds, ["kpi"] + ck[:4], ctx, 1)
    tot = tot[0] if tot else {}
    if kw:
        nk, _ = _run(key + ":kn", "select count(*) N from %s where %s" % (src, where), binds, ["kn"] + ck, ctx, 1)
        tot["TOTAL"] = nk[0]["N"] if nk else 0
    bd = []
    if breakdown:
        bd, _ = _run(key + ":bd", "select coalesce(to_varchar(%s), '(blank)') K, count(*) N from %s where %s group by 1"
                     " order by 2 desc limit 12" % (breakdown, src, where), binds, ["bd"] + ck, ctx, 12)
    # Values for the column filters, from the rows the mandatory filters (and 'gaps only') select.
    fb: dict = {}
    fbase, _ = _base(t, ctx, fb)
    store = request.query_params.get("store")
    fh, _ = _filters(t, _Query({"store": store} if store else {}), div, sub, mc, gaps, fb)
    parts = ["select '%s' F, to_varchar(%s) V, %s L, count(*) N from %s where %s group by 2" % (
             f["id"], f["col"], "max(%s)" % f["label_col"] if f.get("label_col") else "null", src, " and ".join(fbase + fh))
             for f in t["filters"] if "col" in f and not f.get("kind")]
    fvals: dict = {}
    if parts:
        fv, _ = _run(key + ":fv", " union all ".join(parts) + " order by 1, 2", fb, ["fv", skey, div, sub, mc, gaps, store], ctx, 2000)
        for r in fv:
            if r["V"] is not None:
                fvals.setdefault(r["F"], []).append({"value": r["V"], "label": r["L"], "n": r["N"]})
    total = int(tot.get("TOTAL") or 0)
    rows = rows[:ROW_CAP]
    keys = [r.get("RK__") for r in rows] if has_act else None
    status = None
    if has_act:
        _reopen(key, [k for k in keys if k in acts and acts[k]["stale_resolved"]])
        status = _status_counts(t, key, acts, base + hw + cw + kw, binds, ck, ctx, st, total)
    return {"data": {
        "columns": [{"key": c[0], "label": c[1], "type": c[2]} for c in columns],
        "rows": [[r.get(c[0]) for c in columns] for r in rows],
        "keys": keys, "actions": {k: acts[k] for k in (keys or []) if k in acts}, "status": status, "st": st,
        "total": total, "truncated": total > ROW_CAP,
        "kpis": [{"label": k[0], "type": k[2], "link": len(k) > 3, "value": tot.get("K%d" % i)} for i, k in enumerate(t["kpis"])],
        "breakdown": {"label": dict((c[0], c[1]) for c in columns).get(breakdown, breakdown),
                      "rows": [{"key": r["K"], "n": r["N"]} for r in bd]} if breakdown else None,
        "filter_values": fvals,
        "as_of": str(tot.get("FRESH")) if tot.get("FRESH") is not None else None, "cached_at": cached,
    }}


def _status_counts(t: dict, key: str, acts: dict, where: list, binds: dict, ck: list, ctx: Ctx, st: str,
                   total: int) -> list[dict]:
    """Rows per action status under the run's filters (status view aside). Marked rows are counted in Snowflake (only
    the marked keys still in the data count); Open = the rest, known whenever the view includes the open rows."""
    counts = {k: 0 for k, _ in STATUSES}
    marked = sorted(k for k, a in acts.items() if a["status"] != "open")
    if marked:
        b = dict(binds)
        b["sc_keys"] = json.dumps(marked)
        rk = _rk(t)
        # 08-Dec-2026 security: the sha1 below is only a cache-key fingerprint (usedforsecurity=False, for scanners).
        rows, _ = _run(key + ":sc", "select %s K, count(*) N from %s%s where %s and array_contains(%s::variant,"
                       " parse_json(%%(sc_keys)s)) group by 1" % (rk, DB, t["src"], " and ".join(where), rk),
                       b, ["sc"] + ck[:3] + [hashlib.sha1(b["sc_keys"].encode(), usedforsecurity=False).hexdigest()[:16]], ctx, len(marked))
        for r in rows:
            if r["K"] in acts:
                counts[acts[r["K"]]["status"]] += int(r["N"])
    others = sum(n for k, n in counts.items() if k != "open")
    counts["open"] = (total - others if st == "all" else total - counts["review"] - counts["progress"] if st == "active"
                      else total if st == "open" else None)
    return [{"key": k, "label": l, "n": counts[k], "hidden": k in HIDDEN} for k, l in STATUSES]


class _Query:
    """Stands in for the request with a chosen set of query parameters (e.g. none, or all but one column filter)."""
    def __init__(self, params: dict):
        self.query_params = params


@router.get("/{key}/values")
def values(key: str, col: str, request: Request, div: str = "", sub: str = "", mc: str = "", gaps: bool = True,
           st: str = "active", ctx: Ctx = Depends(VIEW)):
    """Values of one table column, with row counts, for its filter list: under every other filter but its own."""
    t = _tab(key, ctx)
    cmap = _colmap(t)
    if col not in cmap:
        raise HTTPException(422, "Unknown column.")
    binds: dict = {}
    base, skey = _base(t, ctx, binds)
    hw, hkey = _filters(t, request, div, sub, mc, gaps, binds)
    others = {k: v for k, v in request.query_params.items() if k != "c_" + col}
    cw, ckey = _colfilters(t, _Query(others), binds)
    kw, kkey = _tile(t, request)
    sw, stkey = _stfilter(t, st, _actions(key, div), binds)
    rows, _ = _run(key + ":vals", "select coalesce(to_varchar(%s), '(blank)') V, count(*) N from %s%s where %s"
                   " group by 1 order by 2 desc, 1 limit %d" % (cmap[col][0], DB, t["src"], " and ".join(base + hw + cw + sw + kw),
                                                                VALUES_CAP + 1),
                   binds, ["vals", col, skey, hkey, ckey, stkey, kkey], ctx, VALUES_CAP + 1)
    return {"data": [{"value": r["V"], "n": r["N"]} for r in rows[:VALUES_CAP]], "more": len(rows) > VALUES_CAP}


@router.get("/{key}/export")
def export(key: str, request: Request, div: str = "", sub: str = "", mc: str = "", gaps: bool = True,
           st: str = "active", ctx: Ctx = Depends(VIEW)):
    """Every row for the chosen filters as an .xlsx file (up to EXPORT_CAP rows), with each row's action status."""
    t = _tab(key, ctx)
    binds: dict = {}
    base, skey = _base(t, ctx, binds)
    hw, hkey = _filters(t, request, div, sub, mc, gaps, binds)
    cw, ckey = _colfilters(t, request, binds)
    kw, kkey = _tile(t, request)
    acts = _actions(key, div)
    sw, stkey = _stfilter(t, st, acts, binds)
    has_act = key in IDENT
    cols = ", ".join(_sel(c) for c in t["columns"]) + (", %s RK__" % _rk(t) if has_act else "")
    c_div, c_sub, _ = t["cols"]
    rows, _ = _run(key + ":xl", "select %s, %s, %s, %s from %s%s where %s order by %s limit %d"
                   % (c_div, c_sub, t["cols"][2], cols, DB, t["src"], " and ".join(base + hw + cw + sw + kw), t["order"],
                      EXPORT_CAP),
                   binds, ["xl", skey, hkey, ckey, stkey, kkey], ctx, EXPORT_CAP)
    headers = list(t.get("levels", HIER_LABELS)) + [c[1] for c in t["columns"]]
    names = list(t["cols"]) + [c[0] for c in t["columns"]]
    out = [[r.get(n) for n in names] for r in rows]
    if has_act:
        headers += ["Action status", "Remark", "Marked by", "Marked on"]
        for o, r in zip(out, rows):
            a = acts.get(r.get("RK__"))
            o += ([a["label"] + (" (reopened)" if a["reopened"] else ""), a["remark"], a["by_name"] or a["by"],
                   a["at"][:16].replace("T", " ")] if a else ["Open", None, None, None])
    level = mc if mc != ALL else div if sub == ALL else sub
    fn = "gap_%s_%s_%s.xlsx" % (key, "".join(ch if ch.isalnum() else "_" for ch in level), date.today().isoformat())
    return Response(_xlsx_bytes(headers, out, t["name"][:31]), media_type=_XLSX_MEDIA,
                    headers={"Content-Disposition": 'attachment; filename="%s"' % fn})


class ActionIn(BaseModel):
    keys: list[str]
    status: str
    remark: str = ""


@router.post("/{key}/actions")
def set_action(key: str, body: ActionIn, request: Request, ctx: Ctx = Depends(ACT)):
    """Mark rows (by row key, from /run) with an action status and an optional remark. Each key must be a row the
    caller can see in the tab's current data: checked in Snowflake, which also gives the row's hierarchy and identity
    for the log."""
    t = _tab(key, ctx)
    if key not in IDENT:
        raise HTTPException(422, "This report has no actions.")
    if body.status not in STATUS_LABEL:
        raise HTTPException(422, "Choose a status.")
    keys = sorted(set(body.keys))
    if not keys or len(keys) > ACT_MAX or not all(_RK_RE.match(k) for k in keys):
        raise HTTPException(422, "Select between 1 and %d rows." % ACT_MAX)
    remark = (body.remark or "").strip()[:REMARK_MAX]
    binds: dict = {"a_keys": json.dumps(keys)}
    base, _ = _base(t, ctx, binds)
    rk = _rk(t)
    ident = IDENT[key]
    # One row per key: stacked sources (vendor tabs: every period x plant) repeat a key.
    sql = ("select %s RK__, any_value(%s) H_DIV, any_value(%s) H_SUB, any_value(%s) H_MC, %s from %s%s where %s"
           " array_contains(%s::variant, parse_json(%%(a_keys)s)) group by 1"
           % (rk, t["cols"][0], t["cols"][1], t["cols"][2],
              ", ".join("any_value(to_varchar(%s)) I%d" % (c, i) for i, c in enumerate(ident)), DB, t["src"],
              "".join(w + " and " for w in base), rk))
    try:   # never cached: the check must see the data as it is now
        res = gateway.run_sql("gap:" + key + ":act", sql, binds, ["act", keys], ctx.user_id, cache_seconds=0,
                              max_rows=len(keys), bucket="bi", limit=RATE_PER_HOUR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e)) from e
    names = [str(c).upper() for c in res["columns"]]
    found = {r["RK__"]: r for r in (dict(zip(names, x)) for x in res["rows"])}
    missing = [k for k in keys if k not in found]
    if missing:
        raise HTTPException(409, "%d of the selected rows are no longer in this report (the data has refreshed). "
                                 "Run the report again and retry." % len(missing))
    with db.tx() as cur:
        prev = {r["row_key"]: r["status"] for r in db.rows(
            cur, "select row_key, status from ops.gap_action where tab = %s and row_key = any(%s) for update", (key, keys))}
        for k in keys:
            r = found[k]
            cur.execute("insert into ops.gap_action (tab, row_key, status, remark, reopened, div, sub, mc, ident, updated_by,"
                        " updated_by_name, updated_at) values (%s,%s,%s,%s,false,%s,%s,%s,%s,%s,%s,now())"
                        " on conflict (tab, row_key) do update set status = excluded.status, remark = excluded.remark,"
                        " reopened = false, div = excluded.div, sub = excluded.sub, mc = excluded.mc, ident = excluded.ident,"
                        " updated_by = excluded.updated_by, updated_by_name = excluded.updated_by_name, updated_at = now()",
                        (key, k, body.status, remark, r["H_DIV"], r["H_SUB"], r["H_MC"],
                         json.dumps({c: r.get("I%d" % i) for i, c in enumerate(ident)}), ctx.emp_code,
                         ctx.display_name or ""))
            cur.execute("insert into ops.gap_action_log (tab, row_key, status, prev_status, remark, by_code, by_name)"
                        " values (%s,%s,%s,%s,%s,%s,%s)",
                        (key, k, body.status, prev.get(k), remark, ctx.emp_code, ctx.display_name or ""))
        audit.action(cur, ctx, "gap.action", "gap_report", key,
                     {"status": body.status, "rows": len(keys), "remark": remark[:100]}, req=request)
        rows = db.rows(cur, "select row_key, status, remark, reopened, updated_by, updated_by_name, updated_at"
                            " from ops.gap_action where tab = %s and row_key = any(%s)", (key, keys))
    return {"data": {r["row_key"]: _effective(r) for r in rows}}


@router.get("/{key}/actions/{row_key}")
def action_history(key: str, row_key: str, ctx: Ctx = Depends(VIEW)):
    """One row's current action and every change to it, newest first."""
    _tab(key, ctx)
    if not _RK_RE.match(row_key):
        raise HTTPException(422, "Unknown row.")
    with db.tx() as cur:
        cur_ = db.one(cur, "select row_key, status, remark, reopened, updated_by, updated_by_name, updated_at"
                           " from ops.gap_action where tab = %s and row_key = %s", (key, row_key))
        log = db.rows(cur, "select status, prev_status, remark, by_code, by_name, at from ops.gap_action_log"
                           " where tab = %s and row_key = %s order by at desc, id desc limit 50", (key, row_key))
    return {"data": {"current": _effective(cur_) if cur_ else None,
                     "log": [{"status": STATUS_LABEL.get(r["status"], r["status"]),
                              "prev": STATUS_LABEL.get(r["prev_status"]) if r["prev_status"] else None,
                              "remark": r["remark"], "by": r["by_code"], "by_name": r["by_name"],
                              "at": r["at"].astimezone(IST).isoformat()} for r in log]}}


# ----------------------------------------------------------------- minimal .xlsx writer (one sheet, inline strings)

_XLSX_MEDIA = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_CT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
       '<Default Extension="xml" ContentType="application/xml"/>'
       '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
       '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
       '</Types>')
_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
         '</Relationships>')
_WBR = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>')


def _esc(v) -> str:
    return str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _col(n: int) -> str:
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _xlsx_bytes(headers: list, rows: list, sheet: str) -> bytes:
    sheet = "".join(ch for ch in sheet if ch not in '[]:*?/\\') or "Gap"
    parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    parts.append('<row r="1">%s</row>' % "".join('<c r="%s1" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>'
                                                % (_col(j + 1), _esc(h)) for j, h in enumerate(headers)))
    for i, row in enumerate(rows, start=2):
        cells = []
        for j, v in enumerate(row):
            if v is None or v == "":
                continue
            ref = "%s%d" % (_col(j + 1), i)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                cells.append('<c r="%s"><v>%s</v></c>' % (ref, v))
            else:
                cells.append('<c r="%s" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, _esc(v)))
        parts.append('<row r="%d">%s</row>' % (i, "".join(cells)))
    parts.append('</sheetData></worksheet>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
          ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          '<sheets><sheet name="%s" sheetId="1" r:id="rId1"/></sheets></workbook>' % _esc(sheet))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CT)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", _WBR)
        z.writestr("xl/worksheets/sheet1.xml", "".join(parts))
    return buf.getvalue()
