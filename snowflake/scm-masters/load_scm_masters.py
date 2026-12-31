r"""Load the SCM > LOG-OPS > MASTER Excel workbooks into Snowflake as V2Pulse reports (16-Dec-2026, V64150: "like vehicle master report
i want in same format structure everything same for other folders report" - every folder of the Logistics share
\\file\0-V2\04-DEPARTMENT\03-SCM\00-LOGISTICS\02-OUTBOUND\09-MASTER gets its Excel as a report in that library folder: the Excel's tabs,
its heading bands and colours, column filters, KPI cards on top, Excel download - the ALL VEHICLE MASTER REPORT's page).

REPORTS below = one report per workbook: its library folder(s), the file, and each sheet's heading rows / first data row. Decided:
  02-ROUTE MASTER   ROUTE_MASTER_FOR-20-HUBS-MXL.xlsx in the folder itself (17-Dec-2026; was ROUTE MASTER\'s copy) (SUMMARY + ALL ROUTES, the route as columns ROUTE / DC / HUB
                    instead of one tab per route) and Store_to_Nearest_Hub_Mapping.xlsx
  05-EV MASTER      03-EV VEHICLE MASTER-2026.xlsx (the shortcut points to its folder)
  08-PETRO CARD     the latest Fuel recosilation report (the shortcut points to the monthly folder): change FUEL_XLSX each month
  03 / 09 / 10 / 18 / 19-GPS LOCK  the files the folder's shortcut points to on the DC server (GPS LOCK: the shortcut's target was renamed
                    to 01-GPS LOCK MASTER.xlsx)
  12-DOCUMENT MASTER (folders of scanned papers) and 14-BIN MASTER (empty): no report. 01-VEHICLE MASTER's main report stays
  snowflake/scm-vehicle-master (this adds the folder's second workbook).
Dashboard / instruction / input-panel sheets (layouts, not tables) are not loaded: the KPI cards stand for them.

Feeds V2RETAIL.PULSE.SCM_MASTER_RPT (REPORT, SHEET, XL_ROW, VALS = the row's cells as an array, in the Excel's order) and
V2RETAIL.PULSE.SCM_MASTER_SPEC (REPORT, SPEC = the page spec: tabs, columns with their Excel heading bands / fill colours / formats, KPI
cards). The page (pulse/modules/scm_masters.py) reads the spec from Snowflake, so a reload with new Excel columns shows on the page
without a deploy; pulse/modules/scm_masters_spec.json is the same spec in the repo (the report list at start-up). Library entries:
deploy/add_scm_master_reports.sql, written by --sql.

Run again whenever an Excel changes (each report's rows are replaced in one transaction), from the repo folder with env.bat loaded:
    call env.bat
    venv\Scripts\python.exe snowflake\scm-masters\load_scm_masters.py [--only <code>[,<code>]] [--dry-run] [--sql]
"""
import argparse
import colorsys
import datetime as dt
import glob
import json
import os
import re
import sys
import warnings
from collections import Counter

warnings.filterwarnings("ignore", category=UserWarning)   # openpyxl: data validation / conditional formatting not read

SHARE = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-LOGISTICS\02-OUTBOUND\09-MASTER"
DC = r"\\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\05- CLA\05-MASTER REPORT"
EV_XLSX = (r"\\Strsvr02\0-v2\04-DEPARTMENT\03-SCM\03 - HUB OPREATIONS\00-CENTRAL REPORTS\07-MASTER\PROOF\14-HUB WISE VEHICLE MASTER"
           r"\03-EV VEHICLE MASTER-2026.xlsx")
FUEL_XLSX = (r"\\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\15-ACCOUNT\02-REPORTS\01-DAILY\03- DAILY DIESEL CONSUMPTION REPORT\05-2026"
             r"\Fuel recosilation report December-2026.xlsx")
NAV_XLSM = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-LOGISTICS\00-CENTRAL\01-MOTHER-GAP-DASHBOARD\NAVIGATION REPORT.xlsm"
RDC_MOTHER_XLSX = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\00-CENTRAL\01-MOTHER DASHBOARD\UPDATED RDC-OPS MOTHERDASHBOARD.xlsx"
HUB_MOTHER_XLSX = (r"\\file\0-V2\04-DEPARTMENT\03-SCM\03 - HUB OPREATIONS\00-CENTRAL REPORTS\00-MOTHER DASHBOARD"
                   r"\HUB MOTHER DASHBOARD-UPDATED.xlsx")   # 30-Dec-2026
SEAT_DIR = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\00-CENTRAL\05-HR\01-SEAT MASTER"
WAZ_HR = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\01-WAZIRPUR\07-MASTER\01-HR"
DC_HR_JUL26 = r"\\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\07-HR\01-REPORTS\03-MONTHLY\01-MOTHER DASHBOARD\07-JULY-2026\01-HR"
WAZ_CENTRAL = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\01-WAZIRPUR\07-MASTER\02-CENTRAL"
DC_IT_DESKTOP = r"\\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\12- IT\09-MOTHER DASHBORD\04- DESKTOP-LAPTOP MASTER\DESKTOP MASTER.xlsx"
# 17-Dec-2026: the Kolkata DC (DW01) masters, the DW01 tab next to each DH24 (Wazirpur) one
KOL_HR = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\02-KOLKATA\07-MASTER\01-HR"
KOL_CENTRAL = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\02-KOLKATA\07-MASTER\02-CENTRAL"
# 18-Dec-2026: the GATE ENTRY / RECEIVING / QUALITY / MSA / INVENTORY / LP-ADMIN masters (Master-RDC-OPS.xlsx's PATH column)
WAZ_MASTER = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\01-WAZIRPUR\07-MASTER"
KOL_MASTER = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\02-KOLKATA\07-MASTER"
BIN_MASTER_XLSX = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\00-CENTRAL\07-MASTER\BIN MASTER\BIN MASTER.xlsx"   # 22-Dec-2026: DW01 + DH24
# 22-Dec-2026: the new Bangalore DC (DK04)
BLR_MASTER = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-DC-OPS\03-BANGLORE\07-MASTER"
BLR_HHT_XLSX = BLR_MASTER + r"\HHT MASTER\HHT Masterswd.xlsx"
WAZ_GATE, KOL_GATE = WAZ_MASTER + r"\03-GATE ENTRY", KOL_MASTER + r"\03-GATE ENTRY"
WAZ_RCV, KOL_RCV = WAZ_MASTER + r"\04-RECEIVING", KOL_MASTER + r"\04-RECEIVING"
DC_KOL = r"\\10.200.0.10\dc kolkata\02-RETAIL- OPERATION"
DC_CENTRAL_RPT = r"\\10.100.102.3\dc\01-CENTRAL\00-CENTRAL REPORTS"
DC_SCM_HIER_XLSX = r"C:\Users\V64150\Desktop\Copy of DC SCM HIERARCHY-SEP-2026.xlsx"
DC_SCM_HIER_KOL_XLSX = r"C:\Users\V64150\Desktop\Copy of 1- DC SCM HIERARCHY-DEC-2026_KOLKATA.xlsx"   # 21-Dec-2026: the DW01 tab
LOG_HO_SEAT_XLSX = r"\\file\0-V2\04-DEPARTMENT\03-SCM\00-LOGISTICS\00-CENTRAL\07-HR\LOG-HO SEAT MASTER.xlsx"   # 24-Dec-2026
ALLOC_DC_XLSX =r"\\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\05- CLA\03- PRD & PLANING\02-ALLOCATION PLANNING\ALLOCATION PLANNING-DEC-2026.xlsx"
ALLOC_KOL_XLSX = (r"\\10.200.0.10\dc kolkata\02-RETAIL- OPERATION\05- CLA\04-ALLOCATION PLANNING"
                  r"\01-ALLOCATION PLANNING KOL-DEC-2026.xlsx")

TABLE, SPEC_TABLE = "V2RETAIL.PULSE.SCM_MASTER_RPT", "V2RETAIL.PULSE.SCM_MASTER_SPEC"
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SPEC_JSON = os.path.join(REPO, "pulse", "modules", "scm_masters_spec.json")
DEPLOY_SQL = os.path.join(REPO, "deploy", "add_scm_master_reports.sql")

# ---- KPI cards (the page counts them over the rows left by the search and column filters: scm_masters.py kpi()). A column is named by
# its heading, or "BAND|HEADING" where the same heading is under two bands; a name is a regex over the heading with spaces / line breaks
# made single spaces, any case.
#   ("count", label)                      rows
#   ("distinct", label, col)              different values
#   ("sum" / "avg" / "max", label, col)   of the numbers; "sum_inr" / "avg_inr" with a rupee sign
#   ("eq", label, col, "A|B")             rows whose value is A or B (every column of that name)
#   ("has", label, col, "regex")          rows whose value contains it
#   ("nonblank", label, col)              rows with a value
#   ("expired", label, cols) / ("due30", label, cols)   rows with a date before today / in the next 30 days in any of cols (a band
#                                         name = all its date columns)
#   ("top", label, col)                   the 3 most frequent values with their counts
# Optional 5th item {"w": col}: only rows where that column has a value (a sheet with TTL rows in it).


def C(*a):
    return list(a)


VEH_PAPER = [C("count", "TOTAL VEHICLES"), C("distinct", "VEHICLE STATIONS", "VEHICLE STATION"),
             C("sum_inr", "MONTHLY RENT", "MONTHLY RENT"), C("expired", "ONLINE PAPER EXPIRED", "ONLINE PAPER DETAILS"),
             C("due30", "DUE IN 30 DAYS", "ONLINE PAPER DETAILS"), C("top", "FUEL", "FUEL")]

# RDC EMPLOYEE MASTER (DW01 and DH24): the personal columns never loaded (V64150: "leave them out") - see the report's note
EMP_PERSONAL = ("D|PART-A \\(GENERAL DETAIL\\)|D\\.O\\.B|NAME OF BANK|IFSC CODE|A/C NO\\.?|U\\.A\\.N NO|P\\.F\\.NO\\.?|E\\.S\\.I NO|PAN NO"
                "|AADHAR NO")
EMP_KPI = [C("count", "EMPLOYEES"), C("eq", "ACTIVE", "STATUS.*", "ACTIVE"), C("eq", "LEFT", "STATUS.*", "LEFT"),
           C("distinct", "SUB DEPARTMENTS", "SUB DEPARTMENT"), C("top", "DESIGNATION", "DESIGNATION"), C("top", "GENDER", "GENDER")]
VENDOR_KPI = [C("count", "VENDORS"), C("eq", "ACTIVE", "VENDOR TYPE", "ACTIVE"), C("distinct", "LOCATIONS", "LOCATION"),
              C("eq", "MSME", "MSME \\(Y/N\\)", "Y"), C("top", "BILLING CYCLE", "BILLING CYCLE")]
# ROUTE MASTER (MXL / SXL), both tabs: DC -> FROM, Hub (SUMMARY) / HUB (ALL ROUTES) -> TO (18-Dec-2026, V64150)
ROUTE_RENAME = {"DC": "FROM", "Hub": "TO", "HUB": "TO"}

# 17-Dec-2026 (V64150: "remove these folders"): "folders": [] = loaded (its page /scm-master/<code> still works) but not filed
# in the library; its old folder was removed (deploy/remove_scm_logops_folders.sql): PLANNING, 08, 09, 11, 15, 16, 17, 19-TPT RATE.
# CLA HIERARCHY's designation hierarchy, top first (21-Dec-2026, V64150: "THE DESIGNATION HIERARCHY SERIAL NO. WILL BE AS PER THAT"):
# the rows' order and S NO. follow it ("rank"). Each line one level; the same level keeps the Excel's order (docks 1-5, floors G-5th).
CLA_RANK = [r"^HEAD$", r"^ASST\.?\s*HEAD", r"^FLOOR HEAD", r"^DCLA TL", r"^FLOOR EXE", r"^(REPORT|PAPER WORK|ACCOUNT)",
            r"^(MAINTENANCE|FLEET)", r"^LOADING SUPERVISOR", r"^NT/PUTWAY SUPERVISOR", r"^FLOOR (ACTING-)?SUPERVISOR",
            r"^PTL SUPERVISOR", r"SCANNER|SORTING"]

REPORTS = [
    # 18-Dec-2026 (V64150: "remove this report"): out of 01-VEHICLE MASTER (deploy/remove_scm_logops_folders.sql)
    {"code": "scm-vehicle-online-paper-jan26", "title": "ALL VEHICLE ONLINE PAPER MASTER REPORT-JAN 2026", "folders": [],
     "file": SHARE + r"\01-VEHICLE MASTER\01-ALL-VEHICLE ONLINE PAPER MASTER REPORT-JAN 2026.xlsx", "order": 20,
     "sheets": [{"sheet": "V2 MASTER", "hdr": [1, 2], "first": 4, "key": "VEHICLE NO", "kpi": VEH_PAPER},
                {"sheet": "SHEET - ", "hdr": [1, 2, 3], "first": 4, "key": "VEHICLE NO",
                 "kpi": [C("count", "TOTAL VEHICLES"), C("expired", "ONLINE PAPER EXPIRED", "ONLINE PAPER DETAILS"),
                         C("due30", "DUE IN 30 DAYS", "ONLINE PAPER DETAILS"), C("top", "SIZE", "SIZE")]},
                {"sheet": "INSURANCE EXP.", "hdr": [1], "first": 3, "key": "VEHICLE NO",
                 "kpi": [C("count", "TOTAL VEHICLES"), C("expired", "INSURANCE EXPIRED", "Insurance validity"),
                         C("due30", "DUE IN 30 DAYS", "Insurance validity"), C("distinct", "VEHICLE STATIONS", "VEHICLE STATION")]}]},

    # 24-Dec-2026 (V64150: "combine mxl & sxl into one report with two tabs, keep the same feature"): this code is now ROUTE MASTER,
    # tabs MXL (this workbook) and SXL (scm-route-master-sxl below, still loaded as its own report) - pulse/modules/scm_masters.COMBINE
    {"code": "scm-route-master", "title": "ROUTE MASTER", "folders": ["02-ROUTE MASTER"],
     "desc": "The Logistics Excels ROUTE_MASTER_FOR-20-HUBS-MXL.xlsx and ROUTE_MASTER_FOR-19-HUBS-SXL.xlsx as one report, tabs MXL / SXL: "
             "the Excel's heading bands, ROUTE DETAILS links to each route's rows, KPI cards on top that follow the column filters "
             "(per DC when a hub is picked), filters, freeze, sort and Excel download.",
     # 17-Dec-2026 (V64150): the workbook right in 02-ROUTE MASTER (its SUMMARY has VEHICLE RENT, DRIVER SALARY, INT DAY, PER DAY/VEH.RENT,
     # PER DAY/DRV.SALY.); the ROUTE MASTER\ sub-folder's copy is the older one (17-Nov)
     "file": SHARE + r"\02-ROUTE MASTER\ROUTE_MASTER_FOR-20-HUBS-MXL.xlsx",
     # 18-Dec-2026 (V64150: "rename two columns DC to FROM, Hub to TO"): both tabs
     "sheets": [{"sheet": "SUMMARY", "hdr": [3], "first": 4, "key": "Hub", "rename": dict(ROUTE_RENAME, **{"#": "SL NO."}),
                 "kpi": [C("count", "ROUTES"), C("distinct", "DCS", "FROM"), C("distinct", "HUBS", "TO"),
                         C("sum", "ROUND TRIP KM", "Round Trip Dist \\(km\\)"), C("sum_inr", "RT TOLL", "Round Trip Toll.*"),
                         C("sum_inr", "TOTAL ROUTE COST RT", "Total Route Cost RT.*")]},
                {"sheet": "ALL ROUTES", "mode": "blocks", "rename": ROUTE_RENAME,
                 "kpi": [C("distinct", "ROUTES", "ROUTE"), C("count", "MILESTONES"), C("nonblank", "TOLL POINTS", "Toll Code"),
                         C("sum_inr", "TOLL ONE WAY", "Toll Cost One Way.*")]}]},

    # 17-Dec-2026 (V64150: "create a report inside ... 02-ROUTE MASTER, only two sheets as two tabs summary, all routes"): the SXL
    # workbook, laid out as the MXL one (same tabs, cards, ROUTE NO. / DROP POINT). First load from the user's Desktop copy (17-Dec);
    # the share's copy below was from 08-Sep when this was added.
    # 24-Dec-2026: shown as ROUTE MASTER's SXL tab - out of the library ("folders": [], deploy/remove_scm_logops_folders.sql), its page
    # opens ROUTE MASTER (scm_masters.ALIASES); still loaded here, the tab reads this load
    {"code": "scm-route-master-sxl", "title": "ROUTE MASTER - 19 HUBS (SXL)", "folders": [], "order": 15,
     # 18-Dec-2026: the Desktop copy (the share's is the 08-Sep one: no VEHICLE RENT .. PER DAY/DRV.SALY. on its SUMMARY)
     "file": r"C:\Users\V64150\Desktop\Copy of ROUTE_MASTER_FOR-19-HUBS-SXL.xlsx",
     "sheets": [{"sheet": "SUMMARY", "hdr": [3], "first": 4, "key": "Hub", "rename": dict(ROUTE_RENAME, **{"#": "SL NO."}),
                 "kpi": [C("count", "ROUTES"), C("distinct", "DCS", "FROM"), C("distinct", "HUBS", "TO"),
                         C("sum", "ROUND TRIP KM", "Round Trip Dist \\(km\\)"), C("sum_inr", "RT TOLL", "Round Trip Toll.*"),
                         C("sum_inr", "TOTAL ROUTE COST RT", "Total Route Cost RT.*")]},
                {"sheet": "ALL ROUTES", "mode": "blocks", "rename": ROUTE_RENAME,
                 "kpi": [C("distinct", "ROUTES", "ROUTE"), C("count", "MILESTONES"), C("nonblank", "TOLL POINTS", "Toll Code"),
                         C("sum_inr", "TOLL ONE WAY", "Toll Cost One Way.*")]}]},

    {"code": "scm-store-hub-mapping", "title": "STORE TO NEAREST HUB MAPPING", "folders": ["02-ROUTE MASTER"],
     "file": SHARE + r"\02-ROUTE MASTER\ROUTE MASTER\Store_to_Nearest_Hub_Mapping.xlsx", "order": 20,
     "sheets": [{"sheet": "Store to Hub Mapping", "hdr": [1], "first": 2, "key": "Store Name",
                 "kpi": [C("count", "STORES"), C("distinct", "HUBS", "Nearest Hub Code"), C("avg", "AVG HUB-STORE KM", "Distance Hub to Store.*"),
                         C("max", "MAX HUB-STORE KM", "Distance Hub to Store.*"), C("has", "OVER 300 KM", "Remarks", "300")]},
                {"sheet": "Hub Summary", "hdr": [1], "first": 2, "key": "Hub Code",
                 "kpi": [C("count", "HUBS"), C("sum", "STORES MAPPED", "Stores Mapped"), C("max", "MAX DISTANCE KM", "Max Distance \\(km\\)")]}]},

    {"code": "scm-driver-master", "title": "DRIVER MASTER", "folders": ["03-DRIVER MASTER"],
     "file": DC + r"\09-DRIVER MASTER\01- DRIVER MASTER\01- DRIVER MASTER SHEET.xlsb",
     "sheets": [{"sheet": "DRIVER MASTER", "hdr": [1, 2], "first": 4, "key": "EMP-NAME", "mask": "AADHAR.*",
                 "dates": "DRIVER DOB|DATE OF JOINING|START DATE|END DATE",
                 # 18-Dec-2026 (V64150: "the total drivers add the helpers also, so separate the total driver and total helper in
                 # two cards"): by DESIGNATION (DRIVER / HELPER), on both tabs
                 # 21-Dec-2026 (V64150: "remove last 2 cards"): DL EXPIRED / DL DUE IN 30 DAYS gone (scm_masters.KPI_DROP too)
                 "kpi": [C("eq", "TOTAL DRIVERS", "DESIGNATION", "DRIVER"), C("eq", "TOTAL HELPERS", "DESIGNATION", "HELPER"),
                         C("eq", "ACTIVE", "STATUS", "ACTIVE"), C("eq", "INACTIVE", "STATUS", "INACTIVE")]},
                {"sheet": "DRIVER MASTER (OCT-2026)", "hdr": [1], "first": 3, "key": "NAME", "mask": "AADHAR.*", "dates": "D\\.O\\.B|D\\.O\\.J",
                 "kpi": [C("eq", "TOTAL DRIVERS", "DESIGNATION", "DRIVER"), C("eq", "TOTAL HELPERS", "DESIGNATION", "HELPER"),
                         C("eq", "ACTIVE", "STATUS", "ACTIVE"), C("eq", "INACTIVE", "STATUS", "INACTIVE"),
                         C("distinct", "VEHICLES", "VEHICLE NO")]}]},

    # 21-Dec-2026 (V64150: "EV & STORE MASTER - remove these two folder"): out of 04-STORE MASTER (deploy/remove_scm_logops_folders.sql);
    # its column order (RDC_CD .. HUB_ST DIS, then ST_CD .. OP-DATE) is scm_masters.COL_ORDER
    {"code": "scm-rdc-hub-st-master", "title": "RDC-HUB-STORE MASTER", "folders": ["13-RDC-HUB-ST MASTER"],
     "file": SHARE + r"\13-RDC-HUB-ST MASTER\RDC-HUB-ST-MASTER.xlsx",
     "sheets": [{"sheet": "RDC_HUB_ST_MASTER", "hdr": [4], "first": 5, "key": "ST_CD",
                 "kpi": [C("count", "STORES"), C("distinct", "RDCS", "RDC_CD"), C("distinct", "HUBS", "HUB_CD"),
                         C("avg", "AVG HUB-STORE KM", "HUB_ST DIS"), C("top", "STORE STATUS", "ST_STATUS")]}]},

    # 21-Dec-2026 (V64150): its folder 05-EV MASTER removed (deploy/remove_scm_logops_folders.sql)
    {"code": "scm-ev-master", "title": "EV VEHICLE MASTER-2026", "folders": [], "file": EV_XLSX,
     "sheets": [{"sheet": "HUB EV MASTER", "hdr": [3, 4], "first": 5, "key": "VEH NO",
                 "kpi": [C("count", "EV VEHICLES"), C("distinct", "HUBS", "VEH LOC NM"), C("top", "STATUS", "STATUS"),
                         C("expired", "INSURANCE / FITNESS EXPIRED", "INSURANCE VALID TILL|FITNESS VALID TILL"),
                         C("due30", "DUE IN 30 DAYS", "INSURANCE VALID TILL|FITNESS VALID TILL")]}]
     + [{"sheet": m, "hdr": [3, 4], "first": 5,
         "kpi": [C("nonblank", "VEHICLES", "VEH NO"), C("sum", "OUTWARD PKT", "FRESH-OUTWARD>PKT", None, {"w": "VEH NO"}),
                 C("sum_inr", "EV VEHICLE COST", "TTL COST", None, {"w": "VEH NO"}),
                 C("sum_inr", "OUTWARD COST", "OUTWARD COST-FRESH>AMOUNT", None, {"w": "VEH NO"})]}
        for m in ("OCT-26", "SEP-26", "AUG-26", "JUlY-26", "JUN-26")]},

    # 18-Dec-2026 (V64150: "remove the folder ... 06-FASTAG MASTER"): its folder removed (deploy/remove_scm_logops_folders.sql)
    {"code": "scm-fastag-master", "title": "FASTAG MASTER", "folders": [],
     "file": SHARE + r"\06-FASTAG MASTER\01-FASTAG MASTER.xlsx",
     "sheets": [{"sheet": "TOLL_MASTER", "hdr": [4], "first": 5, "key": "TOLL_NM",
                 "kpi": [C("count", "TOLL RATES"), C("distinct", "TOLL PLAZAS", "TOLL_CD"), C("distinct", "VEHICLE SIZES", "VEHICLE SIZE"),
                         C("avg_inr", "AVG BGT TOLL COST", "BGT TOLL COST")]},
                {"sheet": "VEH-DATA", "hdr": [1], "first": 2, "key": "VECH NUM",
                 "kpi": [C("count", "VEHICLES"), C("distinct", "HUBS", "HUB"), C("top", "VEHICLE TYPE", "Vehicle Type")]}]},

    # 18-Dec-2026 (V64150): renamed FREIGHT RATE COMPARISON -> FREIGHT RATE MASTER; L1 / L2 / L3 -> P1 / P2 / P3 (headings and bands)
    {"code": "scm-freight-rate-comparison", "title": "FREIGHT RATE MASTER", "folders": ["07-OUTWARD RATE MASTER"],
     "file": SHARE + r"\07-OUTWARD RATE MASTER\Freight Rate Comparison.xlsx",
     # 21-Dec-2026 (V64150: "remove all cards"): no KPI cards (scm_masters.KPI_DROP too)
     "sheets": [{"sheet": s, "hdr": [3, 4], "first": 5, "key": "Hub Code", "sub": {r"\bL([123])\b": r"P\1"}, "kpi": []}
                for s in ("32 FT SXL", "32 FT MXL")]},

    {"code": "scm-petro-card-fuel", "title": "FUEL RECONCILIATION REPORT", "folders": [], "file": FUEL_XLSX,
     "sheets": [{"sheet": "FUEL", "hdr": [1, 2, 4, 5], "first": 6, "key": "VEHICLE NO",
                 "kpi": [C("count", "VEHICLES"), C("sum", "PURCHASE LTR", "TTL PUR LTR"), C("sum_inr", "PURCHASE AMT", "AMT \\(RS\\.\\)"),
                         C("sum_inr", "HPCL AMT", "HPCL AMT"), C("sum_inr", "IOCL AMT", "IOCL AMT"), C("sum", "GPS KM", "GPS KM")]},
                {"sheet": "IOCL", "hdr": [2], "first": 4, "key": "VEHICLE NO",
                 "kpi": [C("count", "TRANSACTIONS"), C("distinct", "VEHICLES", "VEHICLE NO"), C("sum", "LITRES", "Volume\\(Ltr\\.\\)"),
                         C("sum_inr", "AMOUNT", "Amount")]},
                {"sheet": "HPCL", "hdr": [2], "first": 4, "key": "VEHICLE NO",
                 "kpi": [C("count", "TRANSACTIONS"), C("distinct", "VEHICLES", "VEHICLE NO"), C("sum", "LITRES", "QTY"),
                         C("sum_inr", "AMOUNT", "AMT")]},
                {"sheet": "LEFT", "hdr": [1, 2, 4, 5], "first": 6, "key": "VEHICLE NO",
                 "kpi": [C("count", "VEHICLES"), C("sum", "PURCHASE LTR", "TTL PUR LTR"), C("sum_inr", "PURCHASE AMT", "AMT \\(RS\\.\\)")]}]},

    {"code": "scm-vehicle-service-master", "title": "VEHICLE SERVICE MASTER", "folders": [],
     "file": DC + r"\06-VEHICLE MAINTAINCE REPORT\01-VEHICLE SERVICE MASTER.xlsx",
     "sheets": [{"sheet": "SERVICE DATA INPUT", "hdr": [1], "first": 2, "key": "HR55",
                 "kpi": [C("count", "SERVICES"), C("distinct", "VEHICLES", "HR55"), C("sum_inr", "BUDGET COST", "Budget Cost.*"),
                         C("sum_inr", "ACTUAL COST", "Actual Cost.*")]},
                {"sheet": "VEHICLE REGISTER", "hdr": [4], "first": 5, "key": "Vehicle No\\.",
                 "kpi": [C("count", "VEHICLES"), C("top", "FUEL TYPE", "Fuel Type"), C("top", "SIZE", "Size")]},
                {"sheet": "PARTS STOCK", "hdr": [4], "first": 5, "key": "Part Name",
                 "kpi": [C("count", "PARTS"), C("eq", "LOW STOCK", "Status.*", "LOW STOCK"), C("eq", "OUT OF STOCK", "Status.*", "OUT OF STOCK")]},
                {"sheet": "AUTO SUMMARY", "hdr": [4], "first": 5, "key": "Vehicle No\\.",
                 "kpi": [C("count", "VEHICLES"), C("sum", "SERVICES", "Total Services"), C("sum_inr", "BUDGET COST", "Total Budget Cost.*"),
                         C("sum_inr", "ACTUAL COST", "Total Actual Cost.*"), C("sum_inr", "VARIANCE", "Variance \\(.*\\)")]}]},

    {"code": "scm-tyre-master", "title": "TYRE MASTER REPORT", "folders": ["10-TYRE MASTER"],
     "file": DC + r"\02-VEHICLE TYRE-MASTER REPORT-2026\01-TYRE MASTER REPORT.xlsx",
     "sheets": [{"sheet": "MASTER", "hdr": [3], "first": 5, "key": "VEHICLE NO",
                 "kpi": [C("count", "TYRES"), C("distinct", "VEHICLES", "VEHICLE NO"), C("top", "STATUS", "STATUS"),
                         C("top", "TYRE TYPE", "TYRE TYPE")]},
                {"sheet": "NEW 68 TYRE ", "hdr": [1], "first": 3, "key": "VEHICEL NO",
                 "kpi": [C("count", "TYRES CHANGED"), C("distinct", "VEHICLES", "VEHICEL NO"), C("top", "BRAND", "BRAND")]},
                {"sheet": "50 MXL STEPNY TYRE DATA", "hdr": [1], "first": 3, "key": "VEHICLE NO",
                 "kpi": [C("count", "STEPNY TYRES"), C("distinct", "VEHICLES", "VEHICLE NO")]},
                {"sheet": "NEW 38 TYRE", "hdr": [1], "first": 3, "key": "VEHICEL NO",
                 "kpi": [C("count", "TYRES CHANGED"), C("distinct", "VEHICLES", "VEHICEL NO")]}]},

    {"code": "scm-schedule-master", "title": "SCHEDULE MASTER 2026", "folders": [],
     "file": SHARE + r"\11-SCHEDULE MASTER\SCHEDULE MASTER.xlsx",
     "sheets": [{"sheet": "ST-SCHEDULE", "hdr": [4], "first": 5, "key": "ST_CD",
                 "kpi": [C("count", "STORES"), C("distinct", "HUBS", "HUB_CD"), C("distinct", "ROUTES", "ROUTE CD"), C("top", "FREQUENCY", "FREQ")]},
                {"sheet": "HUB-SCHEDULE", "hdr": [4], "first": 5, "key": "HUB_CD",
                 "kpi": [C("count", "HUBS"), C("distinct", "RDCS", "RDC"), C("top", "FREQUENCY", "FREQ")]}]},

    {"code": "scm-hub-master", "title": "HUB MASTER", "folders": ["13-RDC-HUB-ST MASTER"],
     "file": SHARE + r"\13-RDC-HUB-ST MASTER\HUB-MASTER.xlsx", "order": 20,
     "sheets": [{"sheet": "Sheet1", "hdr": [1], "first": 2, "key": "ST CD", "max_col": 5,
                 "kpi": [C("count", "STORES"), C("distinct", "HUBS", "HUB CD"), C("distinct", "RDCS", "RDC-CD")]},
                {"sheet": "Sheet2", "hdr": [2], "first": 3, "key": "TRANSPORTERS NAME",
                 "kpi": [C("count", "CONTRACTS"), C("sum", "RENTAL VEHICLES", "TTL RENTAL VEHICLE"), C("sum", "RETURNED", "TTL RETURN VEHICLE"),
                         C("sum", "STILL RUNNING", "CURRENTLY RUNNING.*")]}]},

    {"code": "scm-petrol-pump-master", "title": "PETROL PUMP MASTER", "folders": [],
     "file": SHARE + r"\15-PETRO PUMP MASTER\Petrol_Pump_Master.xlsx",
     "sheets": [{"sheet": "Petrol_Pump_Master", "hdr": [5], "first": 6, "key": "PUMP NAME",
                 "kpi": [C("count", "PUMPS"), C("distinct", "STATES", "STATE"), C("top", "COMPANY", "COMPANY"), C("top", "STATUS", "STATUS.*")]}]},

    {"code": "scm-authorized-petrol-pump", "title": "AUTHORIZED PETROL PUMP", "folders": [],
     "file": SHARE + r"\15-PETRO PUMP MASTER\Authorized Petrol Pump.xlsx", "order": 20,
     "sheets": [{"sheet": "Sheet1", "hdr": [1], "first": 2, "key": "PUMP NAME",
                 "kpi": [C("count", "PUMPS"), C("distinct", "STATES", "STATE"), C("eq", "DIESEL", "DIESEL", "YES"), C("eq", "CNG", "CNG", "YES")]},
                {"sheet": "Sheet3", "hdr": [2, 3, 4], "first": 5, "kpi": [C("nonblank", "LINES", "FROM")]},
                {"sheet": "Sheet2", "hdr": [1], "first": 2, "key": "PUMP NAME", "kpi": [C("count", "PUMPS")]}]},

    {"code": "scm-vehicle-capacity-master", "title": "VEHICLE CAPACITY MASTER", "folders": [],
     "file": SHARE + r"\16-VEHICLE CAPACITY MASTER\VEHICLE-CAPACITY-MASTER.xlsx",
     "sheets": [{"sheet": "VEH CAPACITY MASTER", "hdr": [3], "first": 5, "key": "VEHICLE TYPE",
                 "kpi": [C("count", "VEHICLE TYPES"), C("max", "MAX HU CAPACITY", "HU CAPACITY"), C("avg", "AVG BGT KM / DAY", "BGT KM/DAY")]}]},

    {"code": "scm-vehicle-gps-master", "title": "VEHICLE GPS MASTER", "folders": [],
     "file": SHARE + r"\17-VEHICLE GPS MASTER\01-VEHICLE GPS MASTER.xlsx",
     "sheets": [{"sheet": "GPS MASTER DATA", "hdr": [5], "first": 6, "key": "VEHICLE NO",
                 "kpi": [C("count", "TOTAL VEHICLES"), C("eq", "R-TRACK INSTALLED", "R-TRACK", "YES"),
                         C("eq", "VLTD R-TRACK", "VLTD R-TRACK", "YES"), C("eq", "VLTD SK (PRAKUL)", "VLTD SK \\(PRAKUL\\)", "YES"),
                         C("eq", "VLTD MOBILFOX", "VLTD \\(MOBILFOX\\)", "YES"), C("distinct", "VEHICLE STATIONS", "VEHICLE STATION")]}]},

    {"code": "scm-vehicle-battery-master", "title": "VEHICLE BATTERY STATUS", "folders": ["18-VEHICLE BATTERY MASTER"],
     "file": DC + r"\01-VEHICLE MASTER REPORT-2026\02-VEHICLE BATTERY STATUS.xlsx",
     "sheets": [{"sheet": "BATTERY DETAILS", "hdr": [1, 2], "first": 4, "key": "VEHICLE NO\\.",
                 "kpi": [C("count", "TOTAL VEHICLES"), C("top", "1ST BATTERY BRAND", "1ST BATTERY DETAILS>BATTERY BRAND"),
                         C("expired", "1ST BATTERY EXPIRED", "1ST BATTERY DETAILS>EXPIRY DATE"),
                         C("nonblank", "2ND BATTERY FITTED", "2ND BATTERY DETAILS>1st BATTERY PUR DT\\."),
                         C("expired", "2ND BATTERY EXPIRED", "2ND BATTERY DETAILS>1 st BATTERY EXP DT")]}]},

    # 21-Dec-2026 (V64150: "05-GPS LOCK MASTER / 08-GPS MASTER - pick the latest excel file and create table in snowflake ... create two
    # folder named as GPS LOCK MASTER, GPS MASTER"): the newest workbook in each DC folder (OLD subfolder not looked in), each visible
    # sheet its own table; hidden sheets (old lock lists, SUMMARY DASHBOARD) are not loaded.
    {"code": "scm-gps-lock-master", "title": "GPS LOCK MASTER", "folders": ["GPS LOCK MASTER"],
     "file": DC + r"\05-GPS LOCK MASTER\*.xlsx",
     "sheets": [{"sheet": "NEW GPS LOCKS", "hdr": [1], "first": 3, "key": "ID", "table": "SCM_LOGOPS_GPS_LOCK_NEW",
                 "kpi": [C("count", "GPS LOCKS"), C("distinct", "VEHICLES", "VEHICLE NO"), C("nonblank", "REPLACED", "REPLACE VEHICLE NO")]},
                {"sheet": "Sheet2", "hdr": [1], "first": 3, "key": "ID", "table": "SCM_LOGOPS_GPS_LOCK_SHEET2",
                 "kpi": [C("count", "GPS LOCKS")]},
                {"sheet": "ISSUE", "hdr": [1], "first": 3, "key": "ID", "table": "SCM_LOGOPS_GPS_LOCK_ISSUE",
                 "rename": {"P": "NOTE"},   # a note typed in column P, no heading
                 "kpi": [C("count", "LOCK ISSUES"), C("distinct", "VEHICLES", "VEHICLE NO")]}]},

    {"code": "scm-gps-master", "title": "GPS MASTER", "folders": ["GPS MASTER"],
     "file": DC + r"\08-GPS MASTER\*.xlsx",
     "sheets": [{"sheet": "GPS MASTER DATA", "hdr": [5], "first": 6, "key": "VEHICLE NO", "table": "SCM_LOGOPS_GPS_MASTER_DATA",
                 "kpi": [C("count", "TOTAL VEHICLES"), C("eq", "R-TRACK", "^R-TRACK$", "YES"),
                         C("eq", "VLTD R-TRACK", "VLTD R-TRACK", "YES"), C("eq", "VLTD SK (PRAKUL)", "VLTD SK \\(PRAKUL\\)", "YES"),
                         C("eq", "VLTD MOBILFOX", "VLTD \\(MOBILFOX\\)", "YES"), C("distinct", "VEHICLE STATIONS", "VEHICLE STATION")]},
                {"sheet": "VLTD RTRACK", "hdr": [1], "first": 3, "key": "VEHCILE NO", "table": "SCM_LOGOPS_GPS_VLTD_RTRACK",
                 "kpi": [C("count", "VEHICLES"), C("nonblank", "IMEI", "IMEI")]},
                {"sheet": "VLTD SK", "hdr": [1], "first": 3, "key": "VEHICLE NO", "table": "SCM_LOGOPS_GPS_VLTD_SK",
                 "kpi": [C("count", "VEHICLES"), C("nonblank", "IMEI", "IMEI NO"), C("distinct", "VEHICLE OWNERS", "VEHICLE OWNER")]}]},

    {"code": "scm-inward-tpt-vendor-master", "title": "INWARD TRANSPORTER VENDOR MASTER", "folders": [],
     "file": SHARE + r"\19-TPT RATE MASTER\INWARD\INWARD TRANSPORTER VEND MASTER.xlsx",
     "sheets": [{"sheet": "INWARD RATES OTHER VENDORS", "hdr": [3], "first": 4, "key": "TPT-NM",
                 "kpi": [C("count", "RATES"), C("distinct", "TRANSPORTERS", "TPT-NM"), C("eq", "APPROVED", "APPROVAL STATUS", "APPROVED"),
                         C("eq", "ACTIVE", "STATUS", "ACTIVE")]}]},

    {"code": "scm-outward-tpt-vendor-master", "title": "OUTWARD TRANSPORT VENDOR MASTER", "folders": [],
     "file": SHARE + r"\19-TPT RATE MASTER\OUTWARD\OUTWARD TRANSPORT VEND MASTER.xlsx", "order": 20,
     "sheets": [{"sheet": "Sheet1", "hdr": [2], "first": 5, "key": "Transporter name", "kpi": [C("count", "TRANSPORTERS")]},
                {"sheet": "Sheet2", "hdr": [2, 3, 4], "first": 5, "key": "HUB NAME",
                 "kpi": [C("count", "LANES"), C("distinct", "FROM LOCATIONS", "FROM LOCATION")]}]},

    {"code": "scm-transporter-bidding", "title": "TRANSPORTER BIDDING TRACKER", "folders": [],
     "file": SHARE + r"\19-TPT RATE MASTER\OUTWARD\Transporter_Bidding_Tracker.xlsx", "order": 30,
     "sheets": [{"sheet": "Bid_Entry", "hdr": [4], "first": 5, "key": "Transporter Name",
                 "kpi": [C("count", "BIDS"), C("distinct", "TRANSPORTERS", "Transporter Name"), C("distinct", "LANES", "Lane Key"),
                         C("top", "AWARD STATUS", "Award Status")]},
                {"sheet": "Lane_Summary", "hdr": [4], "first": 5, "key": "Lane Key",
                 "kpi": [C("count", "LANES"), C("eq", "APPROVED", "Approval Status", "APPROVED"), C("eq", "PENDING", "Approval Status", "PENDING"),
                         C("sum_inr", "MONTHLY SAVING", "Monthly Saving.*")]},
                {"sheet": "Masters", "hdr": [4], "first": 5, "key": "Transporter Code", "max_col": 8,
                 "kpi": [C("count", "TRANSPORTERS"), C("eq", "ACTIVE", "Active \\(Y/N\\)", "Y")]}]},

    {"code": "scm-vehicle-online-paper-2025", "title": "VEHICLE ONLINE PAPER MASTER REPORT-2025",
     "folders": ["20-VEHICLE ONLINE PAPER MASTER REPORT-2025"],
     "file": SHARE + r"\20-VEHICLE ONLINE PAPER MASTER REPORT-2025\01-VEHICLE ONLINE PAPER MASTER REPORT-2025.xlsx",
     "sheets": [{"sheet": "V2 MASTER", "hdr": [1, 2], "first": 4, "key": "VEHICLE NO",
                 "kpi": [C("count", "TOTAL VEHICLES"), C("sum_inr", "MONTHLY RENT", "MONTHLY RENT"),
                         C("expired", "ONLINE PAPER EXPIRED", "ONLINE PAPER DETAILS"), C("due30", "DUE IN 30 DAYS", "ONLINE PAPER DETAILS"),
                         C("top", "FUEL", "FUEL")]},
                {"sheet": "HUB VEHICLE MASTER", "hdr": [1, 2], "first": 4, "key": "VEHICLE NO",
                 "kpi": [C("count", "TOTAL VEHICLES"), C("expired", "ONLINE PAPER EXPIRED", "ONLINE PAPER DETAILS"),
                         C("due30", "DUE IN 30 DAYS", "ONLINE PAPER DETAILS")]},
                {"sheet": "BATTERY DETAILS", "hdr": [1, 2], "first": 4, "key": "VEHICLE NO\\.",
                 "kpi": [C("count", "TOTAL VEHICLES"), C("top", "1ST BATTERY BRAND", "1ST BATTERY DETAILS>BATTERY BRAND")]},
                {"sheet": "TYRE DETAILS", "hdr": [1, 2], "first": 3, "kpi": [C("count", "ROWS")]},
                {"sheet": "Sheet4", "hdr": [2], "first": 3, "key": "VEHICLE", "kpi": [C("count", "VEHICLES")]},
                {"sheet": "Sheet1", "hdr": [1], "first": 2, "key": "VEHICLE NO",
                 "kpi": [C("count", "VEHICLES"), C("expired", "PAPER EXPIRED", "FITNESS REGN|PUCC|ROAD TAX.*|Insurance validity|PERMIT.*|NP Auth.*")]},
                {"sheet": "V2 EX", "hdr": [1, 2], "first": 4, "key": "VEHICLE NO",
                 "kpi": [C("count", "VEHICLES"), C("expired", "ONLINE PAPER EXPIRED", "ONLINE PAPER DETAILS")]}]},

    # SCM > LOG-OPS > PLANNING ("parent": "" = the folder sits right under LOG-OPS) - 16-Dec-2026, V64150: "in both excels i need only
    # summary sheet data". SUMMARY rows 2-3 are the Excel's total rows (the cards stand for them); the data starts at row 5. Monthly
    # workbooks: point ALLOC_*_XLSX at the new month's file.
    {"code": "scm-alloc-planning", "title": "ALLOCATION PLANNING SUMMARY", "parent": "", "folders": [], "file": ALLOC_DC_XLSX,
     "sheets": [{"sheet": "SUMMARY", "hdr": [1], "first": 5, "key": "DATE",
                 "kpi": [C("distinct", "DAYS", "DATE"), C("count", "ALLOCATIONS"), C("distinct", "HUBS / STORES", "ACT-HUB-CD"),
                         C("distinct", "VEHICLES", "VEHICLE-NO"), C("sum", "SUMMARY QTY", "SUMMARY QTY"), C("sum", "ACT QTY", "ACT QTY"),
                         C("sum", "TTL PKT", "TTL-PKT"), C("top", "OWN / MARKET", "OWN-MKT")]}]},
    {"code": "scm-alloc-planning-kol", "title": "ALLOCATION PLANNING SUMMARY - KOL", "parent": "", "folders": [],
     "file": ALLOC_KOL_XLSX, "order": 20,
     "sheets": [{"sheet": "SUMMARY", "hdr": [1], "first": 5, "key": "DATE",
                 "max_col": 20,   # A..T (REMARKS); column U holds loose notes, not wanted (V64150, 16-Dec-2026)
                 "kpi": [C("distinct", "DAYS", "DATE"), C("count", "ALLOCATIONS"), C("distinct", "HUBS / STORES", "ST&HUB CODE"),
                         C("distinct", "VEHICLES", "VEHICLE-NO"), C("sum", "SUMMARY QTY", "SUMMARY QTY"), C("sum", "ACT QTY", "ACT QTY"),
                         C("sum", "TTL PKT", "TTL-PKT"), C("top", "HUB / DIRECT", "HUB-DIRECT")]}]},

    # 17-Dec-2026 (V64150: "NAVIGATION REPORT.xlsm - i need MAKER-CHECKER, 03-T-CODE MASTER, YES-NO sheets inside the Y/N, MAKER/CHECKER,
    # T_CODE"): one report per sheet, each in its folder right under LOG-OPS (parent "").
    {"code": "scm-logops-maker-checker", "title": "MAKER-CHECKER", "parent": "", "folders": ["MAKER/CHECKER"], "file": NAV_XLSM,
     "sheets": [{"sheet": "MAKER-CHECKER", "hdr": [4, 5], "first": 7, "key": "REPORT NAME",
                 "kpi": [C("count", "REPORTS"), C("distinct", "SUBJECTS", "SUBJECT"), C("distinct", "SUB DEPARTMENTS", "SUB DEPARTMENT-1"),
                         C("distinct", "MAKERS", "MAKER>NAME"), C("top", "SUB DEPARTMENT", "SUB DEPARTMENT-1")]}]},
    {"code": "scm-logops-tcode-master", "title": "T-CODE MASTER", "parent": "", "folders": ["T_CODE"], "file": NAV_XLSM,
     "sheets": [{"sheet": "03-T-CODE MASTER ", "hdr": [5], "first": 7, "key": "REPORT NAME",
                 "kpi": [C("count", "PROCESSES"), C("distinct", "REPORTS", "REPORT NAME"), C("distinct", "SUB DEPARTMENTS", "SUB DEPARTMENT"),
                         C("top", "APPLICATION", "APPLICATION NAME"), C("top", "PROCESS TYPE", "PROCESS TYPE")]}]},
    {"code": "scm-logops-yes-no", "title": "YES-NO (LOG KRA)", "parent": "", "folders": ["Y/N"], "file": NAV_XLSM,
     "sheets": [{"sheet": "YES-NO", "hdr": [5, 6], "first": 8, "key": "KRA",
                 "kpi": [C("count", "KRAS"), C("distinct", "EMPLOYEES", "E-CODE"), C("distinct", "DESIGNATIONS", "DESG"),
                         C("top", "TASK TYPE", "TASK TYPE"), C("top", "FREQUENCY", "DAYS>FREQ")]}]},
    # 17-Dec-2026 (V64150: "I NEED THE FRK-CLA HR INSIDE THE SCM > SCM > LOG-OPS > HR FOLDER"): the Farrukh Nagar CLA team.
    # 21-Dec-2026 (V64150): "FRK-CLA HIERARCHY TO CLA HIERARCHY", "combine both FRK-CLA HIERARCHY, KOL-CLA HIERARCHY as two tab DW01,
    # DH24", "add the DW01 hierarchy data" (the Kolkata file given, its RDC-KOL sheet) and "delete blank ecode rows" (the open LOADER /
    # DOCK FEEDER / SCANNER positions: "key" E-CODE). A new code, so the old scm-logops-frk-cla-hr page / library entry are replaced
    # (scm_masters.ALIASES, deploy/remove_scm_logops_folders.sql). Both files are copies on V64150's Desktop (the files given).
    {"code": "scm-logops-cla-hr", "title": "CLA HIERARCHY", "parent": "", "folders": ["HR"], "file": DC_SCM_HIER_XLSX,
     # "renumber" (21-Dec-2026, V64150: "FIX THE SL NO, IN THIS REPORT CLA HIERARCHY"): S NO. 1, 2, 3 ... per tab - the Excel's restarts
     # per group, jumps where the blank E-CODE rows were dropped, and DW01's #REF! errors; "rank" (same day: "THE DESIGNATION HIERARCHY
     # SERIAL NO. WILL BE AS PER THAT"): rows in the designation hierarchy's order first (CLA_RANK), then numbered
     "sheets": [{"sheet": s, "tab": dc, "hdr": [1], "first": 2, "key": "E-CODE", "renumber": "S NO.", "rank": ("DESIGNATION", CLA_RANK),
                 "kpi": [C("count", "EMPLOYEES"), C("distinct", "DESIGNATIONS", "DESIGNATION"),
                         C("eq", "SHIFT-1", "SHIFT", "SHIFT-1"), C("eq", "SHIFT-2", "SHIFT", "SHIFT-2")], **extra}
                for s, dc, extra in (("RDC-KOL", "DW01", {"file": DC_SCM_HIER_KOL_XLSX}), ("FRK-CLA HR", "DH24", {}))]},
    # 24-Dec-2026 (V64150: "check this excel ...00-LOGISTICS\00-CENTRAL\07-HR\LOG-HO SEAT MASTER.xlsx - create a report in this folder
    # SCM, SCM > LOG-OPS > HR - upload the excel data to snowflake then prepare report"): the HO seat master, laid out as the DC seat
    # masters (EMPLOYE SEAT MASTER): headings rows 4-5, row 6 a "--" spacer, data from row 7. Key E-CODE, not SEAT ID: two people
    # (BABLU, KARAN) have no seat yet. Its own table.
    {"code": "scm-logops-ho-seat-master", "title": "HO SEAT MASTER", "parent": "", "folders": ["HR"], "file": LOG_HO_SEAT_XLSX, "order": 20,
     "sheets": [{"sheet": "HO Seat Master-", "tab": "HO", "hdr": [4, 5], "first": 7, "key": "EMPLOYEE DETAILS>E-CODE",
                 "table": "SCM_LOGOPS_HR_HO_SEAT_MASTER", "rename": {"-": "KPI"},   # KPI's row-5 cell is "-"
                 "kpi": [C("count", "EMPLOYEES"), C("nonblank", "SEATS ALLOTTED", "SEAT ID"),
                         C("distinct", "SUB DEPARTMENTS", "SUB DEPARTMENT>SUB-DEP 1"), C("top", "HO LOC", "HO LOC>NAME"),
                         C("top", "DESIGNATION", "DESIGNATION>NAME")]}]},
    # 17-Dec-2026 (V64150: "I NEED MAKER CHECKER REPORT IN V2PULSE INSIDE THE FOLDER SCM, SCM RDC-OPS > MAKER/CHECKER"): the RDC-OPS
    # mother dashboard's MAKER-CHECKER sheet (HO, RDC-WAZ, RDC-KOL). Not in Snowflake before: PULSE.MKCK_SCM (MAKER CHECKER.xlsx) has
    # 37 of its 214 processes, in 10 columns. Headings: row 2 = the MAKER / CHECKER / FUNCTION OWNER / SUPER OWNER bands, row 3 = names.
    {"code": "scm-rdcops-maker-checker", "title": "MAKER-CHECKER (RDC-OPS)", "area": "RDC-OPS", "parent": "", "folders": ["MAKER/CHECKER"],
     "file": RDC_MOTHER_XLSX,
     "sheets": [{"sheet": "MAKER-CHECKER", "hdr": [2, 3], "first": 5, "key": "SUBJECT",
                 "kpi": [C("count", "PROCESSES"), C("distinct", "SUBJECTS", "SUBJECT"), C("eq", "DONE", "STATUS", "DONE"),
                         C("eq", "PENDING", "STATUS", "PENDING"), C("top", "LOCATION", "USER ID OWNER.*LOCATION")]}]},
    # 30-Dec-2026 (V64150: "i need the maker checker sheet in v2pulse inside this folder SCM > SCM > HUB OPS > MAKER/CHECKER"): the hub
    # mother dashboard's sheet, 23 reports, laid out as the RDC-OPS one. Row 2 = the MAKER / CHECKER / REVIEWER-1 / REVIEWER-2 bands,
    # row 3 = names, row 4 a spacer, data from row 5.
    {"code": "scm-hubops-maker-checker", "title": "MAKER-CHECKER (HUB OPS)", "area": "HUB OPS", "parent": "", "folders": ["MAKER/CHECKER"],
     "file": HUB_MOTHER_XLSX,
     "sheets": [{"sheet": "MAKER - CHECKER - REVIEWER -Y&N", "tab": "MAKER-CHECKER", "hdr": [2, 3], "first": 5, "key": "PROCESS NAME",
                 "kpi": [C("count", "REPORTS"), C("distinct", "SUBJECTS", "SUBJECT"), C("eq", "SAP", "APPLICATION NAME", "SAP"),
                         C("eq", "EXCEL", "APPLICATION NAME", "EXCEL"), C("eq", "V2 PARIVAR", "APPLICATION NAME", "V2 PARIVAR")]}]},
    # 17-Dec-2026 (V64150: "in this excel ... i need yes-no report inside the SCM, SCM RDC-OPS > Y/N folder"): the same workbook's
    # YES-NO sheet = the DAILY KRA list (LOC / EMP NAME / E-CODE / dept / task / frequency / day), 366 tasks of the Farrukh Nagar, Kolkata
    # and HO teams. Row 1 = "DAILY KRA", row 3 = headings, data from row 5. EMPLOYEES counts names: one E-CODE is on two people in the Excel
    # (V2S032 = ALOK KUMAR MISHRA and AMIT KUMAR, V25152 = SACHIN and GAUTAM KR.SINGH ...).
    {"code": "scm-rdcops-yes-no", "title": "YES-NO (RDC-OPS DAILY KRA)", "area": "RDC-OPS", "parent": "", "folders": ["Y/N"],
     "file": RDC_MOTHER_XLSX,
     "sheets": [{"sheet": "YES-NO", "hdr": [3], "first": 5, "key": "Title",
                 "kpi": [C("count", "TASKS"), C("distinct", "EMPLOYEES", "EMP NAME"), C("distinct", "LOCATIONS", "LOC"),
                         C("eq", "DAILY", "Frequency", "DAILY"), C("eq", "WEEKLY", "Frequency", "WEEKLY"),
                         C("top", "SUB DEPARTMENT", "Sub Department")]}]},

    # 21-Dec-2026 (V64150: "IN THIS EXCEL ... UPDATED RDC-OPS MOTHERDASHBOARD_.xlsx I NEED THE T-CODE MASTER SHEET REPORT INSIDE THE
    # SCM, SCM, RDC-OPS, T_CODE FOLDER - LOAD THE EXCEL DATA TO SNOWFLAKE AND THEN MAKE REPORT"): the copy on V64150's Desktop (the file
    # given). Row 1 = the sheet's title, row 2 = headings, row 3 blank, data from row 4: 192 processes (RDC-WAZ 96, RDC-KOL 96). Its own
    # table. PROCESS TYPE / S.NO / NAME are hidden in the Excel: hidden here too (scm_masters.DEFAULT_HIDE).
    {"code": "scm-rdcops-tcode-master", "title": "T-CODE MASTER (RDC-OPS)", "area": "RDC-OPS", "parent": "", "folders": ["T_CODE"],
     "file": r"C:\Users\V64150\Desktop\UPDATED RDC-OPS MOTHERDASHBOARD_.xlsx",
     "sheets": [{"sheet": "T-CODE MASTER ", "tab": "T-CODE MASTER", "hdr": [2], "first": 4, "key": "SUBJECT", "table": "SCM_RDC_TCODE_MASTER",
                 "kpi": [C("count", "PROCESSES"), C("distinct", "SUBJECTS", "SUBJECT"), C("distinct", "T-CODES", "T-CODE"),
                         C("eq", "SAP", "APPLICATION NAME", "SAP"), C("eq", "MANUAL", "APPLICATION NAME", "MANUAL")]}]},
    # 21-Dec-2026 (V64150, the RDC-OPS mother dashboard's PROJECT-TRACKER sheet: "I THINK ALREADY IN SNOWFLAKE BECAUSE IT COMING FROM
    # KARMA" - "USE KARMA SNOWFLAKE TABLE, PUT IN RDC-OPS PROJECT FOLDER"): the Karma app's projects as they are (KARMA.PROJECTS_REPORT,
    # refreshed daily 04:00 IST), DEPT SCM / DC OPS, a tab per Karma TAB (ACTIVE / COMPLETED), newest first. 21 of the sheet's 33
    # projects are in Karma; the other 12 are only in the Excel.
    # (its folder PROJECT was renamed PROJECT-TRACKER in the library on 21-Dec-2026, 09:41 IST)
    {"code": "scm-rdcops-project-tracker", "title": "PROJECT TRACKER", "area": "RDC-OPS", "parent": "", "folders": ["PROJECT-TRACKER"],
     "file": "Snowflake V2RETAIL.KARMA.PROJECTS_REPORT (Karma app)", "sf": True,
     "sheets": [{"tab": tab, "sf_table": "V2RETAIL.KARMA.PROJECTS_REPORT", "skip": ["TAB"], "order_col": "CREATED", "order_dir": "DESC",
                 "ref_col": "UPDATED_AT", "where": [{"col": "DEPT", "in": ["SCM", "DC OPS"]}, {"col": "TAB", "in": [tab]}], "kpi": kpi}
                # (no AVG PROGRESS card on ACTIVE: Karma has no progress / tasks on any open SCM project yet - it read 0)
                for tab, kpi in (("ACTIVE", [C("count", "PROJECTS"), C("eq", "IN ACTIVE STATUS", "STATUS", "ACTIVE"),
                                             C("eq", "WIP", "STATUS", "WIP"), C("eq", "PLANNING", "STATUS", "PLANNING"),
                                             C("eq", "ON HOLD", "STATUS", "ON_HOLD")]),
                                 ("COMPLETED", [C("count", "PROJECTS"), C("distinct", "OWNERS", "OWNER"), C("distinct", "MODULES", "MODULE"),
                                                C("sum", "TASKS DONE", "TASKS_DONE")]))]},
    # 21-Dec-2026 (V64150: UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx, "All Planned Blocks": "I NEED EACH DEPARTMENT WISE REPORT" -
    # "ADD THE EXCEL DATA TO SNOWFLAKE AND THEN PREPARE REPORT" - "INSIDE THIS FOLDER Retail Support, Y/N"): the sheet is loaded by
    # load_rs_kra.py into PULSE.RS_KRA_PLANNED_BLOCKS; here one report per DEPARTMENT on it (RS_KRA below the list). Not in the SCM
    # tree: "tree" reports are left out of add_scm_master_reports.sql and filed by deploy/add_rs_kra_reports.sql.
    # 17-Dec-2026 (V64150, the DC-OPS HR folders; "for seat master only dw01 and dh24"): one report per workbook in
    # SCM > RDC-OPS > MASTER > HR ("all the above hr reports will be in this folder"; first filed in RDC-OPS > HR, taken out of it by
    # deploy/move_scm_rdcops_hr_reports.sql), the report names V64150 gave. Only the visible data sheets (the Excel's hidden / helper sheets are left out).
    # Each sheet is its own Snowflake table ("table", load_tables).
    # EMPLOYE SEAT MASTER: "for seat master only dw01 and dh24" - the two DC seat masters as tabs of one report.
    {"code": "scm-rdcops-seat-master", "title": "EMPLOYE SEAT MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["HR"],
     "file": SEAT_DIR + r"\DW01 SEAT MASTER.xlsx", "order": 10,
     # DW01: the ACTIVE sheet only (17-Dec-2026, V64150: "remove the dw01 left and keep the dw01 active only and name it as DW01")
     "sheets": [{"sheet": "ACTIVE", "tab": "DW01", "hdr": [3, 4], "first": 6, "key": "SEAT ID", "table": "SCM_RDC_HR_SEAT_MASTER_DW01_ACTIVE",
                 "kpi": [C("count", "SEATS"), C("distinct", "EMPLOYEES", "EMPLOYEE DETAILS>E-CODE"),
                         C("eq", "VACANT", "EMPLOYEE DETAILS>NAME", "VACANT"), C("distinct", "DEPARTMENTS", "DEPARTMENT DETAILS>NAME"),
                         C("top", "SEAT LEVEL", "SEAT LEVEL>LEVEL")]}]
     # DH24: the one visible seat sheet; row 6 is a "---" spacer row
     + [{"sheet": "SEAT MASTER UPDATED-DC", "tab": "DH24", "file": SEAT_DIR + r"\DH24 SEAT MASTER.xlsx", "hdr": [4, 5], "first": 7,
         "key": "SEAT ID", "table": "SCM_RDC_HR_SEAT_MASTER_DH24",
         "kpi": [C("count", "SEATS"), C("distinct", "EMPLOYEES", "EMPLOYEE DETAILS>E-CODE"),
                 C("eq", "VACANT", "EMPLOYEE DETAILS>NAME", "VACANT"), C("distinct", "DEPARTMENTS", "DEPARTMENT DETAILS>NAME"),
                 C("top", "SEAT LEVEL", "SEAT LEVEL>LEVEL")]}]},
    # Personal data left out ("drop", V64150: "leave them out"): D.O.B, bank name, IFSC, A/C no., UAN, PF, ESI, PAN, Aadhaar - and
    # column D, an unheaded copy of E.CODE (it takes the PART-A band's name). The hidden LEFT EMP sheet has no rows.
    # 17-Dec-2026 (V64150: "also the dw01 datas ... all reports will have 2 tabs dw01 and dh24"): DW01 = the Kolkata DC's file
    # (KOL_HR), first; DH24 = the Wazirpur one. Kolkata's FOODING and CONVEYANCE files are Wazirpur copies (DH24 rows) - those stay DH24.
    # DW01: the Kolkata file's ACTIVE EMP sheet only (V64150: "remove the dw01 left and keep the dw01 active only and name it as DW01")
    {"code": "scm-rdcops-rdc-employee-master", "title": "RDC EMPLOYEE MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["HR"],
     "file": WAZ_HR + r"\09. RDC EMPLOYEE MASTER\EMPLOYEE MASTER- WAZIRPUR DC.xlsx", "order": 20,
     "sheets": [{"sheet": "ACTIVE EMP", "tab": "DW01", "file": KOL_HR + r"\04. EMPLOYE SEAT MASTER\EMPLOYEE MASTER- KOLKATA DC.xlsx",
                 "hdr": [2, 3], "first": 4, "key": "E\\.CODE", "table": "SCM_RDC_HR_EMPLOYEE_MASTER_DW01_ACTIVE",
                 "drop": EMP_PERSONAL, "dates": "JOINING DATE|LAST DAY OF WORKING", "kpi": EMP_KPI},
                {"sheet": "ACTIVE EMP", "tab": "DH24", "hdr": [2, 3], "first": 6, "key": "E\\.CODE", "table": "SCM_RDC_HR_EMPLOYEE_MASTER_DH24",
                 "drop": EMP_PERSONAL, "dates": "JOINING DATE|LAST DAY OF WORKING", "kpi": EMP_KPI}]},
    {"code": "scm-rdcops-contract-vendor-master", "title": "CONTRACT VENDOR MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["HR"], "file": DC_HR_JUL26 + r"\02. CONTRACT VENDOR MASTER\VENDOR MASTER.xlsx", "order": 30,
     "sheets": [{"sheet": "VENDOR DETAILS", "tab": "DW01", "file": KOL_HR + r"\02. CONTRACT VENDOR MASTER\CONTRACTOR VENDOR MASTER UPDATED.xlsx",
                 "hdr": [2, 3], "first": 4, "key": "VENDOR NAME", "dates": "AGREEMENT .*DATE", "table": "SCM_RDC_HR_CONTRACT_VENDOR_MASTER_DW01",
                 "kpi": VENDOR_KPI},
                {"sheet": "Sheet1", "tab": "DH24", "hdr": [2, 3], "first": 5, "key": "VENDOR NAME", "dates": "AGREEMENT .*DATE",
                 "table": "SCM_RDC_HR_CONTRACT_VENDOR_MASTER", "kpi": VENDOR_KPI}]},
    {"code": "scm-rdcops-fooding-master", "title": "FOODING- VENDOR MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["HR"],
     "file": WAZ_HR + r"\06. FOODING MASTER\FOODING MASTER.xlsx", "order": 40,
     "sheets": [{"sheet": "FOODING VENDOR MASTER", "hdr": [2], "first": 4, "key": "VENDOR NAME", "table": "SCM_RDC_HR_FOODING_VENDOR_MASTER",
                 "kpi": [C("count", "RATES"), C("distinct", "VENDORS", "VENDOR NAME"), C("top", "MEAL TYPE", "MEAL TYPE"),
                         C("avg_inr", "AVG RATE", "RATE IN RS")]}]},
    {"code": "scm-rdcops-mp-salary-structure", "title": "MP SALARY STRUCTURE MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["HR"],
     "file": DC_HR_JUL26 + r"\15-MP SALARY STRUCTURE\NEW SALARY STRUCTURE (2) (6).xlsx", "order": 50,
     # DW01: Kolkata's SALARY STRUCTURE.xlsx (Apr-2026) - a pay card per category side by side, one row each here; the folder's
     # MANPOWER SALARY STRUCTURE MASTER.xlsx is the Wazirpur sheet (DH24 rows)
     "sheets": [{"sheet": "Sheet1", "tab": "DW01", "mode": "cards", "file": KOL_HR + r"\10- MANPOWER SALARY STRUCTURE MASTER\SALARY STRUCTURE.xlsx",
                 "band_row": 1, "name_row": 2, "first": 3, "band_name": "COMPLIANCE", "card_name": "MANPOWER CATEGORY",
                 "table": "SCM_RDC_HR_MP_SALARY_STRUCTURE_DW01",
                 "kpi": [C("count", "STRUCTURES"), C("avg_inr", "AVG GROSS", "GROSS"), C("avg_inr", "AVG IN HAND", "INHAND"),
                         C("avg_inr", "AVG CTC", "CTC")]},
                {"sheet": "Sheet1", "tab": "DH24", "hdr": [5, 6], "first": 7, "key": "MP GRADE", "table": "SCM_RDC_HR_MP_SALARY_STRUCTURE",
                 "kpi": [C("count", "MP GRADES"), C("avg_inr", "AVG GROSS SALARY", "GROSS SALARY"),
                         C("max", "MAX OT / HOUR", "OT\\.PER/HOUR")]}]},
    # CONVEYANCE MASTER: the folder's two workbooks as two tabs - the vendor / invoice master and the list of who uses the autos.
    {"code": "scm-rdcops-conveyance-master", "title": "CONVEYANCE MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["HR"],
     "file": WAZ_HR + r"\03. CONVEYANCE MASTER\CONVAYENCE MASTER.xlsx", "order": 60,
     "sheets": [{"sheet": "Sheet1", "tab": "CONVEYANCE MASTER", "hdr": [2, 3], "first": 5, "key": "VENDOR NAME",
                 "table": "SCM_RDC_HR_CONVEYANCE_MASTER",
                 "kpi": [C("count", "LINES"), C("distinct", "VENDORS", "VENDOR NAME"), C("sum", "VEHICLES", "NO\\. OF VEH"),
                         C("sum", "ACT PASSENGERS", "ACT PASSANGER"), C("sum_inr", "NET AMT PAYABLE", "NET AMT PAYABLE")]},
                {"sheet": "DETAILS", "tab": "AUTO CONVEYANCE MANPOWER", "file": WAZ_HR + r"\03. CONVEYANCE MASTER\AUTO CONVEYANCE MANPOWER DETAILS.xlsx",
                 "hdr": [1], "first": 3, "key": "EMP\\.CODE", "table": "SCM_RDC_HR_AUTO_CONVEYANCE_MANPOWER",
                 "kpi": [C("count", "MANPOWER"), C("distinct", "VENDORS", "VENDOR NAME"), C("distinct", "DEPARTMENTS", "DEPT"),
                         C("top", "VENDOR", "VENDOR NAME")]}]},
    {"code": "scm-rdcops-incentive-master", "title": "INCENTIVE STRUCTURE MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["HR"],
     "file": WAZ_HR + r"\07. INCENTIVE PLAN MASTER\DC INCENTIVE PLAN MASTER.xlsx", "order": 70,
     # DW01: Kolkata's copy of the plan (approved by the Kolkata DC head; its DC CODE column still says DH24, as in the Excel)
     "sheets": [{"sheet": "Sheet1", "tab": dc, "hdr": [2, 3], "first": 5, "key": "INCENTIVE PLAN NAM.*",
                 "dates": "EFFECTIVE FROM|EFFECTIVE TO", "table": "SCM_RDC_HR_INCENTIVE_PLAN_MASTER" + sfx,
                 "kpi": [C("count", "LINES"), C("distinct", "INCENTIVE PLANS", "INCENTIVE SR NO"), C("eq", "ACTIVE", "STATUS", "ACTIVE"),
                         C("eq", "INACTIVE", "STATUS", "INACTIVE"), C("top", "KPI TYPE", "KPI TYPE")], **extra}
                for dc, sfx, extra in (("DW01", "_DW01", {"file": KOL_HR + r"\07. INCENTIVE PLAN MASTER\DC INCENTIVE PLAN MASTER.xlsx"}),
                                       ("DH24", "", {}))]},

    # 17-Dec-2026 (V64150: the Wazirpur 07-MASTER\02-CENTRAL asset masters - "only create those table in snowflake whose you can
    # understand ... only pick the latest files ... first create the snowflake tables then ask me for reports"); the reports then in
    # SCM > RDC-OPS > MASTER > CENTRAL (V64150's answer; DC LAYOUT "skip it"). Left out: TVS PRINTER (empty folder), BORA SEWING / CRATE / PALLET / PICKING TROLLEY / HPT JACK /
    # FAN-COOLER (blank templates: only the example row), TAFETA STITCHING (folder 10 a template, folder 18's newer file is the IT
    # assets list, not the machines), DC LAYOUT (PDF drawings). The checklist / schedule sheets of HHT and DESKTOP are left out.
    # 17-Dec-2026 (V64150: "also the dw01 datas ... all reports will have 2 tabs dw01 and dh24"): a DW01 tab (the Kolkata DC's
    # 07-MASTER\02-CENTRAL file, KOL_CENTRAL) first, then DH24. TVS PRINTER, BORA SEWING MACHINE, HPT/WEIGHING JACK, PALLET,
    # PICKING/HELPER TROLLEY and FAN/COOLER have DW01 data only (their DH24 files are the blank templates). CRATE and TAFETA are
    # templates at both DCs (only the example row) and DC LAYOUT is a PDF - not loaded. Orders follow V64150's list.
    {"code": "scm-rdcops-hht-master", "title": "HHT MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": WAZ_CENTRAL + r"\02- HHT MASTER\Copy of HHT MASTER.xlsx", "order": 10,   # newer (16-Sep) than HHT MASTER.xlsx (21-Aug)
     "sheets": [{"sheet": sh, "tab": dc, "hdr": hdr, "first": first, "key": "Device ID", "table": "SCM_RDC_CENTRAL_HHT_MASTER" + sfx,
                 "dates": "Purchase Date|Warranty Expiry|Last Service Date|Next Service Due",
                 "kpi": [C("count", "HHTS"), C("eq", "ACTIVE", "Status", "ACTIVE"), C("eq", "NOT ACTIVE", "Status", "NOT ACTIVE"),
                         C("top", "MODEL", "Brand/Model"), C("avg", "AVG BATTERY HEALTH", "Battery Health \\(%\\)")], **extra}
                for dc, sh, hdr, first, sfx, extra in (
                    ("DW01", "HHT MASTER", [1], 2, "_DW01", {"file": KOL_CENTRAL + r"\03- HHT MASTER\HHT MASTER.xlsx"}),
                    ("DH24", "HHT Master", [3], 5, "", {}),
                    # 22-Dec-2026 (V64150: "this is our new dc ... add this dc"): the Bangalore DC, DK04; its workbook's other
                    # sheet (Barcord printer master) is not part of this report
                    ("DK04", "HHT master", [3], 5, "_DK04", {"file": BLR_HHT_XLSX}))]},
    {"code": "scm-rdcops-tvs-printer-master", "title": "TVS PRINTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": KOL_CENTRAL + r"\10-TVS PRINTER MASTER\TVS PRINTER.xlsx", "order": 12,
     # the TVS sheet; the Toshiba sheet next to it is an older copy of BARCODE PRINTER MASTER's
     "sheets": [{"sheet": "TVS Mobile printer Kolkata DC", "tab": "DW01", "hdr": [1], "first": 2, "key": "Serial Number",
                 "table": "SCM_RDC_CENTRAL_TVS_PRINTER_MASTER_DW01",
                 "kpi": [C("count", "PRINTERS"), C("eq", "DEPLOYED", "Status", "DEPLOYED"), C("top", "MODEL", "Model"),
                         C("top", "DEPARTMENT", "Remarks")]}]},
    # folder 14 (25-Aug); 09-HANDY BORA STITCHING MACHINE MASTER holds an older version of the same list
    {"code": "scm-rdcops-bora-sewing-machine-master", "title": "BORA SEWING MACHINE", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": KOL_CENTRAL + r"\14-SEWING MACHINE MASTER\BORA SEWING MACHINE MASTER.xlsx", "order": 14,
     "sheets": [{"sheet": "BORA SEWING MACHINE MASTER", "tab": "DW01", "hdr": [3], "first": 4, "key": "Mchine Type",
                 "table": "SCM_RDC_CENTRAL_BORA_SEWING_MACHINE_MASTER_DW01",
                 "kpi": [C("count", "LINES"), C("sum", "MACHINES", "Qty"), C("eq", "IN USE", "Status", "IN USE"),
                         C("top", "MACHINE TYPE", "Mchine Type")]}]},
    # DW01: Kolkata has a desktop sheet only (no laptops). DH24: the DESKTOP and LAPTOP sheets in one tab (V64150: "merge the DH24
    # DESKTOP DH24 LAPTOP into one DH24 DESKTOP"; same columns, Device Type tells them apart)
    {"code": "scm-rdcops-desktop-laptop-master", "title": "DESKTOP/LAPTOP MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": DC_IT_DESKTOP, "order": 20,
     "sheets": [{"sheet": sh, "tab": tab, "hdr": hdr, "first": first, "key": "Asset Tag/ID", "table": table,
                 "dates": "Purchase Date|Warranty Expiry",
                 "kpi": [C("count", "DEVICES"), C("distinct", "DEPARTMENTS", "Assigned To/Dept"), C("top", "DEVICE TYPE", "Device Type"),
                         C("top", "OS", "OS Installed"), C("top", "RAM", "RAM \\(GB\\)")], **extra}
                for tab, sh, hdr, first, table, extra in (
                    ("DW01", "DC KOLKATA DESKTOP", [2], 3, "SCM_RDC_CENTRAL_DESKTOP_MASTER_DW01",
                     {"file": KOL_CENTRAL + r"\07- DESKTOP MASTER\DESKTOP MASTER.xlsx"}),
                    ("DH24", "DESKTOP MASTER", [3], 5, "SCM_RDC_CENTRAL_DESKTOP_MASTER", {"also": ["LAPTOP MASTER"]}))]},
    # DH24: the workbook is called BARCODE PRINTER MASTER, its one sheet lists the barcode SCANNERS; DW01: the visible Toshiba printer
    # sheet (the TVS / HP printer / schedule sheets are hidden)
    {"code": "scm-rdcops-barcode-printer-master", "title": "BARCODE PRINTER MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": WAZ_CENTRAL + r"\03- BARCODE PRINTER MASTER\BARCODE PRINTER MASTER.xlsx", "order": 30,
     "sheets": [{"sheet": "Toshiba printer Kolkata DC", "tab": "DW01", "file": KOL_CENTRAL + r"\05- BARCODE PRINTER MASTER\BARCODE PRINTER MASTER.xlsx",
                 "hdr": [1], "first": 2, "key": "Printer Asset ID", "table": "SCM_RDC_CENTRAL_BARCODE_PRINTER_MASTER_DW01",
                 "dates": "Purchase Date|Warranty Expiry|Last Service Date|Next Service Due",
                 "kpi": [C("count", "PRINTERS"), C("eq", "ACTIVE", "Status", "ACTIVE"), C("eq", "FAULTY", "Status", "FAULTY"),
                         C("distinct", "DEPARTMENTS", "Assigned To/Dept"), C("top", "MODEL", "Printer Model")]},
                {"sheet": "BARCODE SCANNER", "tab": "DH24", "hdr": [1], "first": 2, "key": "BARCODE SCANNER AS.*",
                 "table": "SCM_RDC_CENTRAL_BARCODE_SCANNER_MASTER",
                 "kpi": [C("count", "SCANNERS"), C("eq", "ACTIVE", "Status", "ACTIVE"), C("distinct", "DEPARTMENTS", "Assigned To/Dept"),
                         C("top", "MODEL", "SCANNER Model")]}]},
    {"code": "scm-rdcops-cctv-master", "title": "CCTV CAMERA MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": WAZ_CENTRAL + r"\05-CCTV CAMERA MASTER\CCTV CAMERA MASTER.xlsx", "order": 40,   # the folder's file, not 00-OLD
     "sheets": [{"sheet": "CCTV & Security Devices", "tab": "DW01", "file": KOL_CENTRAL + r"\02-CCTV CAMERA MASTER\CCTV CAMERA MASTER.xlsx",
                 "hdr": [3], "first": 4, "key": "IP Address", "table": "SCM_RDC_CENTRAL_CCTV_MASTER_DW01",
                 "kpi": [C("count", "DEVICES"), C("top", "BRAND", "Brand"), C("top", "STATUS", "Status")]},
                {"sheet": "CCTV & Security Devices", "tab": "DH24", "hdr": [3], "first": 5, "key": "IP Address",
                 "table": "SCM_RDC_CENTRAL_CCTV_MASTER",
                 "kpi": [C("count", "DEVICES"), C("eq", "RUNNING", "Status", "RUN")]}]},
    # the visible sheet; the hidden dept-mapping / service-log sheets hold only Wazirpur example rows
    {"code": "scm-rdcops-hpt-jack-master", "title": "HPT/WEIGHING JACK MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": KOL_CENTRAL + r"\11- HPT JACK MASTER\HPT JACK MASTER.xlsx", "order": 45,
     "sheets": [{"sheet": "HPT Jack Master", "tab": "DW01", "hdr": [3], "first": 4, "key": "Asset ID", "table": "SCM_RDC_CENTRAL_HPT_JACK_MASTER_DW01",
                 "kpi": [C("count", "LINES"), C("eq", "WITH WEIGHING SCALE", "With Weighing Scale", "YES"),
                         C("top", "DEPARTMENT", "Department Using"), C("top", "STATUS", "Operational Status")]}]},
    # REACH TRUCK MASTER (OWN/RENTED): the newest file in each folder - FORKLIFT MASTER DW01 / DH24 (30-Jul, the real MHE lists);
    # REACHTRUCK MASTER.xlsx (Dec-2025) is a template with example rows.
    {"code": "scm-rdcops-reach-truck-master", "title": "REACH TRUCK MASTER (OWN/RENTED)", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": WAZ_CENTRAL + r"\17- REACH TRUCK MASTER (OWM\FORKLIFT MASTER DH24.xlsx", "order": 50,
     "sheets": [{"sheet": sh, "tab": dc, "hdr": [2], "first": 3, "key": "MODEL No", "table": "SCM_RDC_CENTRAL_MHE_MASTER" + sfx,
                 "kpi": [C("count", "MHE"), C("top", "BRAND", "MHE BRAND NAME"), C("top", "DEPARTMENT", "DEPARTMENT")], **extra}
                for dc, sh, sfx, extra in (
                    ("DW01", "JULY-26", "_DW01", {"file": KOL_CENTRAL + r"\17- REACH TRUCK MASTER (OWM\FORKLIFT MASTER DW01.xlsx"}),
                    ("DH24", "Sheet1", "", {}))]},
    # PALLET MASTER.xlsb (values only: no heading colours)
    {"code": "scm-rdcops-pallet-master", "title": "PALLET MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": KOL_CENTRAL + r"\13- PALLET MASTER\PALLET MASTER.xlsb", "order": 55,
     "sheets": [{"sheet": "PALLET MASTER", "tab": "DW01", "hdr": [3], "first": 4, "key": "Current Location",
                 "table": "SCM_RDC_CENTRAL_PALLET_MASTER_DW01",
                 "kpi": [C("count", "LINES"), C("sum", "PALLETS", "Quantity"), C("top", "LOCATION", "Current Location"),
                         C("top", "STATUS", "Status")]}]},
    # the NEW ARTICALE 2025 sheet; Sheet1 / Sheet2 (a few loose article lists, Sheet2 without headings) are left out
    {"code": "scm-rdcops-consumable-item-master", "title": "CONSUMABLE ITEM MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": WAZ_CENTRAL + r"\04-CONSUMABLE ITEM MASTER\03-CONSUMABLE ITEM MASTER.xlsx", "order": 60,
     # column G has no heading; one row's note in it ("STOCK NOT AVAILABLE"). Kolkata's file is the same company article list (same
     # rows, same date) as Wazirpur's.
     "sheets": [{"sheet": "NEW ARTICALE 2025", "tab": dc, "hdr": [3], "first": first, "key": "ARTICLE", "rename": {"G": "NOTE"},
                 "table": "SCM_RDC_CENTRAL_CONSUMABLE_ITEM_MASTER" + sfx,
                 "kpi": [C("count", "ITEMS"), C("distinct", "ITEM NAMES", "ITEM NAME"), C("top", "UNIT", "UNIT"),
                         C("avg_inr", "AVG RATE", "RATE")], **extra}
                for dc, first, sfx, extra in (
                    ("DW01", 4, "_DW01", {"file": KOL_CENTRAL + r"\04-CONSUMABLE ITEM MASTER\CONSUMABLE ITEM MASTER.xlsx"}),
                    ("DH24", 5, "", {}))]},
    {"code": "scm-rdcops-picking-trolley-master", "title": "PICKING/HELPER TROLLEY MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["CENTRAL"], "file": KOL_CENTRAL + r"\15- PICKING TROLLEY MASTER\PICKING TROLLEY MASTER.xlsx", "order": 65,
     "sheets": [{"sheet": "PICKING TROLLEY MASTER", "tab": "DW01", "hdr": [3], "first": 4, "key": "Trolley ID",
                 "table": "SCM_RDC_CENTRAL_PICKING_TROLLEY_MASTER_DW01",
                 "kpi": [C("count", "TROLLEYS"), C("sum", "QTY", "Qty"), C("eq", "IN USE", "Status", "IN USE"),
                         C("top", "TYPE", "Trolley Type"), C("top", "LOCATION", "Current Location")]}]},
    # folder 19 (16-Sep, with Fan IDs); 08-FAN INSTALLATION MASTER holds the older version of the same list
    {"code": "scm-rdcops-fan-cooler-master", "title": "FAN/COOLER MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": KOL_CENTRAL + r"\19-FAN AND COOLER MASTER\FAN MASTER.xlsx", "order": 70,
     "sheets": [{"sheet": "FAN MASTER", "tab": "DW01", "hdr": [3], "first": 5, "key": "Fan ID", "table": "SCM_RDC_CENTRAL_FAN_COOLER_MASTER_DW01",
                 "kpi": [C("count", "LINES"), C("sum", "UNITS", "QTY"), C("eq", "IN USE", "Status", "IN-USE"),
                         C("eq", "NEED REPAIR", "Remarks", "NEED REPAIR"), C("top", "TYPE", "Fan Type")]}]},
    # 28-Dec-2026 (V64150: "add this excel data into snowflake and create report under SCM > SCM > RDC-OPS > MASTER > CENTRAL"): the scrap
    # buyers' rate per item, all RDCs in one sheet (Kolkata, Bangalore, Farrukhnagar)
    {"code": "scm-rdcops-scrap-rate-master", "title": "RDC SCRAP RATE MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["CENTRAL"],
     "file": r"C:\Users\V64150\Downloads\RDC SCRAP RATE MASTER.xlsx", "order": 75,
     "sheets": [{"sheet": "Sheet1", "tab": "SCRAP RATE MASTER", "hdr": [1], "first": 2, "key": "ITEM", "table": "SCM_RDC_CENTRAL_SCRAP_RATE_MASTER",
                 "kpi": [C("count", "RATES"), C("distinct", "RDC", "RDC"), C("distinct", "VENDORS", "VENDOR NAME"),
                         C("distinct", "ITEMS", "ITEM")]}]},

    # 18-Dec-2026 (V64150, Master-RDC-OPS.xlsx, SUB-DEPT-2 GATE ENTRY / RECEIVING / QUALITY / MSA / INVENTORY / LP/ADMIN: "pick the latest
    # files and upload the excel datas to snowflake first then prepare reports inside SCM > RDC-OPS > MASTER" + the sub-dept's folder).
    # The paths are the Excel's PATH column; DW01 (Kolkata) tab first, then DH24 (Wazirpur), as the HR / CENTRAL reports. Only the
    # visible data sheets. A "*" file = the newest file in that folder (_latest): the daily WEIGHT-QC-RPT and the MDM vendor master.
    # Not loaded: ARTICLE MASTER (four workbooks, ~600 MB - read from GOLD.RPT_ARTMST_* instead, scm-rdcops-article-master), DC OPENING CLOSING CHECKLIST
    # (a Word document at both DCs), FIRE EXTINGUISHER DH24 (Wazirpur's folder 05 is empty).
    # GATE ENTRY - INWARD TRANSPORTER VEND MASTER: the visible INWARD RATES OTHER VENDORS sheet (the active-rate / comparison sheets are
    # hidden). The Excel's Kolkata path (\04 - LOGISTICS\02 - INBOUND\...) does not exist; Kolkata's own 07-MASTER\03-GATE ENTRY file is used.
    {"code": "scm-rdcops-inward-tpt-vend-master", "title": "INWARD TRANSPORTER VEND MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["GATE ENTRY"], "file": WAZ_GATE + r"\02. INWARD TRANSPORTER VEND MASTER\INWARD TRANSPORTER VEND MASTER.xlsx", "order": 10,
     "sheets": [{"sheet": "INWARD RATES OTHER VENDORS", "tab": "DW01", "file": KOL_GATE + r"\02. INWARD TRANSPORTER VEND MASTER\INWARD TRANSPORTER VEND MASTER.xlsx",
                 "hdr": [1], "first": 4, "key": "TPT-NM", "dates": "RATE FINALIZED DT", "table": "SCM_RDC_GE_INWARD_TPT_VEND_MASTER_DW01",
                 "kpi": [C("count", "RATES"), C("distinct", "TRANSPORTERS", "TPT-NM"), C("distinct", "FROM CITIES", "FROM"),
                         C("top", "RATE TYPE", "RATE TYPE.*")]},
                {"sheet": "INWARD RATES OTHER VENDORS", "tab": "DH24", "hdr": [3], "first": 6, "key": "TPT-NM", "dates": "RATE FINALIZED DT",
                 "table": "SCM_RDC_GE_INWARD_TPT_VEND_MASTER",
                 "kpi": [C("count", "RATES"), C("distinct", "TRANSPORTERS", "TPT-NM"), C("eq", "APPROVED", "APPROVAL STATUS", "APPROVED"),
                         C("eq", "ACTIVE", "STATUS", "ACTIVE"), C("top", "RATE TYPE", "RATE TYPE.*")]}]},
    # GATE ENTRY CHECKLIST MASTER: the gate check list (the check points; the Y/N and REMARKS columns are filled in at the gate)
    {"code": "scm-rdcops-gate-entry-checklist", "title": "GATE ENTRY CHECKLIST MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["GATE ENTRY"], "file": WAZ_GATE + r"\05. GATE ENTRY CHECKLIST MASTER\GATE ENTRY CHECK LIST-MASTER.xlsb", "order": 20,
     "sheets": [{"sheet": "Sheet1", "tab": dc, "hdr": [4], "first": 5, "key": "Documentation & Shipment Verification",
                 "rename": {"Documentation & Shipment Verification": "CHECK POINT", "S. NO.": "S.NO"},
                 "table": "SCM_RDC_GE_CHECKLIST" + sfx, "kpi": [C("count", "CHECK POINTS")], **extra}
                for dc, sfx, extra in (("DW01", "_DW01", {"file": DC_KOL + r"\01-GATE ENTRY\11-MASTERS\GATE ENTRY CHECKLIST MASTER\GATE ENTRY CHECK LIST DW01.xlsb"}),
                                       ("DH24", "", {}))]},
    # RECEIVING - ARTICLE WEIGHT MASTER: the central daily WEIGHT-QC-RPT (both DCs; the newest dated file, its visible month sheet)
    {"code": "scm-rdcops-article-weight-master", "title": "ARTICLE WEIGHT MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["RECEIVING"], "file": DC_CENTRAL_RPT + r"\10 CENTRAL MAJ-CAT-WISE-ART-WISE WEIGHT-QC-RPT"
                                                     r"\CENTRAL MAJ-CAT-WISE-ART-WISE WEIGHT-QC-RPT *.xlsx", "order": 10,
     # columns M and R have no heading (a few stray sizes / quantities): left out (18-Dec-2026, V64150: "col m and col r ... not needed")
     # 18-Dec-2026 (V64150): text in capitals ("kids and KIDS showing different") and a tab per DIV
     "sheets": [{"sheet_re": r"[A-Z]{3}-\d{4}", "tab": "ALL DC", "hdr": [3, 4], "first": 7, "key": "GEN ARTICLE", "dates": "DATE",
                 "rename": {"M": "COL M", "R": "COL R"}, "drop": "COL M|COL R", "upper": True, "split": "DIV",
                 "table": "SCM_RDC_RCV_ARTICLE_WEIGHT",
                 "kpi": [C("count", "LINES"), C("distinct", "ARTICLES", "GEN ARTICLE"), C("distinct", "VENDORS", "VENDOR NAME"),
                         C("avg", "AVG WEIGHT / PC (GRM)", "WEIGHT PER PCS\\(GRM\\)"), C("top", "DIVISION", "DIV")]}]},
    # MAJ CAT BIN DENSITY MASTER: the UPDATED sheet (in both DCs' files; per MAJ-CAT carton size and per-carton qty)
    {"code": "scm-rdcops-majcat-bin-density", "title": "MAJ CAT BIN DENSITY MASTER", "area": "RDC-OPS", "parent": "MASTER",
     # 18-Dec-2026 (V64150): one sheet from the user's own copy (7 columns, header row 1, data from row 6), no DC / DIV tabs
     "folders": ["RECEIVING"], "file": r"C:\Users\V64150\Desktop\Copy of MAJ CAT BIN-DENSITY MASTER.xlsx", "order": 20,
     "sheets": [{"sheet": "UPDATED", "tab": "ALL DC", "hdr": [1], "first": 6, "key": "MAJ-CAT", "table": "SCM_RDC_RCV_MAJCAT_BIN_DENSITY",
                 "upper": True,
                 "kpi": [C("count", "MAJ-CATS"), C("distinct", "DIVISIONS", "DIV"), C("avg", "AVG PER CARTON QTY", "PER CARTON QTY"),
                         C("top", "SEGMENT", "SEG")]}]},
    # VENDOR & LOCATION MASTER: the MDM vendor master (both DCs; the newest VENDOR-MASTER-<date>.xlsx in the folder)
    {"code": "scm-rdcops-vendor-location-master", "title": "VENDOR & LOCATION MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["RECEIVING"], "file": r"\\file\0-V2\04-DEPARTMENT\12-MDM\10-MASTERS\05-VENDOR MASTER\VENDOR-MASTER-*.xlsx", "order": 30,
     # the vendors' bank details and PAN are never loaded ("drop", as the RDC EMPLOYEE MASTER's personal columns)
     "sheets": [{"sheet": "VENDOR MASTER", "tab": "ALL DC", "hdr": [3], "first": 5, "key": "VND_CD", "dates": "VND_CR_DT|VND_REQ_DT",
                 "drop": "BANK NAME|ACCOUNT NO|IFSC CODE|PAN NO|ECC PAN NO",
                 # 18-Dec-2026 (V64150): capitals (Ahmedabad / AHMEDABAD were two cities) and a tab per VENDOR TYPE (no DIV column)
                 "upper": True, "split": "VENDOR TYPE",
                 "table": "SCM_RDC_RCV_VENDOR_MASTER",
                 "kpi": [C("count", "VENDORS"), C("eq", "ACTIVE", "VND_STAT", "ACT"), C("eq", "IN-ACTIVE", "VND_STAT", "IN-ACT"),
                         C("distinct", "CITIES", "VND_CITY"), C("top", "STATE", "VND_STATE")]}]},
    # QUALITY - QUALITY CHECKLIST MASTER: ARTICLE QC- CHECKLIST .xls, its QC CHECK LIST sheet (the REPORT / HU sheets are the report notes)
    {"code": "scm-rdcops-quality-checklist", "title": "QUALITY CHECKLIST MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["QUALITY"], "file": DC_CENTRAL_RPT + r"\11-GAP REPORT\4- QUALITY\5.7 QC-CHECK LIST\ARTICLE QC- CHECKLIST- - UPDATED.xls",
     "order": 10,
     "sheets": [{"sheet": "QC CHECK LIST ", "tab": dc, "hdr": [1], "first": 2, "key": "B",
                 "rename": {"QUALITY / CHECK LIST": "S.NO", "B": "CHECK POINT"}, "table": "SCM_RDC_QC_CHECKLIST" + sfx,
                 "kpi": [C("count", "CHECK POINTS")], **extra}
                for dc, sfx, extra in (("DW01", "_DW01", {"file": KOL_MASTER + r"\05-QUALITY\03. QUALITY CHECKLIST MASTER\ARTICLE QC- CHECKLIST- - UPDATED.xls"}),
                                       ("DH24", "", {}))]},
    # MSA - STORE & HUB MASTER: the HUB OPERATIONS tracker (both DCs, RDC TAG column): HUB MASTER, STORE-HUB MAPPING and the summary.
    # Its HUB MAP sheet (a map site's login) is never loaded.
    {"code": "scm-rdcops-store-hub-master", "title": "STORE & HUB MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["MSA"],
     "file": r"\\file\0-V2\04-DEPARTMENT\03-SCM\03 - HUB OPREATIONS\00-CENTRAL REPORTS\07-MASTER\PROOF\01-RDC TO HUB AND HUB TO STORE MASTER"
             r"\01-NEW-HUB MASTER DATA TRACKER.xlsx", "order": 10,
     "sheets": [{"sheet": "HUB MASTER", "hdr": [3], "first": 7, "key": "HUB CD", "dates": "OP DT", "table": "SCM_RDC_MSA_HUB_MASTER",
                 "kpi": [C("count", "HUBS"), C("eq", "RUNNING", "STAT", "RUNNING"), C("sum", "AREA SQFT", "AREA SQFT"),
                         C("sum_inr", "RENT", "RENT"), C("top", "STATE", "STATE")]},
                {"sheet": "STORE-HUB MAPPING MASTER", "tab": "STORE-HUB MAPPING", "hdr": [2, 3], "first": 7, "key": "STR NM",
                 "table": "SCM_RDC_MSA_STORE_HUB_MAPPING",
                 "kpi": [C("count", "STORES"), C("eq", "RUNNING", "ST-STATUS", "RUNNING"), C("eq", "UPC", "ST-STATUS", "UPC"),
                         C("distinct", "HUBS", "HUB CD"), C("top", "RDC", "RDC TAGGING")]},
                {"sheet": "NEW SUMMARY REP", "tab": "HUB SUMMARY", "hdr": [3, 4], "first": 8, "key": "NEW HUB",
                 "dates": "CURRENT HUB OPENING.*", "table": "SCM_RDC_MSA_HUB_SUMMARY",
                 "kpi": [C("count", "HUBS"), C("sum", "RUNNING STORES", "RUNNING"), C("sum", "UPC STORES", "UPC"),
                         C("sum", "TOTAL STORES", "TTL ST"), C("top", "RDC", "RDC TAG")]}]},
    # PICKING SCHEDULE MASTER: the store day-wise plan (FREQUENCY sheet). DW01 = the Kolkata file the Excel names (06. STORE & HUB
    # MASTER); Kolkata's 05. PICKING SCHEDULE MASTER is a byte-for-byte copy of Wazirpur's (DH24)
    {"code": "scm-rdcops-picking-schedule-master", "title": "PICKING SCHEDULE MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["MSA"], "file": WAZ_MASTER + r"\07-MSA\05. PICKING SCHEDULE MASTER\PICKING SCHEDULE MASTER.xlsx", "order": 20,
     "sheets": [{"sheet": "FREQUENCY", "tab": "DW01", "file": KOL_MASTER + r"\07-MSA\06. STORE & HUB MASTER\STORE & HUB MASTER.xlsx",
                 "hdr": [3], "first": 7, "key": "ST_CD", "table": "SCM_RDC_MSA_PICKING_SCHEDULE_DW01",
                 "kpi": [C("count", "STORES"), C("distinct", "HUBS", "HUB CD"), C("distinct", "ROUTES", "ROUTE-CD"),
                         C("top", "FREQUENCY", "FREQ"), C("top", "RDC", "RDC")]},
                # row 2: the merged bands over the month blocks (IN PCS MTH / IN PKT @60/PKT / PKT BASED ON LOAD) and the day plan
                {"sheet": "FREQUENCY", "tab": "DH24", "hdr": [2, 4], "first": 8, "key": "ST_CD", "dates": "OP-DATE",
                 "table": "SCM_RDC_MSA_PICKING_SCHEDULE",
                 "kpi": [C("count", "STORES"), C("distinct", "HUBS", "HUB CD"), C("distinct", "ROUTES", "ROUTE-CD"),
                         C("top", "FREQUENCY", "ADJSTD FREQ"), C("top", "RDC", "RDC")]}]},
    # INVENTORY - BIN MASTER (~221k / ~226k bins). 22-Dec-2026 (V64150: "check this bin master file ...00-CENTRAL\07-MASTER\BIN MASTER
    # \BIN MASTER.xlsx and update the bin master report"): both DCs from the one central workbook, a sheet each (was DW01 from Kolkata's
    # 08-INVENTROY\03. BIN MASTER\BIN MASTER.xlsx, DH24 from Wazirpur's .xlsb). Rows 3-5 are the sheet's count / filter rows.
    {"code": "scm-rdcops-bin-master", "title": "BIN MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["INVENTORY"],
     "file": BIN_MASTER_XLSX, "order": 10,
     "sheets": [{"sheet": dc + " BIN MASTER", "tab": dc, "hdr": [hdr], "first": first, "key": "STORAGE BIN",
                 "table": "SCM_RDC_INV_BIN_MASTER" + sfx,
                 "kpi": [C("count", "BINS"), C("top", "BIN STATUS", stat), C("top", "BIN TYPE", "BIN-TYPE.*"),
                         C("distinct", "SECTIONS", "SEC"), C("top", "FLOOR", "FLR")]}
                for dc, sfx, hdr, first, stat in (("DW01", "_DW01", 2, 7, "BIN.STATUS.*"), ("DH24", "", 1, 6, "STK STATUS"))]},
    # INVENTORY - ARTICLE MASTER (21-Dec-2026, V64150: "4 files ... as four option GM, KIDS, MENS, LADIES" - the share's
    # 08-INVENTRY\02. ARTICLE MASTER\ARTICLE-MASTER-<date>-<DIV>.xlsx; "use the snowflake tables"): no Excel, each tab reads the
    # division's GOLD article master table as it is ("sf": build_sf - columns from INFORMATION_SCHEMA, nothing loaded or copied).
    {"code": "scm-rdcops-article-master", "title": "ARTICLE MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["INVENTORY"],
     "file": "Snowflake V2RETAIL.GOLD.RPT_ARTMST_<DIV>", "order": 20, "sf": True,
     "sheets": [{"tab": div, "sf_table": "V2RETAIL.GOLD.RPT_ARTMST_" + div,
                 "kpi": [C("count", "ARTICLES"), C("distinct", "GEN ARTICLES", "GEN_ART"), C("distinct", "MCS", "REPORT_MC_DESC"),
                         C("avg_inr", "AVG MRP", "MRP_1"), C("top", "RANGE STATUS", "RNG_STAT")]}
                for div in ("GM", "KIDS", "MENS", "LADIES")]},
    {"code": "scm-rdcops-storage-location-master", "title": "STORAGE LOCATION MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["INVENTORY"], "file": WAZ_MASTER + r"\08-INVENTRY\10. STORAGE LOCATION MASTER\STORAGE LOCATION MASTER.xlsx", "order": 30,
     "sheets": [{"sheet": "Sheet1", "tab": dc, "hdr": [3], "first": 5, "key": "S-LOC", "table": "SCM_RDC_INV_SLOC_MASTER" + sfx,
                 "kpi": [C("count", "STORAGE LOCATIONS"), C("eq", "ACTIVE", "S-LOC STATUS", "ACT")], **extra}
                for dc, sfx, extra in (("DW01", "_DW01", {"file": KOL_MASTER + r"\08-INVENTROY\10. STORAGE LOCATION MASTER\STORAGE LOCATION MASTER.xlsx"}),
                                       ("DH24", "", {}))]},
    {"code": "scm-rdcops-sap-id-master", "title": "SAP-ID MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["INVENTORY"],
     "file": WAZ_MASTER + r"\08-INVENTRY\09. SAP-ID MASTER\SAP ID MASTER\SAP-ID MASTER.xlsx", "order": 40,
     "sheets": [{"sheet": "Sheet1", "tab": dc, "hdr": [3], "first": 5, "key": "USER ID", "table": "SCM_RDC_INV_SAP_ID_MASTER" + sfx,
                 "kpi": [C("count", "LINES"), C("distinct", "USER IDS", "USER ID"), C("distinct", "OWNERS", "USER ID OWNER"),
                         C("top", "DEPARTMENT", "DEPARTMENT")], **extra}
                for dc, sfx, extra in (("DW01", "_DW01", {"file": KOL_MASTER + r"\08-INVENTROY\09. SAP-ID MASTER\SAP ID MASTER\SAP-ID MASTER.xlsx"}),
                                       ("DH24", "", {}))]},
    {"code": "scm-rdcops-tcode-auth-master", "title": "T-CODE AUTH MASTER", "area": "RDC-OPS", "parent": "MASTER", "folders": ["INVENTORY"],
     "file": WAZ_MASTER + r"\08-INVENTRY\11. T-CODE AUTH MASTER\T-CODE AUTH MASTER.xlsx", "order": 50,
     "sheets": [{"sheet": "Sheet1", "tab": dc, "hdr": [3], "first": 5, "key": "T-CODE", "table": "SCM_RDC_INV_TCODE_AUTH_MASTER" + sfx,
                 "kpi": [C("count", "LINES"), C("distinct", "T-CODES", "T-CODE"), C("distinct", "USER IDS", "USER ID"),
                         C("top", "MODULE", "MODULE")], **extra}
                for dc, sfx, extra in (("DW01", "_DW01", {"file": KOL_MASTER + r"\08-INVENTROY\11. T-CODE AUTH MASTER\T-CODE AUTH MASTER\T-CODE MASTER.XLSX"}),
                                       ("DH24", "", {}))]},
    # LP/ADMIN - FIRE EXTINGUISHER EXPIRY MASTER: Kolkata only (Wazirpur's folder is empty)
    {"code": "scm-rdcops-fire-extinguisher-master", "title": "FIRE EXTINGUISHER EXPIRY MASTER", "area": "RDC-OPS", "parent": "MASTER",
     "folders": ["LP/ADMIN"], "file": KOL_MASTER + r"\10-LP & ADMIN\05. FIRE EXTINGUISHER EXPIRY MASTER\FIRE EXTINGUISHER.xlsx", "order": 20,
     "sheets": [{"sheet": "FIRE EXTINGUISHER", "tab": "DW01", "hdr": [1], "first": 2, "key": "ITEM", "dates": "MAGNIFY DATE|EXPIRE DATE",
                 "table": "SCM_RDC_LP_FIRE_EXTINGUISHER_DW01",
                 "kpi": [C("count", "LINES"), C("sum", "EXTINGUISHERS", "QUYANTITY"), C("expired", "EXPIRED", "EXPIRE DATE"),
                         C("due30", "EXPIRE IN 30 DAYS", "EXPIRE DATE"), C("top", "LOCATION", "LOCATION")]}]},
]

# Retail Support > Y/N: the KRA planned blocks, one report per department (21-Dec-2026, see the note above the DC-OPS HR reports).
# (code suffix, DEPARTMENT value, report title); the order is the folder's order.
RS_KRA_TABLE = "V2RETAIL.PULSE.RS_KRA_PLANNED_BLOCKS"
RS_KRA = [("retail-operations", "RETAIL OPERATIONS", "KRA - RETAIL OPERATIONS"), ("hr", "HR", "KRA - HR"),
          ("retail-support", "RETAIL SUPPORT", "KRA - RETAIL SUPPORT"), ("retail-planning", "RETAIL PLANNING", "KRA - RETAIL PLANNING"),
          ("retail-finance", "RETAIL FINANCE", "KRA - RETAIL FINANCE"), ("retail-admin", "RETAIL ADMIN", "KRA - RETAIL ADMIN"),
          ("retail-it", "RETAIL I.T", "KRA - RETAIL I.T"), ("retail-inventory", "RETAIL INVENTORY", "KRA - RETAIL INVENTORY"),
          ("retail-allocation", "RETAIL ALLOCATION", "KRA - RETAIL ALLOCATION"),
          ("retail-marketing", "RETAIL MARKETING", "KRA - RETAIL MARKETING"),
          ("retail-logistics", "RETAIL LOGISTICS", "KRA - RETAIL LOGISTICS")]
RS_KRA_KPI = [C("count", "PLANNED TASKS"), C("distinct", "PEOPLE", "CANDIDATE"), C("eq", "DAILY", "FREQUENCY", "DAILY"),
              C("eq", "WEEKLY", "FREQUENCY", "WEEKLY"), C("eq", "MONTHLY / FORTNIGHTLY", "FREQUENCY", "MONTHLY|FORTNIGHTLY|QUARTERLY")]
REPORTS += [{"code": "rs-kra-" + suf, "title": title, "tree": "custom:retailsupport", "folders": ["Y/N"], "order": 10 * (n + 1),
             "file": "Snowflake " + RS_KRA_TABLE + " (UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx, All Planned Blocks)", "sf": True,
             "sheets": [{"tab": "PLANNED BLOCKS", "sf_table": RS_KRA_TABLE, "skip": ["SHEET", "ROW_SEQ", "DEPARTMENT", "SRC_FILE"],
                         "where": [{"col": "SHEET", "in": ["ALL PLANNED BLOCKS"]}, {"col": "DEPARTMENT", "in": [dept]}],
                         "kpi": RS_KRA_KPI}]}
            for n, (suf, dept, title) in enumerate(RS_KRA)]
# 21-Dec-2026 (V64150: "THESE THREE SHEETS 1. MOHIT SINGHAL – SUPPORT HEAD 2. DINESH PRASAD – RETAIL SUPPORT 3. AJAY KUMAR – ASSISTANT AS
# 3 REPORT INSIDE THIS SAME FOLDER"): each person's own sheet (its own list, not All Planned Blocks' rows), in Retail Support > Y/N after
# the department reports ("SORT THE REPORTS FIRST ALL KRA DEPARTMENT WISE THEN THESE 3 REPORTS").
# (code suffix, SHEET value = the sheet name upper case, title)
RS_KRA_PEOPLE = [("mohit-singhal", "MOHIT SINGHAL SUPPORT HEAD", "MOHIT SINGHAL – SUPPORT HEAD"),
                 ("dinesh-prasad", "DINESH PRASAD RETAIL SUPPORT", "DINESH PRASAD – RETAIL SUPPORT"),
                 ("ajay-kumar", "AJAY KUMAR ASSISTANT", "AJAY KUMAR – ASSISTANT")]
RS_KRA_PERSON_KPI = [C("count", "PLANNED TASKS"), C("eq", "DAILY", "FREQUENCY", "DAILY"), C("eq", "WEEKLY", "FREQUENCY", "WEEKLY"),
                     C("eq", "MONTHLY", "FREQUENCY", "MONTHLY|FORTNIGHTLY|QUARTERLY"), C("eq", "P1 TASKS", "PRIORITY", "P1")]
REPORTS += [{"code": "rs-kra-" + suf, "title": title, "tree": "custom:retailsupport", "folders": ["Y/N"], "order": 120 + 10 * n,
             "file": "Snowflake " + RS_KRA_TABLE + " (UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx, %s)" % sheet, "sf": True,
             "sheets": [{"tab": "PLANNED BLOCKS", "sf_table": RS_KRA_TABLE, "skip": ["SHEET", "ROW_SEQ", "DEPARTMENT", "SRC_FILE"],
                         "where": [{"col": "SHEET", "in": [sheet]}], "kpi": RS_KRA_PERSON_KPI}]}
            for n, (suf, sheet, title) in enumerate(RS_KRA_PEOPLE)]
# 24-Dec-2026 (V64150: "IN ONE REPORT SHOW ALL THESE REPORTS AS TABS AND THE NO DUPLICATE EMPLOYEES IN EACH, NO DUPLICATE ROWS ALSO IN
# EACH TAB"): KRA - ALL DEPARTMENTS, a tab per department and per person, on PULSE.RS_KRA_TABS (rs_kra_tabs_view.sql: a person only
# in their own tab with their department tasks moved in, the same task once). RETAIL OPERATIONS / RETAIL SUPPORT had only those people,
# so they have no tab. It replaces the 14 entries in Retail Support > Y/N (deploy/add_rs_kra_reports.sql); their pages stay.
RS_KRA_TABS_VIEW = "V2RETAIL.PULSE.RS_KRA_TABS"
RS_KRA_ALL = ([(dept, title.replace("KRA - ", ""), RS_KRA_KPI) for _s, dept, title in RS_KRA
               if dept not in ("RETAIL OPERATIONS", "RETAIL SUPPORT")]
              + [(sheet, title, RS_KRA_PERSON_KPI) for _s, sheet, title in RS_KRA_PEOPLE])
REPORTS += [{"code": "rs-kra-all", "title": "KRA - ALL DEPARTMENTS", "tree": "custom:retailsupport", "folders": ["Y/N"], "order": 5,
             "file": "Snowflake " + RS_KRA_TABS_VIEW + " (UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx)", "sf": True,
             "sheets": [{"tab": tab, "sf_table": RS_KRA_TABS_VIEW, "skip": ["TAB", "ROW_SEQ", "SHEET", "DEPARTMENT"],
                         "where": [{"col": "TAB", "in": [val]}], "kpi": kpi} for val, tab, kpi in RS_KRA_ALL]}]

# Allocation > ALLOCATION > HR (28-Dec-2026, V64150: "create two reports from these excel data inside the Allocation > HR folder ... each sheet one
# tab"): the replenishment team's hierarchy (.xlsb, 2 sheets) and KRA (8 sheets) Excels, loaded by load_alc_excels.py; the headings are the
# Excel's. "hide" = the columns the Excel itself hides (E code, mail, contact ...): in the Columns picker, not open.
ALC_HR = "V2RETAIL.PULSE.ALC_HR_"
_ALC_KRA_NAMES = {"SN": "SN", "PLAN_DATE": "Date", "TITLE": "Title", "TASK_TYPE": "Task Type", "START_TIME": "Start Time",
                  "END_TIME": "End Time", "ACTIVITY": "Activity", "LOCATION_MODE": "Location Mode", "LOCATION": "Location",
                  "DEPARTMENT": "Department", "SUB_DEPARTMENT": "Sub Department", "KRA": "KRA", "FREQUENCY": "Frequency",
                  "FREQUENCY_DAY": "Frequency Day", "BUDGETED_QUANTITY": "Budgeted Quantity", "DESCRIPTION": "Description",
                  "REMARKS": "Remarks", "STATUS": "Status"}
# the sheets without a Date column start with SN and have no Activity / Description / Remarks / Status
_ALC_KRA_TABS = [("Planned Blocks", 0), ("RISHANT", 0), ("AJAY", 0), ("AKSHAY", 0), ("ADITYA", 1), ("KHANGENDRA", 1), ("VISHNU", 1),
                 ("PANKAJ", 1)]
_ALC_KRA_KPI = [C("count", "TASKS"), C("eq", "DAILY", "Frequency", "DAILY"), C("eq", "WEEKLY", "Frequency", "WEEKLY"),
                C("eq", "MAKER", "Task Type", "MAKER"), C("eq", "REVIEWER / CHECKER", "Task Type", "REVIEWER|REVIEW|CHECKER")]
REPORTS += [
    {"code": "alc-hr-hierarchy", "title": "REPLENISHMENT TEAM HIERARCHY", "tree": "custom:allocation", "folders": ["HR"], "order": 10,
     "file": "Snowflake " + ALC_HR + "HIERARCHY (NEW-HIERARCHY-UPDATED-08.06.2026.xlsb)", "sf": True,
     "sheets": [{"tab": "HIERARCHY", "sf_table": ALC_HR + "HIERARCHY", "skip": ["ROW_SEQ", "SRC_FILE"],
                 "names": {"SUB_DEPT": "SUB-DEPT", "CATEGORY_REGION": "CATAGOERY /REGION", "NO_OF_STORES_SUB_DIV": "NO. OF STORES /SUB DIV",
                           "DESIGNATION_ROLE": "DESIGNATION (ROLE)", "E_CODE": "E CODE", "MAIL_ID": "MAIL-ID", "CONTACT_NO": "CONTACT NO",
                           "REPORTING_TO": "REPORTING TO DIV HEAD", "FUNCTION_NAME": "FUNCTION", "MAIN_KRA_OF_DEPT": "MAIN KRA OF DEPT",
                           "CURR_ASSIGNMENT": "CURR ASSIGNMENT", "MAIL_ID_2": "MAIL.ID"},
                 "hide": ["DEPT", "DIV", "CATEGORY_REGION", "NO_OF_STORES_SUB_DIV", "DESIGNATION_ROLE", "E_CODE", "MAIL_ID", "CONTACT_NO",
                          "CNT", "VACANT", "BGT", "MAIN_KRA_OF_DEPT", "MAKERS", "CHECKERS"],
                 "kpi": [C("count", "TEAM MEMBERS"), C("sum", "CNT", "CNT"), C("sum", "VACANT", "VACANT"),
                         C("distinct", "REPORTING HEADS", "REPORTING TO DIV HEAD"), C("distinct", "DESIGNATIONS", "DESIGNATION")]},
                {"tab": "REP", "sf_table": ALC_HR + "HIERARCHY_REP", "skip": ["ROW_SEQ", "SRC_FILE"],
                 "names": {"FREQ": "FREQ (DAYS)", "TIME_HR": "TIME (HR)", "TTL_TIME_HR": "TTL TIME (HR)"},
                 "hide": ["DESG", "FREQ", "TIME_HR", "TTL_TIME_HR", "REMARKS"],
                 "kpi": [C("count", "KRA"), C("distinct", "PEOPLE", "NAME"), C("distinct", "DEPARTMENTS", "DEPT"),
                         C("distinct", "DESIGNATIONS", "DESG")]}]},
    {"code": "alc-hr-team-kra", "title": "REPLENISHMENT TEAM KRA", "tree": "custom:allocation", "folders": ["HR"], "order": 20,
     "file": "Snowflake " + ALC_HR + "TEAM_KRA (TEAMS NEW KRA.xlsx)", "sf": True,
     "sheets": [{"tab": tab, "sf_table": ALC_HR + "TEAM_KRA", "names": _ALC_KRA_NAMES, "hide": [],
                 "skip": ["SHEET", "ROW_SEQ", "SRC_FILE"] + (["PLAN_DATE", "ACTIVITY", "DESCRIPTION", "REMARKS", "STATUS"] if sn else ["SN"]),
                 "where": [{"col": "SHEET", "in": [tab.upper()]}], "kpi": _ALC_KRA_KPI} for tab, sn in _ALC_KRA_TABS]},
    # Allocation > ALLOCATION > T_CODE, same day: who owns each allocation function (its hidden sheets left out, see load_alc_excels.py)
    {"code": "alc-tcode-function", "title": "FUNCTION-USER-SUPER USER MASTER - ALLOCATION", "tree": "custom:allocation", "folders": ["T_CODE"],
     "order": 10, "file": "Snowflake V2RETAIL.PULSE.ALC_TCODE_FUNCTION (FUNCTION-USER-SUPER USER-MASTER - ALLOCATION.xlsx)", "sf": True,
     "sheets": [{"tab": "FUNCTION", "sf_table": "V2RETAIL.PULSE.ALC_TCODE_FUNCTION", "skip": ["ROW_SEQ", "SRC_FILE"],
                 "names": {"S_NO": "S.NO", "DEPT": "Dept", "SUB_DEPT": "Sub Dept", "FUNCTION_NAME": "Function Name", "SOP_HL": "SOP-HL",
                           "PROCESS_TYPE": "Process Type", "PROCESS": "Process", "ACTIVITY": "Function (Activity)", "PATH_LOC": "PATH-LOC",
                           "T_CODE": "T_Code", "OWNER": "Owner", "OWNER_2": "2nd Owner", "SUPER_OWNER": "Super Owner", "PENALTY": "Penalty",
                           "PRIORITY": "Priority", "DESCRIPTION": "DESCRIPTION / GAP SCENARIO", "REMARKS": "Remarks"},
                 "hide": ["PROCESS_TYPE", "PROCESS", "PATH_LOC"], "show": ["T_CODE"],
                 "kpi": [C("count", "ACTIVITIES"), C("distinct", "FUNCTIONS", "Function Name"), C("distinct", "OWNERS", "Owner"),
                         C("distinct", "SUPER OWNERS", "Super Owner"), C("eq", "IN ARS APP", "APP", "ARS-APP")]}]},
]

# ---- Excel colours: a heading's fill / font colour as #RRGGBB (theme colours with their tint, the default Office theme)
_THEME = ["FFFFFF", "000000", "E7E6E6", "44546A", "4472C4", "ED7D31", "A5A5A5", "FFC000", "5B9BD5", "70AD47"]
_BAND_BG = ["#DDEBF7", "#E2EFDA", "#FCE4D6", "#FFF2CC", "#EDE7F6", "#E0F7FA"]   # a band with no fill of its own (as the vehicle report)
PLACEHOLDERS = {"-", "_", "NA", "N/A", "NIL", "NOT REQ", "#N/A", "--"}
_ID_NAME = re.compile(r"(\bNO\b\.?|NUMBER|\bID\b|CODE|\bCD\b|PIN|MOBILE|CONTACT|CARD|ACCOUNT|SIM|AADHAR|PHONE|\bDL\b|LICEN|TYRE NO|CHAS|ENGINE|GST|PAN|\bYEAR\b)",   # YEAR: 2026, not 2,026 (21-Dec-2026, GPS MASTER's MODEL YEAR)
                     re.I)
_SNO = re.compile(r"^\s*(S|SR|SL)\.?\s*(NO|N)\.?\s*$|^\s*#\s*$|^\s*SN\.?\s*$", re.I)


def _tint(hex6, t):
    r, g, b = (int(hex6[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = l * (1 + t) if t < 0 else l * (1 - t) + t
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))


def _color(c):
    try:
        if c is None:
            return None
        if c.type == "rgb" and isinstance(c.rgb, str) and len(c.rgb) == 8 and c.rgb not in ("00000000",):
            return "#" + c.rgb[2:]
        if c.type == "theme" and c.theme is not None and 0 <= c.theme < len(_THEME):
            return "#" + _tint(_THEME[c.theme], c.tint or 0)
    except Exception:  # noqa: BLE001
        return None
    return None


def _fill(cell):
    f = getattr(cell, "fill", None)
    if f is None or f.fill_type != "solid":
        return None
    return _color(f.fgColor)


def _norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _letter(i):   # 1 -> A
    s = ""
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _val(v, date_col=False):
    """A cell as stored: text trimmed, a date YYYY-MM-DD (with HH:MM when it has a time), whole numbers as int."""
    if v is None:
        return None
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d %H:%M") if (v.hour or v.minute) else v.date().isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, dt.time):
        return v.strftime("%H:%M")
    if isinstance(v, float):   # Excel's float noise (=H216+0.01 -> 2.0199999999999996): 10 decimals at most (17-Dec-2026)
        v = round(v, 10)
    if isinstance(v, (int, float)):
        if date_col and 15000 < v < 80000:   # an Excel date serial (xlsb has no date type)
            return (dt.date(1899, 12, 30) + dt.timedelta(days=int(v))).isoformat()
        if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
            return int(v)
        return v
    s = str(v).strip()
    return s or None


_WB = {}


def _latest(path):
    """A "file" with * in its name (18-Dec-2026, V64150: "pick the latest files"): the newest matching file in that folder (by
    last-modified time), so a dated file dropped in the folder (WEIGHT-QC-RPT <date>.xlsx, VENDOR-MASTER-<date>.xlsx) is the one loaded.
    Subfolders (OLD, 98-OLD) are never looked in."""
    if "*" not in path:
        return path
    got = [f for f in glob.glob(path) if not os.path.basename(f).startswith("~$")]
    if not got:
        raise FileNotFoundError("no file matches %s" % path)
    return max(got, key=os.path.getmtime)


def _pick_sheet(path, pat):
    """"sheet_re": the first visible sheet whose name matches (the weight report's sheet is the month, DEC-2026, renamed every month)."""
    if path.lower().endswith(".xlsx") or path.lower().endswith(".xlsm"):
        for ws in _workbook(path).worksheets:
            if ws.sheet_state == "visible" and re.fullmatch(pat, ws.title.strip(), re.I):
                return ws.title
    raise SystemExit("%s: no visible sheet matches %r" % (os.path.basename(path), pat))


def _workbook(path):
    """openpyxl workbook, opened once per file for all its sheets (17-Dec-2026: NAVIGATION REPORT.xlsm, a big macro workbook, took minutes
    per open over the share): copied to a local temp file first, then read from there."""
    if path not in _WB:
        import shutil
        import tempfile
        import openpyxl
        tmp = os.path.join(tempfile.gettempdir(), "scmm-" + re.sub(r"[^A-Za-z0-9.-]+", "_", os.path.basename(path)))
        shutil.copyfile(path, tmp)
        _WB[path] = openpyxl.load_workbook(tmp, data_only=True)
    return _WB[path]


# ---- reading a sheet: (headings, rows) with headings [{name, groups, bg, gbg, fg, nf}] and rows [(xl_row, [cells])]
class _Grid:
    """A sheet's cell values / fills / number formats, from .xlsx (openpyxl, merged cells filled in) or .xlsb (pyxlsb, values only)."""

    def __init__(self, path, sheet):
        self.fills, self.fonts, self.nfs, self.merged = {}, {}, {}, {}
        if path.lower().endswith(".xlsb"):
            from pyxlsb import open_workbook
            self.cells = {}
            with open_workbook(path) as wb, wb.get_sheet(sheet) as ws:
                for r, row in enumerate(ws.rows(), 1):
                    for c in row:
                        if c.v is not None and c.v != "":
                            self.cells[(r, c.c + 1)] = c.v
            self.max_row = max([r for r, _c in self.cells] + [0])
            self.max_col = max([c for _r, c in self.cells] + [0])
            return
        if path.lower().endswith(".xls"):   # old Excel 97 workbooks (ARTICLE QC- CHECKLIST .xls, 18-Dec-2026): values only, via xlrd
            import xlrd
            self.cells = {}
            bk = xlrd.open_workbook(path)
            ws = bk.sheet_by_name(sheet)
            for r in range(ws.nrows):
                for c in range(ws.ncols):
                    cell = ws.cell(r, c)
                    v = cell.value
                    if cell.ctype == xlrd.XL_CELL_DATE:
                        v = xlrd.xldate.xldate_as_datetime(v, bk.datemode)
                    elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR):
                        v = None
                    if v is not None and v != "":
                        self.cells[(r + 1, c + 1)] = v
            for r1, r2, c1, c2 in ws.merged_cells:   # merged headings filled in, as for .xlsx
                tl = self.cells.get((r1 + 1, c1 + 1))
                for r in range(r1, min(r2, r1 + 10)):
                    for c in range(c1, c2):
                        self.merged[(r + 1, c + 1)] = (r1 + 1, c1 + 1, tl)
            self.max_row = max([r for r, _c in self.cells] + [0])
            self.max_col = max([c for _r, c in self.cells] + [0])
            return
        ws = _workbook(path)[sheet]
        self.ws = ws
        self.cells = {}
        blank = 0
        for r, row in enumerate(ws.iter_rows(), 1):   # stop after 300 empty rows (sheets formatted down to row 1048576)
            got = False
            for c in row:
                if c.value is not None and c.value != "":
                    self.cells[(r, c.column)] = c.value
                    got = True
            blank = 0 if got else blank + 1
            if blank > 300:
                break
        self.max_row = max([r for r, _c in self.cells] + [0])
        self.max_col = max([c for _r, c in self.cells] + [0])
        for m in ws.merged_cells.ranges:
            tl = ws.cell(m.min_row, m.min_col)
            for r in range(m.min_row, min(m.max_row, m.min_row + 10) + 1):
                for c in range(m.min_col, min(m.max_col, self.max_col + 1) + 1):
                    self.merged[(r, c)] = (m.min_row, m.min_col, tl.value)

    def value(self, r, c, merged=True):
        if merged and (r, c) in self.merged:
            return self.merged[(r, c)][2]
        return self.cells.get((r, c))

    def style(self, r, c):
        ws = getattr(self, "ws", None)
        if ws is None:
            return None, None, None
        key = self.merged[(r, c)][:2] if (r, c) in self.merged else (r, c)
        cell = ws.cell(*key)
        return _fill(cell), _color(cell.font.color) if cell.font is not None else None, cell.number_format

    def row_merged(self, r):
        return any(k[0] == r for k in self.merged)


def _headings(g, hdr, max_col):
    """Each column's heading: name = its lowest heading cell, groups = the bands above it (a band row with no merged cells is carried right
    until the next band or until the band above changes; a vertically merged heading is a name, not a band)."""
    grid = {}
    for depth, r in enumerate(hdr):
        ffill = not g.row_merged(r) and depth < len(hdr) - 1
        prev, prev_up = None, None
        for c in range(1, max_col + 1):
            v = _norm(g.value(r, c))
            up = tuple(grid.get((hdr[d], c)) for d in range(depth))
            if ffill and not v and prev and up == prev_up:
                v = prev
            if v:
                prev, prev_up = v, up
            elif not ffill:
                prev = None
            grid[(r, c)] = v
    out = []
    for c in range(1, max_col + 1):
        vals = [grid[(r, c)] for r in hdr]
        named = [(r, v) for r, v in zip(hdr, vals) if v]
        if not named:
            out.append({"name": _letter(c), "groups": [], "c": c, "hr": hdr[-1], "nohead": True})
            continue
        name_r, name = named[-1]
        groups = []
        for _r, v in named[:-1]:
            if v != name and (not groups or groups[-1] != v):
                groups.append(v)
        out.append({"name": name, "groups": groups, "c": c, "hr": name_r})
    for h in out:
        bg, fg, _nf = g.style(h["hr"], h["c"])
        h["bg"], h["fg"] = bg, fg
        h["gbg"] = []
        for gr in h["groups"]:
            r = next((r for r in hdr if grid[(r, h["c"])] == gr), hdr[0])
            h["gbg"].append(g.style(r, h["c"])[0])
    return out


def _last_col(g, hdr, first):
    hc = max([c for (r, c) in g.cells if r in hdr] + [0])
    dc = max([c for (r, c) in g.cells if r >= first] + [0])
    return max(hc, dc)


def find_all(heads, pat):
    """Indexes of the headings named by pat ("BAND>NAME" or "NAME", each a regex over the spaced-out heading, any case). The page's
    KPI code (pulse/modules/scm_masters.py) matches the same way."""
    band, _, name = pat.rpartition(">")
    return [i for i, h in enumerate(heads)
            if re.fullmatch(name, _norm(h["name"]), re.I) and (not band or any(re.fullmatch(band, _norm(x), re.I) for x in h["groups"]))]


def _find(heads, pat):
    got = find_all(heads, pat)
    return got[0] if got else -1


def read_table(path, cfg):
    g = _Grid(path, cfg["sheet"])
    hdr, first = cfg["hdr"], cfg["first"]
    max_col = cfg.get("max_col") or _last_col(g, hdr, first)
    heads = _headings(g, hdr, max_col)
    dates = re.compile(cfg["dates"], re.I) if cfg.get("dates") else None
    dcol = [bool(dates and dates.fullmatch(h["name"])) for h in heads]
    ki = _find(heads, cfg["key"]) if cfg.get("key") else -1
    if cfg.get("key") and ki < 0:
        raise SystemExit("%s / %s: key column %r not found in %s" % (os.path.basename(path), cfg["sheet"], cfg["key"],
                                                                      [h["name"] for h in heads]))
    rows = []
    for r in range(first, g.max_row + 1):
        cells = [_val(g.cells.get((r, c)), dcol[c - 1]) for c in range(1, max_col + 1)]
        if all(v is None for v in cells) or (ki >= 0 and cells[ki] is None):
            continue
        rows.append((r, cells))
    for i, h in enumerate(heads):   # the first data cell's number format: Excel decimals / percent
        r0 = next((r for r, cells in rows if isinstance(cells[i], (int, float))), None)
        h["nf"] = g.style(r0, h["c"])[2] if r0 else None
    if cfg.get("rank"):   # (21-Dec-2026, CLA HIERARCHY: "THE DESIGNATION HIERARCHY SERIAL NO. WILL BE AS PER THAT")
        # rows in the hierarchy's order: "rank" = (column, [patterns, top first]); a row's level = the first pattern its value matches
        # (no match: last); the same level keeps the Excel's order. XL_ROW (the page's row order) becomes the new place.
        col, pats = cfg["rank"]
        ri = _find(heads, col)
        if ri < 0:
            raise SystemExit("%s / %s: rank column %r not found" % (os.path.basename(path), cfg["sheet"], col))
        rx = [re.compile(p, re.I) for p in pats]
        lvl = lambda v: next((k for k, p in enumerate(rx) if p.search(_norm(v))), len(rx))   # noqa: E731
        rows = [(first + n, cells) for n, (_r, cells) in enumerate(sorted(rows, key=lambda rc: lvl(rc[1][ri])))]
    if cfg.get("renumber"):   # a serial number column counted again 1, 2, 3 ... over the rows kept (21-Dec-2026, CLA HIERARCHY)
        ni = _find(heads, cfg["renumber"])
        if ni < 0:
            raise SystemExit("%s / %s: renumber column %r not found" % (os.path.basename(path), cfg["sheet"], cfg["renumber"]))
        for n, (_r, cells) in enumerate(rows, 1):
            cells[ni] = n
    return heads, rows


def read_blocks(path, cfg):
    """ALL ROUTES: route after route, each "ROUTE: <name>" / "DC: xx | Hub: yy" / a "#" heading row / its milestones. One table with the
    route's ROUTE, DC and HUB in front (instead of a tab per route).
    17-Dec-2026 (V64150): ROUTE NO. first (ROUTE-1, ROUTE-2 ... in the Excel's route order, the TOTAL rows included), and the
    Excel's "#" (the stop's place on the route) is named DROP POINT."""
    g = _Grid(path, cfg["sheet"])
    heads, rows, route, dc, hub, in_block, rno = None, [], None, None, None, False, 0
    for r in range(1, g.max_row + 1):
        a = _norm(g.value(r, 1, merged=False))
        if a.upper().startswith("ROUTE:"):
            route, in_block = a.split(":", 1)[1].strip(), False
            rno += 1
            continue
        m = re.match(r"DC:\s*(\S+)\s*\|\s*Hub:\s*(\S+)", a, re.I)
        if m:
            dc, hub = m.group(1), m.group(2)
            continue
        if a == "#":
            if heads is None:
                mc = max(c for (rr, c) in g.cells if rr == r)
                heads = _headings(g, [r], mc)
            in_block = True
            continue
        if in_block and route:
            cells = [_val(g.cells.get((r, c))) for c in range(1, len(heads) + 1)]
            if all(v is None for v in cells):
                in_block = False
                continue
            rows.append((r, ["ROUTE-%d" % rno, route, dc, hub] + cells))
    lab = {"bg": "#FFF2CC", "fg": None, "gbg": [], "groups": [], "nf": None}
    for h in heads:
        if _norm(h.get("name")) == "#":
            h["name"] = "DROP POINT"
    heads = [dict(lab, name="ROUTE NO."), dict(lab, name="ROUTE"), dict(lab, name="DC"), dict(lab, name="HUB")] + heads
    for i, h in enumerate(heads[4:], 4):
        h["nf"] = None
    return heads, rows


def read_cards(path, cfg):
    """A pay card laid out side by side (17-Dec-2026, Kolkata SALARY STRUCTURE.xlsx): row "band_row" the band over a group of cards
    (COMPLIANCE / NON COMPLIANCE), row "name_row" each card's name (HELPER, SCANNER ...) over its label column, then label / amount pairs
    (BASIC 10329, HRA 1549 ...) down to the end. One row per card: the band and the card's name, then one column per label (in the
    first card's label order). XL_ROW = the card's label column, so the rows keep the Excel's left-to-right order."""
    g = _Grid(path, cfg["sheet"])
    br, nr, first = cfg["band_row"], cfg["name_row"], cfg["first"]
    labels, rows, band = [], [], None
    for c in range(1, g.max_col + 1):
        band = _norm(g.value(br, c, merged=False)) or band
        name = _norm(g.value(nr, c, merged=False))
        if not name or not _norm(g.value(first, c, merged=False)):
            continue
        vals = {}
        for r in range(first, g.max_row + 1):
            lab = _norm(g.value(r, c, merged=False))
            if lab:
                if lab not in labels:
                    labels.append(lab)
                vals[lab] = _val(g.value(r, c + 1, merged=False))
        rows.append((c, [band, name] + [vals.get(lab) for lab in labels]))
    width = 2 + len(labels)
    rows = [(c, cells + [None] * (width - len(cells))) for c, cells in rows]
    lab = {"bg": "#DDEBF7", "fg": None, "gbg": [], "groups": [], "nf": None}
    heads = [dict(lab, name=n) for n in [cfg.get("band_name", "TYPE"), cfg.get("card_name", "NAME")] + labels]
    return heads, rows


# ---- formats
def _fmt(name, vals):
    """num / date / text from the column's values (as stored); dp from the Excel number format."""
    full = [v for v in vals if v is not None]
    real = [v for v in full if not (isinstance(v, str) and v.strip().upper() in PLACEHOLDERS)]
    if not real:
        return "text", False
    isdate = lambda v: isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)   # noqa: E731
    if any(isdate(v) for v in real) and all(isdate(v) or (isinstance(v, str) and not re.fullmatch(r"[\d.,]+", v)) for v in real):
        return "date", True
    if all(isinstance(v, (int, float)) for v in real):
        if _SNO.match(name):
            return "num", len(real) == len(full)
        if (_ID_NAME.search(name.replace("_", " ")) and not re.search(r"\bNO\.?\s+OF\b", name, re.I)) or any(isinstance(v, int) and abs(v) >= 10 ** 9 for v in real):
            return "text", True
        return "num", len(real) == len(full)
    return "text", True


def _dp(nf):
    if not nf or nf == "General" or "@" in nf:
        return None, False
    pct = "%" in nf
    m = re.search(r"0\.(0+)", nf)
    return (len(m.group(1)) if m else 0), pct


def _mask(v):
    s = re.sub(r"\D", "", str(v))
    return ("XXXX-XXXX-" + s[-4:]) if len(s) >= 4 else None


def build(rep):
    sheets, data = [], []
    used = set()
    pattern = rep["file"]
    rep = dict(rep, file=_latest(rep["file"]))   # a * file: the newest match, found now
    for cfg in rep["sheets"]:
        if cfg.get("file") or "*" in pattern:
            cfg = dict(cfg, file=_latest(cfg.get("file") or pattern))
        if cfg.get("sheet_re"):
            cfg = dict(cfg, sheet=_pick_sheet(cfg.get("file") or rep["file"], cfg["sheet_re"]), tab=cfg.get("tab") or "SHEET")
        # a sheet's own "file" (17-Dec-2026: one report from several workbooks - EMPLOYE SEAT MASTER = DW01 + DH24) and "tab", its name
        # on the page (default the Excel sheet's name)
        reader = {"blocks": read_blocks, "cards": read_cards}.get(cfg.get("mode"), read_table)
        heads, rows = reader(cfg.get("file") or rep["file"], cfg)
        # "also": more sheets of the same workbook and layout, their rows appended to this tab (17-Dec-2026, V64150: "merge the DH24
        # DESKTOP DH24 LAPTOP into one DH24 DESKTOP"); columns matched by heading, XL_ROW + 100000 per sheet so the order stays
        for n, other in enumerate(cfg.get("also") or [], 1):
            oh, orows = reader(cfg.get("file") or rep["file"], dict(cfg, sheet=other))
            at = {_norm(h["name"]).upper(): i for i, h in enumerate(oh)}
            for r, cells in orows:
                rows.append((r + 100000 * n, [cells[at[_norm(h["name"]).upper()]] if _norm(h["name"]).upper() in at else None
                                               for h in heads]))
        for h in heads:   # a sheet's "rename": {Excel heading: name on the page} (17-Dec-2026: the route masters' SUMMARY "#" -> SL NO.)
            h["name"] = (cfg.get("rename") or {}).get(_norm(h.get("name")), h["name"])
            # "sub": {regex: replacement} over every heading and band name (18-Dec-2026, V64150, FREIGHT RATE MASTER: "rename the L1,
            # L2, L3 to P1, P2, P3" - L1 Rate, RANKING: L1 / L2 / L3, GAP TO L1, L1 vs EXISTING ...)
            for rx, to in (cfg.get("sub") or {}).items():
                h["name"] = re.sub(rx, to, h["name"])
                h["groups"] = [re.sub(rx, to, g) for g in h.get("groups") or []]
        if cfg.get("upper"):   # 18-Dec-2026 (V64150: "kids and KIDS showing different"): text in capitals, spaces trimmed, so a value
            for _r, cells in rows:   # is one value in the filters / KPI cards / division tabs
                for i, v in enumerate(cells):
                    if isinstance(v, str):
                        cells[i] = re.sub(r"\s+", " ", v).strip().upper() or None
        tab = (cfg.get("tab") or cfg["sheet"]).strip()
        key = re.sub(r"[^A-Z0-9]+", "-", tab.upper()).strip("-") or "SHEET"
        while key in used:
            key += "-2"
        used.add(key)
        mask = re.compile(cfg["mask"], re.I) if cfg.get("mask") else None
        # "drop": columns never loaded (17-Dec-2026, V64150: the RDC employee master's Aadhaar / PAN / bank / UAN / PF / ESI / D.O.B
        # "leave them out"): their cells are blanked before VALS is written, so the values never reach Snowflake; not in the spec.
        drop = re.compile(cfg["drop"], re.I) if cfg.get("drop") else None
        cols, bands = [], {}
        for i, h in enumerate(heads):
            if drop and drop.fullmatch(_norm(h["name"])):
                for _r, cells in rows:
                    cells[i] = None
                continue
            vals = [cells[i] for _r, cells in rows]
            if h.get("nohead") and all(v is None for v in vals):
                continue   # a spacer column (no heading, nothing in it); "C%03d" stays the cell's place in VALS
            if mask and mask.fullmatch(h["name"]):
                for _r, cells in rows:
                    cells[i] = _mask(cells[i]) if cells[i] is not None else None
                vals = [cells[i] for _r, cells in rows]
            real = [v for v in vals if v is not None and not (isinstance(v, str) and v.strip().upper() in PLACEHOLDERS)]
            if (real and not _ID_NAME.search(h["name"].replace("_", " ")) and any(isinstance(v, str) for v in real)
                    and all(isinstance(v, (int, float)) or re.fullmatch(r"-?\d+(\.\d+)?", v.strip()) for v in real)):
                for _r, cells in rows:   # numbers stored as text in the Excel: numbers here (right-aligned, summed, sorted)
                    v = cells[i]
                    if isinstance(v, str) and re.fullmatch(r"-?\d+(\.\d+)?", v.strip()):
                        f = float(v)
                        cells[i] = int(f) if f.is_integer() else f
                vals = [cells[i] for _r, cells in rows]
            fmt, clean = _fmt(h["name"], vals)
            if fmt == "text":   # numbers kept as text (IDs, phone numbers): no ".0", no thousands separators
                for _r, cells in rows:
                    if isinstance(cells[i], (int, float)):
                        cells[i] = str(cells[i])
            dp, pct = _dp(h.get("nf")) if fmt == "num" else (None, False)
            for gname in h["groups"]:
                bands.setdefault(gname, _BAND_BG[len(bands) % len(_BAND_BG)])
            gbg = [(h["gbg"][n] if n < len(h["gbg"]) and h["gbg"][n] else bands[gn]) for n, gn in enumerate(h["groups"])]
            col = {"col": "C%03d" % (i + 1), "i": i, "name": h["name"], "groups": h["groups"], "fmt": "pct" if pct else fmt,
                   "bg": h["bg"] or (gbg[-1] if gbg else "#DDEBF7"), "gbg": gbg, "sqlnum": fmt == "num" and clean}
            if h.get("fg") and h["fg"] not in ("#000000",):
                col["fg"] = h["fg"]
            if dp is not None:
                col["dp"] = dp
            cols.append(col)
        kpis = []
        for k in cfg.get("kpi", []):
            kpis.append(k)
            pats = ([k[2]] if len(k) > 2 and k[2] else []) + ([k[4]["w"]] if len(k) > 4 and k[4] else [])
            for p in pats:
                if p not in bands and not find_all(heads, p):
                    print("  ! %s / %s: KPI %r: no column %r" % (rep["code"], cfg["sheet"], k[1], p))
        depth = 1 + max([len(c["groups"]) for c in cols] + [0])
        sh = {"key": key, "sheet": tab, "kind": "one", "title": "%s - %s" % (rep["title"], tab),
              "depth": depth, "store_col": None, "rows": max(len(rows), 1), "export": True, "nosub": True, "columns": cols, "kpi": kpis}
        if cfg.get("table"):   # its own Snowflake table (see table_ddl): each column's name there
            sh["table"] = "V2RETAIL.PULSE." + cfg["table"]
            sh["src"] = os.path.basename(cfg.get("file") or rep["file"])   # the sheet's own workbook (DW01 / DH24 tabs come from different files)
            names = set()
            ident = lambda parts: re.sub(r"[^A-Z0-9]+", "_", " ".join(parts).upper()).strip("_")   # noqa: E731
            short = Counter(ident([c["name"]]) for c in cols)
            for c in cols:   # the heading; BAND_HEADING where two columns share a heading (NAME / CODE under several bands)
                n = (ident([c["name"]]) if short[ident([c["name"]])] == 1 else ident(c["groups"] + [c["name"]])) or c["col"]
                if n[0].isdigit():
                    n = "C_" + n
                if n in SF_RESERVED:   # 18-Dec-2026: FROM / TO (inward rates), ROW (bin master), CHECK (picking) broke the CREATE TABLE
                    n += "_COL"
                base, k = n, 2
                while n in names or n in ("XL_ROW", "SRC_FILE", "LOADED_AT"):
                    n, k = "%s_%d" % (base, k), k + 1
                names.add(n)
                c["sql"] = n
        sheets.append(sh)
        data += [(key, r, cells) for r, cells in rows]
        print("  %-26s %-28s %5d rows %3d cols" % (rep["code"][:26], tab[:28], len(rows), len(cols)))
        # "split": a tab per value of that column (18-Dec-2026, V64150: "add the division tab" - one tab per DIV / VENDOR TYPE), after
        # this tab. Not copied: the tab reads this sheet's table WHERE <column> = <value> ("filter", scm_masters._sheet_sql). The values
        # come from the rows each load, so a new division in the Excel gets its tab.
        if cfg.get("split") and sh.get("table"):
            si = _find(heads, cfg["split"])
            sc = next((c for c in cols if c["i"] == si), None)
            if sc is None:
                raise SystemExit("%s / %s: split column %r not found" % (rep["code"], tab, cfg["split"]))
            counts = Counter(str(cells[si]).strip().upper() for _r, cells in rows if cells[si] not in (None, ""))
            for v in sorted(x for x in counts if re.fullmatch(r"[A-Z0-9][A-Z0-9 &/.-]*", x) and x not in PLACEHOLDERS):
                label = v if tab.upper() == "ALL DC" else "%s %s" % (tab, v)
                dkey = re.sub(r"[^A-Z0-9]+", "-", label.upper()).strip("-")
                while dkey in used:
                    dkey += "-2"
                used.add(dkey)
                sheets.append(dict(sh, key=dkey, sheet=label, title="%s - %s" % (rep["title"], label), rows=counts[v],
                                   filter={"col": sc["sql"], "eq": v}, derived=True))
                print("  %-26s %-28s %5d rows (tab of %s)" % (rep["code"][:26], label[:28], counts[v], tab))
    spec = {"code": rep["code"], "title": rep["title"], "folders": rep["folders"], "order": rep.get("order", 10),
            "source": "Logistics Excel %s" % os.path.basename(rep["file"]), "file": rep["file"], "xlsx": True, "sheets": sheets}
    return spec, data


_SF_SKIP = {"SEGMENT", "ROW_SEQ", "LAST_REFRESHED"}   # the division (the tab says it), the row order, the refresh time
_SF_NAME = {"F_10_DIGIT": "10_DIGIT", "SET_": "SET"}   # the Excel's headings where Snowflake had to rename them


def build_sf(rep):
    """A report on existing Snowflake tables ("sf", 21-Dec-2026: ARTICLE MASTER on GOLD.RPT_ARTMST_*): each tab is its "sf_table" as it
    is - one column per table column (the Excel's heading names), in the table's order, rows in ROW_SEQ order; the page refresh time is
    the table's LAST_REFRESHED. Only reads INFORMATION_SCHEMA; nothing goes to Snowflake (load() skips it)."""
    sys.path.insert(0, REPO)
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "scm-masters-load"})
    cur = con.cursor()
    sheets = []
    for cfg in rep["sheets"]:
        db, sch, tbl = cfg["sf_table"].split(".")
        cur.execute(f"SELECT COLUMN_NAME, DATA_TYPE FROM {db}.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s "
                    "ORDER BY ORDINAL_POSITION", (sch, tbl))
        cols = []
        skip = set(cfg.get("skip", _SF_SKIP))
        for name, typ in cur.fetchall():
            if name in skip or typ.startswith("TIMESTAMP"):   # a refresh time: the page's "loaded" time ("ref_col")
                continue
            fmt = "date" if typ == "DATE" else "num" if typ in ("NUMBER", "FLOAT") else "text"
            col = {"col": "C%03d" % (len(cols) + 1), "i": len(cols), "name": (cfg.get("names") or _SF_NAME).get(name, name), "groups": [], "fmt": fmt,
                   "bg": "#DDEBF7", "gbg": [], "sqlnum": fmt == "num", "sql": name}
            if fmt == "num":
                col["dp"] = 0
            cols.append(col)
        if not cols:
            raise SystemExit("%s: %s has no columns (no access?)" % (rep["code"], cfg["sf_table"]))
        # "where": [{col, in: [values]}] - the tab's rows (scm_masters._table_where, the same condition)
        conds = ["UPPER(TRIM(%s)) IN (%s)" % (w["col"], ", ".join("'%s'" % v for v in w["in"])) for w in cfg.get("where") or []]
        cur.execute(f"SELECT COUNT(*) FROM {cfg['sf_table']}" + (" WHERE " + " AND ".join(conds) if conds else ""))
        n = cur.fetchone()[0]
        if "hide" in cfg:   # 28-Dec-2026, ALLOCATION > HR: columns the Excel hides + those with no value on this tab open hidden (Columns picker)
            cur.execute("SELECT %s FROM %s" % (", ".join("COUNT(%s)" % c["sql"] for c in cols), cfg["sf_table"])
                        + (" WHERE " + " AND ".join(conds) if conds else ""))
            for c, filled in zip(cols, cur.fetchone()):
                if c["sql"] in cfg["hide"] or (not filled and c["sql"] not in cfg.get("show", ())):
                    c["xhide"] = True
        for k in cfg.get("kpi", []):
            if len(k) > 2 and k[2] and not any(re.fullmatch(k[2], c["name"], re.I) for c in cols):
                print("  ! %s / %s: KPI %r: no column %r" % (rep["code"], cfg["tab"], k[1], k[2]))
        key = re.sub(r"[^A-Z0-9]+", "-", cfg["tab"].upper()).strip("-")
        sheets.append({"key": key, "sheet": cfg["tab"], "kind": "one", "title": "%s - %s" % (rep["title"], cfg["tab"]), "depth": 1,
                       "store_col": None, "rows": max(n, 1), "export": True, "nosub": True, "columns": cols, "kpi": list(cfg.get("kpi", [])),
                       "table": cfg["sf_table"], "order_col": cfg.get("order_col", "ROW_SEQ"), "order_dir": cfg.get("order_dir", ""),
                       "ref_col": cfg.get("ref_col", "LAST_REFRESHED"), "where": cfg.get("where") or [], "src": cfg["sf_table"]})
        print("  %-26s %-28s %7d rows %3d cols (Snowflake %s)" % (rep["code"][:26], cfg["tab"], n, len(cols), cfg["sf_table"]))
    con.close()
    spec = {"code": rep["code"], "title": rep["title"], "folders": rep["folders"], "order": rep.get("order", 10),
            "source": rep["file"], "file": rep["file"], "xlsx": True, "sf": True, "sheets": sheets}
    return spec, []


# ---- Snowflake
DDL = [f"CREATE TABLE IF NOT EXISTS {TABLE} (REPORT VARCHAR, SHEET VARCHAR, XL_ROW NUMBER, VALS ARRAY, SRC_FILE VARCHAR, LOADED_AT TIMESTAMP_NTZ)",
       f"CREATE TABLE IF NOT EXISTS {SPEC_TABLE} (REPORT VARCHAR, SPEC VARCHAR, SRC_FILE VARCHAR, LOADED_AT TIMESTAMP_NTZ)"]
NOW = "CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ"
# Snowflake's reserved words: an Excel heading named like one gets "_COL" as its table column name (load_tables / build)
SF_RESERVED = set("""ACCOUNT ALL ALTER AND ANY AS BETWEEN BY CASE CAST CHECK COLUMN CONNECT CONNECTION CONSTRAINT CREATE CROSS CURRENT
CURRENT_DATE CURRENT_TIME CURRENT_TIMESTAMP CURRENT_USER DATABASE DELETE DISTINCT DROP ELSE EXISTS FALSE FOLLOWING FOR FROM FULL GRANT
GROUP GSCLUSTER HAVING ILIKE IN INCREMENT INNER INSERT INTERSECT INTO IS ISSUE JOIN LATERAL LEFT LIKE LOCALTIME LOCALTIMESTAMP MINUS
NATURAL NOT NULL OF ON OR ORDER ORGANIZATION QUALIFY REGEXP REVOKE RIGHT RLIKE ROW ROWS SAMPLE SCHEMA SELECT SET SOME START TABLE
TABLESAMPLE THEN TO TRIGGER TRUE TRY_CAST UNION UNIQUE UPDATE USING VALUES VIEW WHEN WHENEVER WHERE WITH""".split())


def _json(v):
    return json.dumps(v, ensure_ascii=False, default=str)


def load_tables(cur, spec, data, src):
    """A report whose sheets have "table" (17-Dec-2026, V64150: "first create the tables from these excel data to snowflake then make
    v2pulse reports"): each sheet is its own table V2RETAIL.PULSE.<table>, one column per Excel column (named BAND_HEADING, a number
    column NUMBER, the rest VARCHAR as the Excel shows them) + XL_ROW, SRC_FILE, LOADED_AT. Recreated on each load (the Excel's
    columns may change), grants kept. Dropped columns ("drop") are not in it. The report page reads these tables (scm_masters.py)."""
    for s in spec["sheets"]:
        if s.get("derived"):   # a division tab ("split"): its base tab's table, filtered on the page
            continue
        t = s["table"]
        cols = s["columns"]
        src = s.get("src") or src
        ddl = ", ".join("%s %s" % (c["sql"], "FLOAT" if c.get("sqlnum") else "VARCHAR") for c in cols)
        cur.execute(f"CREATE OR REPLACE TABLE {t} COPY GRANTS (XL_ROW NUMBER, {ddl}, SRC_FILE VARCHAR, LOADED_AT TIMESTAMP_NTZ) "
                    f"COMMENT = %s", ("SCM RDC-OPS: %s, sheet %s (Excel %s). Loaded by snowflake/scm-masters/load_scm_masters.py; "
                                      "V2Pulse report /scm-master/%s." % (spec["title"], s["sheet"], src, spec["code"]),))
        rows = [(r, cells) for key, r, cells in data if key == s["key"]]
        # ::VARCHAR first: a 200-row batch where a number column is empty in every row is NULL-typed, and TRY_TO_DOUBLE(NULL) does not compile
        exprs = ", ".join(["column1"] + [("TRY_TO_DOUBLE(column%d::VARCHAR)" if c.get("sqlnum") else "column%d") % (n + 2)
                                         for n, c in enumerate(cols)])
        for n in range(0, len(rows), 200):
            part = rows[n:n + 200]
            vals, params = ", ".join(["(%s)" % ", ".join(["%s"] * (len(cols) + 1))] * len(part)), []
            for r, cells in part:
                params += [r] + [None if cells[c["i"]] is None else str(cells[c["i"]]) for c in cols]
            cur.execute(f"INSERT INTO {t} (XL_ROW, {', '.join(c['sql'] for c in cols)}, SRC_FILE, LOADED_AT) "
                        f"SELECT {exprs}, %s, {NOW} FROM VALUES {vals}", [src] + params)   # SRC_FILE's %s comes before VALUES
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        print("table %s: %d rows, %d columns" % (t, cur.fetchone()[0], len(cols)))


def load(built):
    sys.path.insert(0, REPO)
    from pulse.data.snowflake import connect
    con = connect(profile="mis", warehouse="read", tag={"module": "scm-masters-load"})
    cur = con.cursor()
    for d in DDL:
        cur.execute(d)
    for spec, data in built:
        code, src = spec["code"], os.path.basename(spec["file"])
        if spec.get("sf"):   # on existing Snowflake tables (build_sf): nothing to load, the repo spec is its spec
            continue
        if any(s.get("table") for s in spec["sheets"]):   # its own tables; only the spec goes to SCM_MASTER_SPEC
            load_tables(cur, spec, data, src)
            cur.execute(f"DELETE FROM {TABLE} WHERE REPORT = %s", (code,))
            cur.execute(f"DELETE FROM {SPEC_TABLE} WHERE REPORT = %s", (code,))
            cur.execute(f"INSERT INTO {SPEC_TABLE} (REPORT, SPEC, SRC_FILE, LOADED_AT) SELECT %s, %s, %s, {NOW}", (code, _json(spec), src))
            continue
        cur.execute("BEGIN")
        try:
            cur.execute(f"DELETE FROM {TABLE} WHERE REPORT = %s", (code,))
            for n in range(0, len(data), 400):
                part = data[n:n + 400]
                vals = ", ".join(["(%s, %s, %s, %s, %s)"] * len(part))
                params = []
                for key, r, cells in part:
                    params += [code, key, r, _json(cells), src]
                cur.execute(f"INSERT INTO {TABLE} (REPORT, SHEET, XL_ROW, VALS, SRC_FILE, LOADED_AT) "
                            f"SELECT column1, column2, column3, PARSE_JSON(column4), column5, {NOW} FROM VALUES {vals}", params)
            cur.execute(f"DELETE FROM {SPEC_TABLE} WHERE REPORT = %s", (code,))
            cur.execute(f"INSERT INTO {SPEC_TABLE} (REPORT, SPEC, SRC_FILE, LOADED_AT) SELECT %s, %s, %s, {NOW}", (code, _json(spec), src))
            cur.execute("COMMIT")
        except Exception:
            cur.execute("ROLLBACK")
            raise
        cur.execute(f"SELECT SHEET, COUNT(*) FROM {TABLE} WHERE REPORT = %s GROUP BY 1 ORDER BY 1", (code,))
        print("loaded %s: %s" % (code, cur.fetchall()))
    con.close()


def write_spec(built):
    """The repo copy of the specs (every report, also those not loaded this run)."""
    allspec = {}
    if os.path.exists(SPEC_JSON):
        with open(SPEC_JSON, encoding="utf-8") as fh:
            allspec = json.load(fh)
    for spec, _d in built:
        allspec[spec["code"]] = spec
    order = [r["code"] for r in REPORTS]
    allspec = {k: allspec[k] for k in order if k in allspec}
    with open(SPEC_JSON, "w", encoding="utf-8") as fh:
        json.dump(allspec, fh, ensure_ascii=False, indent=1)
    print("spec:", SPEC_JSON, len(allspec), "reports")


def write_sql():
    """deploy/add_scm_master_reports.sql: each report in the library, filed in its SCM > LOG-OPS > MASTER folder(s)."""
    vals = []
    for r in REPORTS:
        if r.get("tree"):   # another library tree (Retail Support's rs-kra-*): its own deploy script
            continue
        tags = "array['SCM', 'LOGISTICS', 'MASTER']::text[]"
        desc = ("The Logistics Excel %s in its own format: the Excel's tabs and heading bands, KPI cards on top that follow the column "
                "filters, filters, freeze, sort and Excel download." % os.path.basename(r["file"]).replace("*", "<latest>")).replace("'", "''")
        if r.get("desc"):   # its own library description (ROUTE MASTER: two workbooks as tabs, 24-Dec-2026)
            desc = r["desc"].replace("'", "''")
        if r.get("sf"):   # on Snowflake tables (build_sf)
            desc = ("%s, a tab each (%s): KPI cards on top that follow the column filters, filters, freeze, sort and Excel download."
                    % (r["file"].replace("Snowflake ", ""), ", ".join(s["tab"] for s in r["sheets"]))).replace("'", "''")
        for f in r["folders"]:   # "area": the SCM folder it sits in (LOG-OPS; RDC-OPS since 17-Dec-2026)
            vals.append("      ('%s', '%s', '%s', '%s', '%s', %d, '%s')" % (r["code"], r["title"].replace("'", "''"), desc,
                                                                           r.get("parent", "MASTER"), f.replace("'", "''"), r.get("order", 10),
                                                                           r.get("area", "LOG-OPS")))
    body = """set client_encoding = 'UTF8';
-- Reports > SCM (dept:WAREHOUSE) > SCM > LOG-OPS > MASTER > <folder> (and > PLANNING): each Logistics Excel as a report in its folder, in the ALL
-- VEHICLE MASTER REPORT's format (16-Dec-2026, V64150: "like vehicle master report i want in same format structure everything same for
-- other folders report"). Written by snowflake/scm-masters/load_scm_masters.py --sql (its REPORTS list); page /scm-master/<code>
-- (pulse/modules/scm_masters.py), data PULSE.SCM_MASTER_RPT / SCM_MASTER_SPEC. The folders come from add_scm_logops_masters.sql.
-- No role list: whoever sees the folder. Idempotent: a report is refreshed and filed once per folder; a later move in the library stays.
-- Run at start-up (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
declare
  r    record;
  fid  uuid;
  rid  uuid;
begin
  for r in
    select * from (values
%s) v(code, name, descr, parent, folder, ord, area)
  loop
    select f.id into fid
      from nav.folder f
      join nav.folder ms on ms.id = f.parent_id                       -- parent '' : the folder sits right under LOG-OPS / RDC-OPS
      join nav.folder lo on lo.id = case when r.parent = '' then f.parent_id else ms.parent_id end
      join nav.folder sc on sc.id = lo.parent_id
     where f.tree = 'dept:WAREHOUSE' and f.section = 'reports' and f.name = r.folder and not f.is_archived
       and (r.parent = '' or ms.name = r.parent) and lo.name = r.area and not lo.is_archived
       and sc.name = 'SCM' and sc.parent_id is null
     order by f.created_at limit 1;
    if fid is null then raise exception 'SCM > %% > %% > %% not found', r.area, r.parent, r.folder; end if;

    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
    values (r.code, r.name, r.descr, 'department', 'WAREHOUSE', 'SCM Logistics', 'link', '/scm-master/' || r.code, '{}'::text[],
            %s, 'report_detail')
    on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
      tags = excluded.tags, matrix = excluded.matrix
    returning id into rid;
    if not exists (select 1 from nav.item i where i.report_id = rid and i.folder_id = fid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, r.ord);
    end if;
    fid := null;
  end loop;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.url like '/scm-master/%%'
 order by f.sort_order, i.sort_order;

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where url like '/scm-master/%%');
-- delete from rpt.report where url like '/scm-master/%%';
""" % (",\n".join(vals), "array['SCM', 'LOGISTICS', 'MASTER']::text[]")
    with open(DEPLOY_SQL, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(body.replace("%%", "%"))
    print("sql:", DEPLOY_SQL)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", default="", help="report codes, comma separated (default: all)")
    ap.add_argument("--dry-run", action="store_true", help="read the Excel files and write the repo spec; nothing goes to Snowflake")
    ap.add_argument("--sql", action="store_true", help="only write deploy/add_scm_master_reports.sql")
    a = ap.parse_args()
    if a.sql:
        write_sql()
        sys.exit(0)
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    todo = [r for r in REPORTS if not only or r["code"] in only]
    built = []
    for rep in todo:
        try:
            built.append(build_sf(rep) if rep.get("sf") else build(rep))
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001  - one unreadable workbook must not stop the others
            print("  ! %s: %s: %s" % (rep["code"], type(e).__name__, e))
    write_spec(built)
    if not a.dry_run:
        load(built)
