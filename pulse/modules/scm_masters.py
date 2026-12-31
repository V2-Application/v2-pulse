"""SCM > LOG-OPS > MASTER: every Logistics master Excel as a report in its library folder, in the ALL VEHICLE MASTER REPORT's format
(16-Dec-2026, V64150: "like vehicle master report i want in same format structure everything same for other folders report").

One page per workbook, /scm-master/<code> (the Retail Ops report page, pulse/rsmp/index.html: a tab per Excel sheet, the Excel's heading
bands and fill colours, Excel-style column filters, freeze / sort / hide, Excel download) with KPI cards on top
(pulse/rsmp/scm-master-kpi.js). Data API /api/v1/scm-master/<code>, read live from V2RETAIL.PULSE.SCM_MASTER_RPT; the tabs / columns /
cards are the spec the loader built from the Excel (snowflake/scm-masters/load_scm_masters.py): read from PULSE.SCM_MASTER_SPEC with the
refresh time, so a reload with changed Excel columns shows without a deploy. scm_masters_spec.json (the same specs, in the repo) gives the
report list at start-up. The 01-VEHICLE MASTER main report stays scm_vehicle_master.py.

KPI cards: GET /api/v1/scm-master/<code>/<sheet>/kpi with the page's own q / f (search, column filters) - counted here over ALL the
sheet's rows those leave (the page draws 200 rows at a time), as the column filters count."""
import datetime
import html
import json
import os
import re
import time
from collections import Counter

from fastapi import Depends, HTTPException

from ..iam.context import Ctx
from . import rs_kra_tracker, scm_oneliner
from .mis_explorer_engine import make_reader
from .rs_live import LivePack
from .sopchk import BIG, CACHE_SECONDS, VIEW, Pack, _apply, _filters, _is_total

TABLE, SPEC_TABLE = "V2RETAIL.PULSE.SCM_MASTER_RPT", "V2RETAIL.PULSE.SCM_MASTER_SPEC"
API, PAGE = "/api/v1/scm-master", "/scm-master"
SPEC_JSON = os.path.join(os.path.dirname(__file__), "scm_masters_spec.json")
_SAFE = re.compile(r"^[A-Za-z0-9-]+$")

_read, _connect = make_reader("scm-masters")


def _norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _calc_sql(c, j=None):
    """A calculated column (spec "calc" = terms, each a list of VALS indexes multiplied together; the terms added up).
    One term: blank when any factor is blank. More terms: blank when the first is, the others count 0 when blank."""
    # a factor is a VALS index of this sheet's row (a.), or "s<n>" = VALS[n] of the joined SUMMARY row (s., sheet "join" below),
    # or "w" = the joined row's weight: 0.5 on a TOTAL (ONE WAY) row, 1 on TOTAL (ROUND TRIP)
    def f(i):
        if i == "w":
            return "IFF(UPPER(a.VALS[%d]::VARCHAR) LIKE 'TOTAL (ONE WAY)%%', 0.5, 1)" % int(j["loc"])
        return "TRY_TO_DOUBLE(s.VALS[%d]::VARCHAR)" % int(i[1:]) if isinstance(i, str) else "TRY_TO_DOUBLE(a.VALS[%d]::VARCHAR)" % int(i)
    terms = [" * ".join(f(i) for i in t) for t in c["calc"]]
    if len(terms) == 1:
        return "(%s) AS %s" % (terms[0], c["col"])
    return "IFF((%s) IS NULL, NULL, %s) AS %s" % (terms[0], " + ".join("COALESCE(%s, 0)" % t for t in terms), c["col"])


# a sheet's own table (load_scm_masters.load_tables), or (21-Dec-2026) a Snowflake table read as it is: ARTICLE MASTER's GOLD article
# master tables, PROJECT TRACKER's Karma projects, Retail Support's KRA planned blocks (rs-kra-*, snowflake/scm-masters/load_rs_kra.py)
_OWN_TABLE = re.compile(r"^V2RETAIL\.(PULSE\.SCM_[A-Z0-9_]+|PULSE\.RS_KRA_[A-Z0-9_]+|PULSE\.ALC_(?:HR|TCODE)_[A-Z0-9_]+|GOLD\.RPT_ARTMST_[A-Z]+|KARMA\.PROJECTS_REPORT)$")
_SQL_COL = re.compile(r"^[A-Z][A-Z0-9_]*$")
_SQL_VAL = re.compile(r"^[A-Z0-9][A-Z0-9 &/._-]*$")


def _table_where(s):
    """A tab's rows of its table: "filter" {col, eq} (a division tab) and "where" [{col, in: [values]}, ...] (21-Dec-2026, PROJECT
    TRACKER: DEPT SCM / DC OPS, TAB ACTIVE / COMPLETED), compared as UPPER(TRIM(..)) - Karma has " DC OPS"."""
    conds = ([dict(col=s["filter"].get("col"), **{"in": [s["filter"].get("eq")]})] if s.get("filter") else []) + list(s.get("where") or [])
    out = []
    for f in conds:
        vals = [str(v or "") for v in f.get("in") or []]
        if not (_SQL_COL.match(f.get("col") or "") and vals and all(_SQL_VAL.match(v) for v in vals)):
            raise HTTPException(400, "Bad report.")
        out.append("UPPER(TRIM(%s)) IN (%s)" % (f["col"], ", ".join("'%s'" % v for v in vals)))
    return (" WHERE " + " AND ".join(out)) if out else ""


def _table_sel(s):
    if not (_OWN_TABLE.match(s["table"]) and all(_SQL_COL.match(c.get("sql") or "") for c in s["columns"])):
        raise HTTPException(400, "Bad report.")
    return ", ".join("%s AS %s" % (c["sql"], c["col"]) for c in s["columns"]) or "NULL AS C001"


def _table_order(s):
    """The row order: the Excel's row, or a Snowflake table's own ("order_col": ARTICLE MASTER ROW_SEQ; PROJECT TRACKER CREATED with
    "order_dir" DESC = newest first)."""
    order, desc = s.get("order_col") or "XL_ROW", str(s.get("order_dir") or "").upper() == "DESC"
    if not _SQL_COL.match(order):
        raise HTTPException(400, "Bad report.")
    return order + (" DESC NULLS LAST" if desc else "")


def _link_sql(c):
    """A link column (spec "link", route masters' SUMMARY ROUTE DETAILS): "HL|?sheet=<tab>&f={"<col>":["ROUTE-n"]}" - the page
    (sopchk/app.js) draws it as a link that opens that tab filtered on ROUTE NO. = ROUTE-n, n = this row's SL NO."""
    lk = c["link"]
    n = "TRY_TO_NUMBER(a.VALS[%d]::VARCHAR)" % int(lk["sl"])
    # 24-Dec-2026 (V64150: "the hyperlink column rows show the full route name, I need it replaced with HL"): every link reads HL
    return ("IFF(%s IS NULL, NULL, 'HL|?sheet=%s&f={\"%d\":[\"ROUTE-' || %s || '\"]}') AS %s"
            % (n, lk["sheet"], int(lk["fi"]), n, c["col"]))


def _sheet_sql(code, s):
    src = s.get("src")   # a combined report's tab reads its source report's sheet (COMBINE): src = [code, key]
    # 24-Dec-2026: a Snowflake-table sheet (load_scm_masters.build_sf: KRA, ARTICLE MASTER) has "src" = its table name, a string -
    # unpacking it failed ("too many values to unpack") and those reports showed only an error; only a pair is a COMBINE source
    code, key = src if isinstance(src, (list, tuple)) and len(src) == 2 else (code, s["key"])
    if not (_SAFE.match(code) and _SAFE.match(key)):
        raise HTTPException(400, "Bad report.")
    if s.get("table"):   # 17-Dec-2026: a sheet loaded as its own table (load_scm_masters.py load_tables), one column per Excel column
        return "SELECT %s FROM %s%s ORDER BY %s" % (_table_sel(s), s["table"], _table_where(s), _table_order(s))
    j, join = s.get("join"), ""
    sel = ", ".join(_link_sql(c) if c.get("link") else _calc_sql(c, j) if c.get("calc") else
                    "%s AS %s" % (float(c["const"]), c["col"]) if c.get("const") is not None else   # one value (route Mileage)
                    ("TRY_TO_DOUBLE(a.VALS[%d]::VARCHAR) AS %s" if c.get("sqlnum") else "a.VALS[%d]::VARCHAR AS %s") % (c["i"], c["col"])
                    for c in s["columns"]) or "NULL AS C001"
    if j:   # ALL ROUTES: each route's TOTAL (ONE WAY) and TOTAL (ROUND TRIP) rows joined to its SUMMARY row (SL NO. n = ROUTE-n)
        join = (" LEFT JOIN %s s ON s.REPORT = a.REPORT AND s.SHEET = 'SUMMARY' AND TRY_TO_NUMBER(s.VALS[%d]::VARCHAR) = "
                "TRY_TO_NUMBER(REGEXP_SUBSTR(a.VALS[%d]::VARCHAR, '[0-9]+')) AND (UPPER(a.VALS[%d]::VARCHAR) LIKE 'TOTAL (ROUND TRIP)%%' "
                "OR UPPER(a.VALS[%d]::VARCHAR) LIKE 'TOTAL (ONE WAY)%%')"
                % (TABLE, int(j["sl"]), int(j["route"]), int(j["loc"]), int(j["loc"])))
    return "SELECT %s FROM %s a%s WHERE a.REPORT = '%s' AND a.SHEET = '%s' ORDER BY a.XL_ROW" % (sel, TABLE, join, code, key)


# Default view (17-Dec-2026, V64150: "the default view is this"): the columns a report opens with, on every sheet; the others are
# hidden (spec "xhide") and come back from the page's "Columns" picker (Show all / a tick each / Default view).
DEFAULT_VIEW = {
    "scm-freight-rate-comparison": ["S. No.", "Origin", "Hub Code", "Hub Name", "Hub PIN", "Distance (km)",
                                    "P1 Rate", "P1 Transporter", "P2 Rate", "P2 Transporter", "P3 Rate", "P3 Transporter"],   # L -> P 18-Dec
}


# ... or the columns a report opens without (17-Dec-2026, V64150: "hide the hyperlink column in maker checker report").
DEFAULT_HIDE = {
    "scm-logops-maker-checker": ["HYPERLINK"],
    "scm-logops-tcode-master": ["HL"],   # "also in the t-code report"
    "scm-rdcops-maker-checker": ["HL", "PROCESS TYPE", "PATH", "T-CODE", "SCREEN HL"],   # HL as the LOG-OPS one; the rest hidden in the Excel
    "scm-hubops-maker-checker": ["HL", "SCREEN HL", "USER ID", "MODULE"],   # 30-Dec-2026: HL as the other two; USER ID / MODULE are NA on every row
    "scm-rdcops-tcode-master": ["PROCESS TYPE", "PROCESS S.NO", "PROCESS NAME"],   # 21-Dec-2026: hidden in the Excel (columns G-I)
    # 21-Dec-2026: long lists / codes, in the picker; PROJECT_ID (Karma's internal id) - V64150: "HIDE PROJECT_ID COLUMN"
    "scm-rdcops-project-tracker": ["PROJECT_ID", "TASKS", "OWNER_ECODE", "CMD_SUPPORT"],
}


# Columns removed from a report altogether - not in the grid, the Columns picker, the filters or the download (18-Dec-2026, V64150,
# DRIVER MASTER: "remove the given status column" - the first of its two STATUS columns, the P / NA / L / A one; the second, ACTIVE /
# INACTIVE, stays and the ACTIVE / INACTIVE cards count it). code -> sheet key -> [(column id, heading)]: both must match, so a reload
# that moves the columns removes nothing by mistake.
DROP_COLS = {
    "scm-driver-master": {"DRIVER-MASTER": [("C019", "STATUS")]},
}


# KPI cards taken off a report (21-Dec-2026, V64150), whatever the loaded spec still lists: code -> sheet key -> card labels, "*" = all.
# DRIVER MASTER "remove last 2 cards" (DL EXPIRED, DL DUE IN 30 DAYS - its first tab; the OCT-2026 tab has no DL cards);
# FREIGHT RATE MASTER "remove all cards". LOG-OPS MAKER-CHECKER "remove sub-department card" (29-Dec-2026): the count and the top-values one.
KPI_DROP = {
    "scm-logops-maker-checker": {"MAKER-CHECKER": ["SUB DEPARTMENTS", "SUB DEPARTMENT"]},
    "scm-driver-master": {"DRIVER-MASTER": ["DL EXPIRED", "DL DUE IN 30 DAYS"]},
    "scm-freight-rate-comparison": {"*": ["*"]},
}


# Cards that open into their values, each with its row count, and filter the table on the one clicked (30-Dec-2026, V64150, CLA HIERARCHY,
# both tabs: "first total designation count then on click give each designation ... on click on any designation it will filter the
# table"): code -> labels of "distinct" cards.
KPI_PICK = {"scm-logops-cla-hr": ("DESIGNATIONS",)}


# Column order (21-Dec-2026, V64150, RDC-HUB-STORE MASTER: "change the column sequence to RD.CD - HUB.ST.DS then ST CD - OP DATE"):
# code -> sheet key -> the headings that go first, in this order; the other columns follow in the Excel's order.
# PROJECT TRACKER (21-Dec-2026, V64150: "ARRANGE THE COLUMNS AS THE EXCEL SHEET" - the RDC-OPS mother dashboard's PROJECT-TRACKER):
# Karma's columns in the sheet's order - Date CREATED, DEPT., SUB.DEPT (LOCATION), ASSIGNED BY, HOD BUSINESS_OWNER, TYPE PROJECT_TYPE,
# MACRO PROJECT DETAIL PROJECT, MICRO PROJECT DETAIL DESCRIPTION, APP_BRD_HL MODULE, PRIORITY, DEVELOPER_NM TEAM, RESPONSIBLE OWNER,
# BGT_ST_DT START_DATE, WORK % PROGRESS_PCT, BGT_CL_DT END_DATE, ACT_CL_DT COMPLETED_DATE / ACTUAL_DELIVERY_DATE, STATUS; then
# what the sheet has not.
_PROJECT_ORDER = ["CREATED", "DEPT", "LOCATION", "ASSIGNED_BY", "BUSINESS_OWNER", "PROJECT_TYPE", "PROJECT", "DESCRIPTION", "MODULE",
                  "PRIORITY", "TEAM", "OWNER", "START_DATE", "PROGRESS_PCT", "END_DATE", "COMPLETED_DATE", "ACTUAL_DELIVERY_DATE",
                  "STATUS", "TASKS_DONE", "TASKS_TOTAL", "TASKS", "TEAM_COUNT", "OWNER_ECODE", "CMD_SUPPORT", "BUDGET", "PROJECT_ID"]
COL_ORDER = {
    "scm-rdc-hub-st-master": {"RDC-HUB-ST-MASTER": ["RDC_CD", "RDC_NM", "RDC_HUB DIS", "HUB_CD", "HUB_NM", "HUB_ST DIS"]},
    "scm-rdcops-project-tracker": {"ACTIVE": _PROJECT_ORDER, "COMPLETED": _PROJECT_ORDER},
}


# A report replaced by another (21-Dec-2026, V64150: "FRK-CLA HIERARCHY TO CLA HIERARCHY", combined with the Kolkata team as tabs
# DW01 / DH24): its old page opens the new one.
ALIASES = {"scm-logops-frk-cla-hr": "scm-logops-cla-hr",
           "scm-route-master-sxl": "scm-route-master"}   # 24-Dec-2026: ROUTE MASTER, tabs MXL / SXL (COMBINE below)


# Reports shown as one (24-Dec-2026, V64150, 02-ROUTE MASTER: "combine mxl & sxl into one report with two tabs, keep the same feature"):
# code -> (title, [(tab, source report)]). Each source is still loaded and laid out as its own report (cards, calculated columns,
# Mileage, ROUTE DETAILS links: _default_view of the source code); its SUMMARY becomes the tab, its other sheets (ALL ROUTES) have no tab
# of their own ("tabof": the page keeps that tab pressed) and open from the tab's ROUTE DETAILS links. The SXL report's page opens this
# one (ALIASES) and it is out of the library (deploy/remove_scm_logops_folders.sql).
COMBINE = {"scm-route-master": ("ROUTE MASTER", [("MXL", "scm-route-master"), ("SXL", "scm-route-master-sxl")])}


def _combine(code, specs):
    """specs: source code -> its spec (as loaded). The combined spec: per tab, the source's sheets laid out as that report, keys
    <tab> (its SUMMARY) and <tab>-<key> (the rest), each reading its source sheet ("src")."""
    title, parts = COMBINE[code]
    out = dict(specs[parts[0][1]], code=code, title=title, sheets=[],
               source=" + ".join(specs[s].get("source") or s for _t, s in parts if s in specs))
    for tab, src in parts:
        sp = specs.get(src)
        if not sp or not sp.get("sheets"):
            continue
        sp = _default_view(src, json.loads(json.dumps(sp)))
        keys = {s["key"]: tab if s["key"] == "SUMMARY" else "%s-%s" % (tab, s["key"]) for s in sp["sheets"]}
        for s in sp["sheets"]:
            t = dict(s, key=keys[s["key"]], src=[src, s["key"]])
            # the second row of tabs under MXL / SXL: SUMMARY | ALL ROUTES ("sub", sopchk/app.js subRow)
            t["sub"] = s.get("sheet") or s["key"]
            if s["key"] != "SUMMARY":
                t["sheet"], t["tabof"] = "%s · %s" % (tab, t["sub"]), tab
            else:
                t["sheet"] = tab
            for c in t.get("columns") or []:
                if c.get("link"):
                    c["link"] = dict(c["link"], sheet=keys.get(c["link"]["sheet"], c["link"]["sheet"]))
            out["sheets"].append(t)
    return out


# A sheet's cards set in code (24-Dec-2026, V64150, SCM > LOG-OPS > MASTER > 02-ROUTE MASTER, both route masters' SUMMARY: "I need
# these cards: One-Way Dist (km), Round Trip Dist (km), One-Way Toll, Round Trip Toll ... on selection of hub the cards will split and
# show data for both DCs separately. ROUTES, DCS, HUBS keep these cards also"): replaces the loaded spec's cards for that sheet.
# A card's option "split" / "one": when the rows shown have ONE value of the "one" column (a hub picked), the card becomes one card per
# value of the "split" column (each DC), counted on that DC's rows.
# 24-Dec-2026 (V64150: "after hub selection the cards are for both DCs but the card names are very big ... make the cards shorter,
# the cards will show in one line"): short names, and a split card is ONE card with a line per DC ("FRK 906" / "KOL 2,040"), the full
# DC names in its tooltip (_DC_SHORT).
_HUB_SPLIT = {"split": "FROM", "one": "TO"}
ROUTE_KPI = [["count", "ROUTES"], ["distinct", "DCS", "FROM"], ["distinct", "HUBS", "TO"],
             ["sum", "1-WAY KM", "One-Way Dist \\(km\\)", None, _HUB_SPLIT],
             ["sum", "RT KM", "Round Trip Dist \\(km\\)", None, _HUB_SPLIT],
             ["sum_inr", "1-WAY TOLL", "One-Way Toll.*", None, _HUB_SPLIT],
             ["sum_inr", "RT TOLL", "Round Trip Toll.*", None, _HUB_SPLIT],
             # 24-Dec-2026 (V64150: "1-WAY TOLL, RT TOLL, 1-WAY EXPENSE, RT EXPENSE - these 4 cards will be in the summary and all
             # routes tab also"): SUMMARY has no one-way cost column; the one-way expense is half the round trip's ("x"), as ALL ROUTES'
             # TOTAL (ONE WAY) row is half its TOTAL (ROUND TRIP) row
             ["sum_inr", "1-WAY EXPENSE", "VEHICLE TOTAL EXPENSE", None, dict(_HUB_SPLIT, x=0.5)],
             ["sum_inr", "RT EXPENSE", "VEHICLE TOTAL EXPENSE", None, _HUB_SPLIT]]
_DC_SHORT = {"FARRUKH NAGAR DC": "FRK", "KOLKATA DC": "KOL", "DH24": "FRK", "DW01": "KOL"}   # ALL ROUTES has the DC codes
_DC_SEP = " : "   # a per-DC line: "FRK : 906" (24-Dec-2026, V64150: "separate the dc name and count with a separator")
# ALL ROUTES (same day, "add 2 new cards total one-way expense and total round trip expense"; and the TOLL ONE WAY card summed the
# Toll Cost One Way column over every row - each route's milestones, its TOTAL (ONE WAY) row and its TOTAL (ROUND TRIP) row, i.e. 4x
# the one-way toll; MILESTONES counted the two TOTAL rows too). Option "row" = [column, regex]: only the rows whose value matches.
_ONE_WAY, _ROUND = ["Milestone / Location", "TOTAL \\(ONE WAY\\).*"], ["Milestone / Location", "TOTAL \\(ROUND TRIP\\).*"]
ROUTE_ALL_KPI = [["distinct", "ROUTES", "ROUTE"], ["count", "MILESTONES", None, None, {"w": "DROP POINT"}],
                 ["nonblank", "TOLL POINTS", "Toll Code"],
                 # 24-Dec-2026: + RT TOLL (the TOTAL (ROUND TRIP) row's toll), and all four split per DC on a hub pick, as SUMMARY
                 ["sum_inr", "1-WAY TOLL", "Toll Cost One Way.*", None, dict(_HUB_SPLIT, row=_ONE_WAY)],
                 ["sum_inr", "RT TOLL", "Toll Cost One Way.*", None, dict(_HUB_SPLIT, row=_ROUND)],
                 ["sum_inr", "1-WAY EXPENSE", "VEHICLE TOTAL EXPENSE", None, dict(_HUB_SPLIT, row=_ONE_WAY)],
                 ["sum_inr", "RT EXPENSE", "VEHICLE TOTAL EXPENSE", None, dict(_HUB_SPLIT, row=_ROUND)]]
KPI_SET = {c: {"SUMMARY": ROUTE_KPI, "ALL-ROUTES": ROUTE_ALL_KPI} for c in ("scm-route-master", "scm-route-master-sxl")}
ROUTE_PAGES = ("scm-route-master", "scm-route-master-sxl")   # their cards in one line (page_body)


def _set_kpi(code, spec):
    for s in spec.get("sheets", []):
        if s.get("key") in KPI_SET.get(code, {}):
            s["kpi"] = [list(k) for k in KPI_SET[code][s["key"]]]
    return spec


def _drop_kpi(code, spec):
    for s in spec.get("sheets", []):
        rule = KPI_DROP.get(code, {})
        gone = {_norm(x).upper() for x in rule.get(s.get("key"), []) + rule.get("*", [])}
        if "*" in gone:
            s["kpi"] = []
        elif gone:
            s["kpi"] = [k for k in s.get("kpi") or [] if _norm(k[1]).upper() not in gone]
    return spec


def _col_order(code, spec):
    for s in spec.get("sheets", []):
        first = [_norm(n).upper() for n in COL_ORDER.get(code, {}).get(s.get("key"), [])]
        if first:
            cols = s.get("columns") or []
            at = {n: i for i, n in enumerate(first)}
            s["columns"] = sorted(cols, key=lambda c: (0, at[_norm(c.get("name")).upper()]) if _norm(c.get("name")).upper() in at
                                  else (1, cols.index(c)))
    return spec


# Column layout (17-Dec-2026, V64150: "fix the table row and columns and text allignment properly for these 3 reports"):
# heading -> (width px, align c / l). Codes, serial numbers, types and times centred; long text left, wrapped inside its width.
_C, _L = "c", "l"
_RS_KRA_LAYOUT = {   # Retail Support > Y/N KRA planned blocks (rs-kra-*, 21-Dec-2026)
    "CANDIDATE": (150, _L), "PRIORITY": (75, _C), "PLAN_DATE": (95, _C), "START_TIME": (85, _C), "END_TIME": (85, _C),
    "TITLE": (340, _L), "TASK_TYPE": (110, _C), "LOCATION": (80, _C), "SUB_DEPARTMENT": (160, _L), "KRA": (240, _L),
    "FREQUENCY": (100, _C), "FREQUENCY_DAY": (110, _C), "BUDGETED_QUANTITY": (100, _C),
}
_R = "r"
_ROUTE_LAYOUT = {
    "SL NO.": (50, _C), "FROM": (140, _L), "TO": (175, _L), "ROUTE DETAILS": (90, _C),   # its heading's "DETAILS" + menu button
    "One-Way Dist (km)": (85, _R), "Round Trip Dist (km)": (90, _R), "One-Way Toll (₹)": (85, _R), "Round Trip Toll (₹)": (90, _R),
    "Mileage": (70, _C), "RT Diesel (Litres)": (85, _R), "RT Diesel Cost (₹)": (100, _R), "VEHICLE RENT": (90, _R),
    "DRIVER SALARY": (90, _R), "INT DAY": (65, _C), "PER DAY/VEH.RENT": (95, _R), "INT DAY VEH.RENT (₹)": (105, _R),
    "PER DAY/DRV.SALY.": (95, _R), "INT DAY DRV.SALY. (₹)": (105, _R), "VEHICLE TOTAL EXPENSE": (115, _R),
    # ALL ROUTES ("<sheet key>|<heading>": that tab only - its FROM / TO are codes, DH24 -> DL01)
    "ALL-ROUTES|FROM": (65, _C), "ALL-ROUTES|TO": (65, _C),
    "ROUTE NO.": (85, _C), "ROUTE": (290, _L), "DROP POINT": (65, _C), "Milestone / Location": (200, _L), "Seg Dist (km)": (80, _R),
    "Cumul Dist (km)": (85, _R), "RT Cumul Dist (km)": (90, _R), "Toll Name (Between Milestones)": (200, _L), "Toll Code": (80, _C),
    "Toll Cost One Way (₹)": (95, _R), "Seg Diesel (Litres)": (85, _R), "Cumul Diesel Cost (₹)": (105, _R),
}
LAYOUT = {
    "scm-logops-maker-checker": {
        "S. NO": (55, _C), "LOC NAME": (140, _L), "LOC CODE": (80, _C), "DEPT": (90, _C), "SUB DEPARTMENT-1": (140, _L),
        "SUB DEPARTMENT-2": (140, _L), "SUBJECT": (170, _L), "PARAMETERS": (200, _L), "RPT SN.": (60, _C),
        "REPORT NAME": (260, _L), "PATH": (100, _C), "HYPERLINK": (100, _C),
        "EMP-CD": (85, _C), "NAME": (150, _L), "USER ID": (210, _L), "USER TYPE": (95, _C),
    },
    "scm-logops-tcode-master": {
        "S.NO": (55, _C), "USER ID OWNER-EMP CD LOCATION": (130, _C), "DEPT": (90, _C), "SUB DEPARTMENT": (140, _L),
        "SUBJECT": (160, _L), "REPORT NAME": (240, _L), "TIER TYPE": (90, _C), "PROCESS TYPE": (110, _C),
        "PROCESS S.NO": (80, _C), "PROCESS NAME": (220, _L), "APPLICATION NAME": (120, _C), "HL": (80, _C),
        "T-CODE": (220, _L), "T-CODE PURPOSE": (300, _L),
    },
    "scm-logops-yes-no": {
        "S. NO.": (55, _C), "LOC CODE": (80, _C), "DEPT": (80, _C), "SUB DEPT": (120, _L), "DESG": (100, _C),
        "NAME": (150, _L), "E-CODE": (80, _C), "KRA": (320, _L), "TASK TYPE": (110, _C), "REPORT REVIEW": (260, _L),
        "FREQ": (90, _C), "FROM": (80, _C), "TO": (80, _C), "TIME (HR)": (80, _C), "DAY": (90, _C),
    },
    "scm-rdcops-maker-checker": {   # RDC-OPS > MAKER/CHECKER, same day
        "S.NO": (65, _C), "USER ID OWNER- LOCATION": (110, _C), "DEPT": (110, _C), "SUB DEPT-1": (120, _L), "SUB DEPT-2": (140, _L),
        "SUBJECT": (250, _L), "PROCESS TYPE": (110, _C), "PROCESS S.NO": (95, _C), "PROCESS NAME": (230, _L),
        "APPLICATION NAME": (130, _C), "PATH": (110, _C), "HL": (65, _C), "STATUS": (105, _C), "AUTOMATION PRIOR": (135, _C),
        "T-CODE": (190, _L), "FREQUENCY": (115, _C), "USER ID LOC": (95, _C), "USER ID OWNER-EMP CD": (115, _C),
        "USER ID OWNER": (160, _L), "USER ID": (150, _L), "USER TYPE": (105, _C), "T_CD CHECKLIST": (125, _C), "MODULE": (100, _C),
        "SCREEN HL": (85, _C), "OPERATIONAL": (125, _C), "PRIORITY": (100, _C), "GROUP": (95, _C),
    },
    "scm-hubops-maker-checker": {   # HUB OPS > MAKER/CHECKER, 30-Dec-2026
        "S.NO": (55, _C), "USER ID OWNER-EMP CD LOCATION": (110, _C), "DEPT": (70, _C), "SUB DEPARTMENT": (130, _L),
        "SUBJECT": (160, _L), "PROCESS TYPE": (95, _C), "PROCESS S.NO": (85, _C), "PROCESS NAME": (250, _L),
        "APPLICATION NAME": (120, _C), "HL": (65, _C), "T-CODE": (150, _L), "USER ID LOC": (85, _C), "USER ID OWNER-EMP CD": (105, _C),
        "USER ID OWNER": (150, _L), "USER ID": (85, _C), "USER TYPE": (100, _C), "T_CD CHECKLIST": (125, _C), "MODULE": (85, _C),
        "SCREEN HL": (85, _C), "REMARKS": (110, _C),
    },
    "scm-rdcops-tcode-master": {   # RDC-OPS > T_CODE, 21-Dec-2026
        "S.NO": (55, _C), "USER ID OWNER-EMP CD LOCATION": (110, _C), "DEPT": (70, _C), "SUB DEPT-1": (110, _L), "SUB DEPT-2": (120, _L),
        "SUBJECT": (260, _L), "PROCESS TYPE": (110, _C), "PROCESS S.NO": (90, _C), "PROCESS NAME": (200, _L),
        "APPLICATION NAME": (130, _C), "HL": (65, _C), "T-CODE": (200, _L), "OWNERSHIP": (180, _L), "MAKER": (150, _L),
        "CHECKER": (150, _L), "FUNCTION OWNER-1": (150, _L), "SUPEROWNER-1": (150, _L), "SUPEROWNER-2": (150, _L),
    },
    "scm-rdcops-project-tracker": {   # RDC-OPS > PROJECT, 21-Dec-2026 (Karma projects)
        "PROJECT_ID": (120, _C), "LOCATION": (80, _C), "PROJECT_TYPE": (110, _C), "MODULE": (110, _C), "PROJECT": (320, _L),
        "DESCRIPTION": (320, _L), "DEPT": (70, _C), "STATUS": (95, _C), "PRIORITY": (80, _C), "PROGRESS_PCT": (90, _C),
        "TASKS_DONE": (80, _C), "TASKS_TOTAL": (80, _C), "TASKS": (300, _L), "TEAM_COUNT": (80, _C), "TEAM": (220, _L),
        "OWNER": (160, _L), "OWNER_ECODE": (100, _C), "ASSIGNED_BY": (150, _L), "BUSINESS_OWNER": (150, _L), "CMD_SUPPORT": (110, _C),
        "CREATED": (100, _C), "START_DATE": (100, _C), "END_DATE": (100, _C), "COMPLETED_DATE": (110, _C),
        "ACTUAL_DELIVERY_DATE": (120, _C), "BUDGET": (90, _C),
    },
    **{"rs-kra-" + k: _RS_KRA_LAYOUT for k in ("retail-operations", "hr", "retail-support", "retail-planning", "retail-finance",
                                               "retail-admin", "retail-it", "retail-inventory", "retail-allocation",
                                               "retail-marketing", "retail-logistics",
                                               "mohit-singhal", "dinesh-prasad", "ajay-kumar")},   # Retail Support > Y/N, 21-Dec-2026
    # Allocation > ALLOCATION > T_CODE and HR, 28-Dec-2026 (snowflake/scm-masters/load_alc_excels.py)
    "alc-tcode-function": {
        "S.NO": (50, _C), "LOC": (50, _C), "Dept": (90, _C), "Sub Dept": (105, _C), "Function Name": (185, _L),
        "Function (Activity)": (270, _L), "PATH-LOC": (420, _L), "HL": (80, _C), "APP": (140, _C), "T_Code": (80, _C),
        "Owner": (105, _L), "2nd Owner": (95, _L), "Super Owner": (120, _L),
    },
    "alc-hr-hierarchy": {
        "SN": (50, _C), "DEPT": (130, _L), "SUB-DEPT": (130, _L), "DESIGNATION (ROLE)": (230, _L), "DESIGNATION": (150, _L),
        "E CODE": (85, _C), "NAME": (210, _L), "MAIL-ID": (220, _L), "CONTACT NO": (110, _C), "REPORTING TO DIV HEAD": (170, _L),
        "CNT": (60, _C), "VACANT": (70, _C), "FUNCTION": (420, _L), "MAIN KRA OF DEPT": (420, _L),
        "DESG": (180, _L), "KRA": (460, _L), "FREQ (DAYS)": (80, _C), "TIME (HR)": (80, _C), "TTL TIME (HR)": (90, _C),
    },
    "alc-hr-team-kra": {
        "SN": (50, _C), "Date": (95, _C), "Title": (300, _L), "Task Type": (90, _C), "Start Time": (80, _C), "End Time": (80, _C),
        "Location Mode": (90, _C), "Location": (100, _C), "Department": (105, _C), "Sub Department": (130, _C), "KRA": (380, _L),
        "Frequency": (95, _C), "Frequency Day": (95, _C), "Budgeted Quantity": (95, _C),
    },
    "scm-rdcops-scrap-rate-master": {   # RDC-OPS > MASTER > CENTRAL, 28-Dec-2026
        "S NO.": (60, _C), "RDC": (120, _C), "VENDOR NAME": (210, _L), "GST NO": (150, _C), "VENDOR CODE": (110, _C), "ITEM": (210, _L),
        "UNIT OF MEASUREMENT": (130, _C), "RATE": (80, _C),
    },
    "scm-rdcops-yes-no": {   # RDC-OPS > Y/N, same day: the DAILY KRA list
        "LOC": (140, _L), "EMP NAME": (160, _L), "E-CODE": (85, _C), "Department": (100, _C), "Sub Department": (120, _L),
        "SUB-DEPT": (90, _C), "Title": (380, _L), "Task Type": (95, _C), "Frequency": (95, _C), "DAY": (100, _C),
    },
    "scm-logops-cla-hr": {   # LOG-OPS > HR, same day (FRK-CLA HIERARCHY; CLA HIERARCHY, both tabs, since 21-Dec-2026)
        "S NO.": (60, _C), "DESIGNATION": (220, _L), "NAME": (180, _L), "E-CODE": (90, _C), "RESPONSIBILITY": (320, _L),
        "SHIFT": (90, _C), "IN TIME": (85, _C), "OUT TIME": (85, _C),
    },
    # ROUTE MASTER, both tabs of MXL and SXL (24-Dec-2026, V64150: "fix allign the table fix rows and columns size, still the hl column
    # showing big"): every column a set width, names left, codes / counts centred, km / litres / rupees right; one line per row (the
    # cells do not wrap: ROUTE_PAGES css in page_body, the full value in the cell's tooltip). HL (ROUTE DETAILS) is a narrow link column.
    **{code: _ROUTE_LAYOUT for code in ("scm-route-master", "scm-route-master-sxl")},
}


# Calculated columns (17-Dec-2026, V64150, ROUTE MASTER MXL / SXL SUMMARY): "int day * PER DAY/VEH.RENT", "int day * PER DAY/DRV.SALY."
# and Total Route Cost RT = itself + those two. Worked out when the page reads the rows (not stored), so they follow every reload.
# sheet key -> [(new heading or an existing one to replace, [[factor headings], ...] added up)]
_ROUTE_CALC = [
    ("INT DAY VEH.RENT (₹)", [["INT DAY", "PER DAY/VEH.RENT"]]),
    ("INT DAY DRV.SALY. (₹)", [["INT DAY", "PER DAY/DRV.SALY."]]),
    ("Total Route Cost RT (₹)", [["Total Route Cost RT (₹)"], ["INT DAY", "PER DAY/VEH.RENT"], ["INT DAY", "PER DAY/DRV.SALY."]]),
]
# ALL ROUTES (same day, "its should also replicate in the all routes tabs also the total will match with the summary total"): the same
# two columns on each route's TOTAL (ROUND TRIP) row, from its SUMMARY row ("S>" = a SUMMARY heading); that row's Total Route Cost RT
# = the Excel's + both, so it equals the SUMMARY's. Milestone rows stay as in the Excel.
# TOTAL (ONE WAY) row (same day, "will be the half of TOTAL (ROUND TRIP) for these two coulmns"): both columns at half ("W" = 0.5 there,
# 1 on ROUND TRIP), and its total gets the halves too, so it stays half of the ROUND TRIP total as in the Excel.
_ROUTE_ALL_CALC = [
    ("INT DAY VEH.RENT (₹)", [["W", "S>INT DAY", "S>PER DAY/VEH.RENT"]]),
    ("INT DAY DRV.SALY. (₹)", [["W", "S>INT DAY", "S>PER DAY/DRV.SALY."]]),
    ("Total Route Cost RT (₹)", [["Total Route Cost RT (₹)"], ["W", "S>INT DAY", "S>PER DAY/VEH.RENT"],
                                 ["W", "S>INT DAY", "S>PER DAY/DRV.SALY."]]),
]
_ROUTE_ALL_JOIN = {"sl": "S>SL NO.", "route": "ROUTE NO.", "loc": "Milestone / Location"}
CALC = {code: {"SUMMARY": _ROUTE_CALC, "ALL-ROUTES": _ROUTE_ALL_CALC} for code in ("scm-route-master", "scm-route-master-sxl")}
JOIN = {code: {"ALL-ROUTES": _ROUTE_ALL_JOIN} for code in ("scm-route-master", "scm-route-master-sxl")}


def _calc_cols(code, spec):
    own = lambda s: {_norm(c["name"]).upper(): c["i"] for c in s["columns"] if not c.get("calc")}   # noqa: E731  (the Excel's own columns)
    summ = next((own(s) for s in spec.get("sheets", []) if s.get("key") == "SUMMARY"), {})

    def pos(n, idx):   # a heading -> its VALS index; "S>heading" -> "s<index>" on the SUMMARY sheet; "W" -> the row weight "w"
        if n == "W":
            return "w"
        return "s%d" % summ[_norm(n[2:]).upper()] if n.startswith("S>") else idx[_norm(n).upper()]

    for s in spec.get("sheets", []):
        todo = CALC.get(code, {}).get(s.get("key"))
        if not todo:
            continue
        cols = s["columns"]
        idx = own(s)
        jn = JOIN.get(code, {}).get(s.get("key"))
        if jn:
            try:
                s["join"] = {k: int(str(pos(v, idx)).lstrip("s")) for k, v in jn.items()}
            except KeyError:
                continue   # a heading it joins on is gone: the tab stays as in the Excel
        for name, terms in todo:
            try:
                calc = [[pos(n, idx) for n in t] for t in terms]
            except KeyError:
                continue   # the Excel no longer has a factor: leave the column out
            old = next((c for c in cols if _norm(c["name"]).upper() == _norm(name).upper()), None)
            if old is not None:
                old["calc"] = calc
                continue
            last = cols[-1]
            n = max(int(c["col"][1:]) for c in cols) + 1
            cols.append({"col": "C%03d" % n, "i": -1, "name": name, "groups": [], "fmt": "num", "bg": last.get("bg"), "fg": last.get("fg"),
                         "sqlnum": True, "dp": 2, "calc": calc})
    return spec


# Route master layout (18-Dec-2026, V64150), after the calculated columns, both reports:
# - "Mileage" before RT Diesel (Litres), SUMMARY: the vehicle's km per litre, one value per report (MXL 5.6, SXL 6.7)
# - Total Route Cost RT (₹) renamed VEHICLE TOTAL EXPENSE and shown last, both tabs (its KPI card too)
# - SUMMARY's four rent / salary columns: "first two vehicle columns then two driver saly columns"
MILEAGE = {"scm-route-master": 5.6, "scm-route-master-sxl": 6.7}
_TOTAL_OLD, _TOTAL_NEW = "TOTAL ROUTE COST RT (₹)", "VEHICLE TOTAL EXPENSE"
_RENT_ORDER = ["PER DAY/VEH.RENT", "INT DAY VEH.RENT (₹)", "PER DAY/DRV.SALY.", "INT DAY DRV.SALY. (₹)"]


def _route_layout(code, spec):
    if code not in MILEAGE:
        return spec
    for s in spec.get("sheets", []):
        cols = s.get("columns") or []
        up = lambda c: _norm(c.get("name")).upper()   # noqa: E731
        tot = next((c for c in cols if up(c) in (_TOTAL_OLD, _TOTAL_NEW)), None)
        if tot is not None:
            tot["name"] = _TOTAL_NEW
            cols.remove(tot)
            cols.append(tot)
            for k in s.get("kpi") or []:
                if len(k) > 2 and k[2] and re.fullmatch(k[2], "Total Route Cost RT (₹)", re.I):
                    k[1], k[2] = _TOTAL_NEW, _TOTAL_NEW
        if s.get("key") != "SUMMARY":
            continue
        rent = [next((c for c in cols if up(c) == n), None) for n in _RENT_ORDER]
        if all(rent):
            at = min(cols.index(c) for c in rent)
            for c in rent:
                cols.remove(c)
            cols[at:at] = rent
        diesel = next((i for i, c in enumerate(cols) if up(c) == "RT DIESEL (LITRES)"), None)
        if diesel is not None and not any(up(c) == "MILEAGE" for c in cols):
            n = max(int(c["col"][1:]) for c in cols) + 1
            ref = cols[diesel]
            cols.insert(diesel, {"col": "C%03d" % n, "i": -1, "name": "Mileage", "groups": [], "fmt": "num", "bg": ref.get("bg"),
                                 "fg": ref.get("fg"), "sqlnum": True, "dp": 1, "const": MILEAGE[code]})
    return spec


# Route link (24-Dec-2026, V64150, both route masters: "add a hyperlink column ... for each row in the summary ... connected with the all
# routes tab: the user clicks the FARRUKH NAGAR DC, AHMEDABAD HUB hyperlink cell, it shows that exact route's details in the all routes
# section"): SUMMARY column ROUTE DETAILS after TO, "VIEW ROUTE-n" opening ALL ROUTES filtered on ROUTE NO. = ROUTE-n. ALL ROUTES' FROM /
# TO are codes (DH24 -> DL01), not SUMMARY's names, so the route number is the match (SL NO. n = ROUTE-n, as the ALL ROUTES join).
ROUTE_LINK = ("scm-route-master", "scm-route-master-sxl")


def _route_links(code, spec):
    if code not in ROUTE_LINK:
        return spec
    sh = {s.get("key"): s for s in spec.get("sheets", [])}
    summ, allr = sh.get("SUMMARY"), sh.get("ALL-ROUTES")
    if not summ or not allr:
        return spec
    up = lambda c: _norm(c.get("name")).upper()   # noqa: E731
    cols = summ["columns"]
    sl = next((c for c in cols if up(c) == "SL NO."), None)
    to = next((i for i, c in enumerate(cols) if up(c) == "TO"), None)
    fr = next((c for c in cols if up(c) == "FROM"), None)
    fi = next((i for i, c in enumerate(allr["columns"]) if up(c) == "ROUTE NO."), None)
    if (sl is None or to is None or fr is None or fi is None or min(sl.get("i", -1), fr.get("i", -1), cols[to].get("i", -1)) < 0
            or any(c.get("link") for c in cols)):
        return spec
    n = max(int(c["col"][1:]) for c in cols) + 1
    cols.insert(to + 1, {"col": "C%03d" % n, "i": -1, "name": "ROUTE DETAILS", "groups": list(cols[to].get("groups") or []),
                         "fmt": "text", "bg": cols[to].get("bg"), "fg": cols[to].get("fg"),
                         "link": {"sl": sl["i"], "a": fr["i"], "b": cols[to]["i"], "sheet": "ALL-ROUTES", "fi": fi}})
    return spec


def _drop_cols(code, spec):
    for s in spec.get("sheets", []):
        gone = {(c, _norm(n).upper()) for c, n in DROP_COLS.get(code, {}).get(s.get("key"), [])}
        if gone:
            s["columns"] = [c for c in s.get("columns", []) if (c.get("col"), _norm(c.get("name")).upper()) not in gone]
    return spec


def _default_view(code, spec):
    spec = _route_links(code, _col_order(code, _drop_kpi(code, _route_layout(code, _set_kpi(code, _calc_cols(code, _drop_cols(code, spec)))))))
    show = {_norm(n).upper() for n in DEFAULT_VIEW.get(code, [])}
    hide = {_norm(n).upper() for n in DEFAULT_HIDE.get(code, [])}
    lay = {_norm(k).upper(): v for k, v in LAYOUT.get(code, {}).items()}
    if not show and not hide and not lay:
        return spec
    for s in spec.get("sheets", []):
        sk = _norm(s.get("key")).upper()
        for c in s.get("columns", []):
            n = _norm(c.get("name")).upper()
            if (show and n not in show) or n in hide:
                c["xhide"] = True
            got = lay.get(sk + "|" + n) or lay.get(n)   # "<sheet key>|<heading>" first: one tab's own width (route ALL ROUTES)
            if got:
                c["cw"], c["al"] = got
    return spec


class MasterPack(LivePack):
    """A Logistics master workbook: LivePack whose spec follows the latest load (PULSE.SCM_MASTER_SPEC) and with KPI cards."""

    def __init__(self, spec, specs=None):
        code = spec["code"]
        self.master = code
        self.srcs = [s for _t, s in COMBINE[code][1]] if code in COMBINE else [code]   # the reports whose load this one shows
        view = _combine(code, specs or {code: spec}) if code in COMBINE else _default_view(code, spec)
        super().__init__("scmm-" + code, "%s/%s" % (API, code), "%s/%s" % (PAGE, code), view, view["title"],
                         lambda sql, p=None: _read(sql, p), self._sql_for, "", tree="dept:WAREHOUSE")

    def _sql_for(self, key):   # not used: _sql reads the current spec
        return _sheet_sql(self.master, self.sheet(key))

    def _sql(self, key):
        return _sheet_sql(self.master, self.sheet(key))

    def _src(self, s, d):
        """18-Dec-2026: a sheet of more than sopchk.BIG rows (BIN MASTER, ~216k) is paged in Snowflake (Pack._sql_page / _export_rows:
        SELECT C001.. FROM <_src> ... ORDER BY ROW_NO LIMIT 200). Pack._src is "V2RETAIL.PULSE." + table - here the table name is already
        full (V2RETAIL.PULSE.V2RETAIL.PULSE.X: "Object does not exist") and the columns are named C001..: the sheet's own SELECT, with
        its Excel row as ROW_NO."""
        sql = _sheet_sql(self.master, s).rsplit(" ORDER BY ", 1)[0]
        i = sql.index(" FROM ")
        row_no = "a.XL_ROW"
        if s.get("table"):   # the order column itself; newest-first (order_dir DESC) numbers the rows
            row_no = ("ROW_NUMBER() OVER (ORDER BY %s)" % _table_order(s)) if str(s.get("order_dir") or "").upper() == "DESC" \
                else _table_order(s)
        return "(%s, %s AS ROW_NO%s) t" % (sql[:i], row_no, sql[i:])

    def _kpi_rows(self, s, key, ctx, q, f):
        """The rows the KPI cards count. A big sheet: every row the search / filters leave, read in Snowflake (LivePack._data stops at
        MAX_ROWS = 20,000 - the cards counted 20,000 of BIN MASTER's ~216k bins)."""
        if s["rows"] <= BIG:
            return _apply(s, self._data(s, key, ctx), q, _filters(f, len(s["columns"])))
        binds = {}
        where, parts = self._where(s, ctx, q, _filters(f, len(s["columns"])), binds)
        mk = json.dumps([self.code, key, "kpi", self._meta(ctx.user_id)[1]] + parts, default=str)
        hit = Pack._MEM.get(mk)
        if hit and time.time() - hit[0] < CACHE_SECONDS:
            return hit[1]
        # only the columns the cards count (21-Dec-2026: ARTICLE MASTER KIDS is ~479k rows x 120 columns); the others stay None
        cols = s["columns"]
        need = sorted({i for k in s.get("kpi") or [] for p in ([k[2]] if len(k) > 2 and k[2] else [])
                       + ([k[4]["w"]] if len(k) > 4 and isinstance(k[4], dict) and k[4].get("w") else [])
                       + ([k[4]["split"], k[4]["one"]] if len(k) > 4 and isinstance(k[4], dict) and k[4].get("split") else [])
                       + ([k[4]["row"][0]] if len(k) > 4 and isinstance(k[4], dict) and k[4].get("row") else [])
                       for i in (_date_idx(cols, p) if k[0] in ("expired", "due30") else _idx(cols, p))}) or [0]
        sql = "select %s from %s %s" % (", ".join(cols[i]["col"] for i in need), self._src(s, None),
                                         ("where " + " and ".join(where)) if where else "")
        try:
            names, raw = _read(sql, binds or None)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(502, "%s could not be read from Snowflake: %s" % (self.tag, str(e)[:300])) from e
        up = [str(n).upper() for n in names]
        at = {i: up.index(cols[i]["col"]) for i in need}
        rows = [[r[at[i]] if i in at else None for i in range(len(cols))] for r in raw]
        if len(Pack._MEM) > 60:
            Pack._MEM.clear()
        Pack._MEM[mk] = (time.time(), rows)
        return rows

    def _pick_list(self, tile, s, key, ctx, q, f):
        """A "distinct" card's values with their row counts (KPI_PICK), for the page to list and filter on. Counted on the search and the
        OTHER columns' filters, as a column's filter list is: picking one designation still shows the rest. pick = {col: the column's
        index, vals: [[label, rows, [the cell values it stands for]], ...]}, the most rows first."""
        pat = next((k[2] for k in s.get("kpi") or [] if k[0] == "distinct" and k[1] == tile["l"]), None)
        ii = _idx(s["columns"], pat) if pat else []
        if not ii:
            return
        got = {}
        for r in _apply(s, self._data(s, key, ctx), q, _filters(f, len(s["columns"])), skip=ii[0]):
            v = r[ii[0]]
            label = "(BLANK)" if _blank(v) else _norm(v).upper()   # as the card counts them: any case / spacing is one value
            n, raws = got.get(label, (0, set()))
            got[label] = (n + 1, raws | {"" if v is None else str(v)})
        tile["pick"] = {"col": ii[0], "vals": [[a, n, sorted(raws)] for a, (n, raws) in
                                               sorted(got.items(), key=lambda x: (x[0] == "(BLANK)", -x[1][0], x[0]))]}

    def _set_spec(self, spec):
        spec = _default_view(self.master, spec)
        self.spec = spec
        self.by_key = {s["key"]: s for s in spec["sheets"]}

    def _meta(self, uid, d=None):
        hit = Pack._MEM.get(("meta", self.code, None))
        if hit and time.time() - hit[0] < 300:
            return hit[1]
        _names, raw = self._run("meta", "SELECT REPORT, TO_VARCHAR(LOADED_AT, 'YYYY-MM-DD HH24:MI'), SPEC FROM %s WHERE REPORT IN (%s)"
                                % (SPEC_TABLE, ", ".join("'%s'" % s for s in self.srcs if _SAFE.match(s))), {}, [], len(self.srcs), uid)
        ref = max([str(r[1]) for r in raw if r[1]] or ["-"])   # a combined report: the latest of its loads
        specs = {}
        for rep, _at, sp in raw:
            try:
                sp = json.loads(sp)
                if sp.get("sheets"):
                    specs[rep] = sp
            except (TypeError, ValueError):
                pass
        if self.master in COMBINE:
            if all(s in specs for s in self.srcs):
                self.spec = _combine(self.master, specs)
                self.by_key = {s["key"]: s for s in self.spec["sheets"]}
        elif self.master in specs:
            self._set_spec(specs[self.master])
        s0 = (self.spec.get("sheets") or [{}])[0]
        if s0.get("ref_col") and s0.get("table") and _OWN_TABLE.match(s0["table"]) and _SQL_COL.match(s0["ref_col"]):
            # a report on Snowflake tables as they are (ARTICLE MASTER, 21-Dec-2026): their own refresh time, not a load's
            _n, rr = self._run("meta-ref", "SELECT TO_VARCHAR(MAX(%s), 'YYYY-MM-DD HH24:MI') FROM %s%s"
                               % (s0["ref_col"], s0["table"], _table_where(s0)), {}, [], 1, uid)
            ref = str(rr[0][0] or "-") if rr else ref
        out = ({"title": self.tag}, ref)
        Pack._MEM[("meta", self.code, None)] = (time.time(), out)
        return out

    def _routes(self):
        super()._routes()

        @self.router.get("/{key}/kpi")
        def kpi(key: str, q: str = "", f: str = "", ol: int = 0, ctx: Ctx = Depends(VIEW)):
            self._meta(ctx.user_id)
            s = self.sheet(key)
            if ol and self.master in scm_oneliner.KPI:   # its one-liner dashboard's own cards (29-Dec-2026)
                s = dict(s, kpi=scm_oneliner.KPI[self.master])
            rows = [r for r in self._kpi_rows(s, key, ctx, q, f) if not _is_total(r)]
            t = tiles(s, rows)
            if table_only(self.master):
                t = important(t, s)
            for one in t:
                if one["l"] in KPI_PICK.get(self.master, ()) and s["rows"] <= BIG:
                    self._pick_list(one, s, key, ctx, q, f)
            return {"key": key, "tiles": t}


# 18-Dec-2026 (V64150: "SCM > RDC-OPS > MASTER, Y/N, MAKER/CHECKER: all reports have the dashboard and table tab but the user only wants
# the table tab, so remove the dashboard ... and keep only important KPI in the table tab"): every RDC-OPS master (code scm-rdcops-*)
# opens as the table only (no Dashboard / Table switch) and its cards are the headline ones: no "top 3 values" breakdown card, no
# LINES row count where two other cards say more, at most 5.
RDCOPS = "scm-rdcops-"
HUBOPS = "scm-hubops-"   # 30-Dec-2026: HUB OPS, as RDC-OPS
MAX_TILES = 5


RS_KRA = "rs-kra-"   # 21-Dec-2026: Retail Support > Y/N, the KRA planned blocks per department - table only, as RDC-OPS


ALC = ("alc-hr-", "alc-tcode-")   # 28-Dec-2026: Allocation > ALLOCATION > HR / T_CODE, the team's Excels - table only too


def table_only(code):
    return str(code or "").startswith((RDCOPS, HUBOPS, RS_KRA) + ALC)


def important(out, s):
    kinds = {k[1]: k[0] for k in s.get("kpi") or []}
    keep = [t for t in out if kinds.get(t["l"]) != "top"]
    if sum(1 for t in keep if t["l"] != "LINES") >= 2:
        keep = [t for t in keep if t["l"] != "LINES"]
    return keep[:MAX_TILES]


# ---- KPI cards (the kinds: snowflake/scm-masters/load_scm_masters.py, above REPORTS)
def _idx(cols, pat):
    band, _, name = pat.rpartition(">")
    try:
        return [i for i, c in enumerate(cols) if re.fullmatch(name, _norm(c["name"]), re.I)
                and (not band or any(re.fullmatch(band, _norm(g), re.I) for g in c.get("groups") or []))]
    except re.error:
        return []


def _date_idx(cols, pat):
    """A band name = its date columns; else the columns the pattern names."""
    band = [i for i, c in enumerate(cols) if c["fmt"] == "date" and any(_norm(g).upper() == _norm(pat).upper() for g in c.get("groups") or [])]
    return band or _idx(cols, pat)


_PH = {"", "-", "_", "--", "NA", "N/A", "NIL", "#N/A"}   # placeholders count as blank (a "-" vehicle is no vehicle)


def _blank(v):
    return v is None or str(v).strip().upper() in _PH


def _num(v):
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _iso(v):
    s = "" if v is None else str(v).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return s[:10]
    if re.fullmatch(r"\d{5}(\.0+)?", s) and 20000 < float(s) < 80000:   # an Excel date serial
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(float(s)))).isoformat()
    return None


def inr(x, dp=0):
    """Indian digit grouping: 12,34,567."""
    neg, x = x < 0, abs(x)
    s = ("%.*f" % (dp, x)) if dp else "%d" % round(x)
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = head + "," + tail
    return ("-" if neg else "") + whole + ("." + frac if frac else "")


def tiles(s, rows):
    cols = s["columns"]
    now = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)   # India's calendar day
    t0, t30 = now.date().isoformat(), (now.date() + datetime.timedelta(days=30)).isoformat()
    out = []
    for k in s.get("kpi") or []:
        kind, label = k[0], k[1]
        pat = k[2] if len(k) > 2 else None
        arg = k[3] if len(k) > 3 else None
        opt = k[4] if len(k) > 4 and isinstance(k[4], dict) else {}
        rs = rows
        if opt.get("w"):
            wi = _idx(cols, opt["w"])
            rs = [r for r in rows if any(not _blank(r[i]) for i in wi)]
        if opt.get("row"):   # [column, regex]: only the rows whose value in that column matches (route ALL ROUTES TOTAL rows)
            ri, rx = _idx(cols, opt["row"][0]), re.compile(opt["row"][1], re.I)
            rs = [r for r in rs if any(rx.fullmatch(_norm(r[i])) for i in ri)]
        ii = (_date_idx(cols, pat) if kind in ("expired", "due30") else _idx(cols, pat)) if pat else []
        if pat and not ii:
            continue   # the Excel no longer has that column
        # 24-Dec-2026 (route masters): one value of opt["one"] shown (a hub picked) -> a card per opt["split"] value (each DC)
        if opt.get("split"):
            si, oi = _idx(cols, opt["split"]), _idx(cols, opt["one"])
            if si and oi and len({_norm(r[oi[0]]).upper() for r in rs if not _blank(r[oi[0]])}) == 1:
                parts = sorted({_norm(r[si[0]]) for r in rs if not _blank(r[si[0]])}, key=str.upper)
                if parts:   # one card, a line per DC: "FRK : 906" / "KOL : 2,040"
                    lines, tip = [], []
                    rest = {a: b for a, b in opt.items() if a not in ("split", "one", "row", "w")}   # the factor "x" (rows already cut)
                    for p in parts:
                        sub = [r for r in rs if _norm(r[si[0]]).upper() == p.upper()]
                        one = tiles({"columns": cols, "kpi": [[kind, label, pat, arg, rest]]}, sub)
                        if one:
                            short = _DC_SHORT.get(p.upper()) or re.sub(r"\s+DC$", "", p, flags=re.I)
                            lines.append("%s%s%s" % (short, _DC_SEP, one[0]["v"]))
                            tip.append("%s: %s" % (p, one[0]["v"]))
                    if lines:
                        out.append({"l": label, "v": "\n".join(lines), "c": " sm dcs",
                                    "t": "%s per DC (one %s picked) - %s" % (label, _norm(opt["one"]), "; ".join(tip))})
                    continue
        v, cls, tip = "", "", ""
        if kind == "count":
            v = inr(len(rs))
        elif kind == "distinct":
            v = inr(len({_norm(r[ii[0]]).upper() for r in rs if not _blank(r[ii[0]])}))
        elif kind in ("sum", "avg", "max", "sum_inr", "avg_inr"):
            xs = [x for x in (_num(r[ii[0]]) for r in rs) if x is not None]
            base = kind.split("_")[0]
            x = sum(xs) if base == "sum" else (sum(xs) / len(xs) if xs else 0) if base == "avg" else (max(xs) if xs else 0)
            x *= float(opt.get("x") or 1)   # a factor (route SUMMARY 1-WAY EXPENSE = half the round trip's)
            dp = 1 if base == "avg" and abs(x) < 1000 and x % 1 else 0
            v = ("₹ " if kind.endswith("_inr") else "") + inr(x, dp)
        elif kind == "eq":
            want = {w.strip().upper() for w in str(arg or "").split("|")}
            v = inr(sum(1 for r in rs if any(_norm(r[i]).upper() in want for i in ii)))
        elif kind == "has":
            rx = re.compile(str(arg or ""), re.I)
            v = inr(sum(1 for r in rs if any(not _blank(r[i]) and rx.search(str(r[i])) for i in ii)))
        elif kind == "nonblank":
            v = inr(sum(1 for r in rs if any(not _blank(r[i]) for i in ii)))
        elif kind in ("expired", "due30"):
            n = 0
            for r in rs:
                ds = [d for d in (_iso(r[i]) for i in ii) if d]
                ex = any(d < t0 for d in ds)
                if (kind == "expired" and ex) or (kind == "due30" and not ex and any(t0 <= d <= t30 for d in ds)):
                    n += 1
            names = ", ".join(_norm(cols[i]["name"]) for i in ii)
            v = inr(n)
            if kind == "expired":
                cls, tip = (" xbad" if n else " xgood"), "Rows with a date before today in: " + names
            else:
                cls, tip = (" xwarn" if n else ""), "Rows with a date in the next 30 days (none past) in: " + names
        elif kind == "top":
            cnt = Counter(_norm(r[ii[0]]).upper() for r in rs if not _blank(r[ii[0]]))
            v = " · ".join("%s %s" % (a, inr(b)) for a, b in cnt.most_common(3)) or "-"
            cls = " sm"
        else:
            continue
        out.append({"l": label, "v": v, "c": cls, "t": tip})
    return out


# ---- the reports (from the repo spec; each one's spec is refreshed from Snowflake when its page reads it)
def _load_specs():
    try:
        with open(SPEC_JSON, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        print("SCM master reports: no spec (%s)" % e, flush=True)
        return {}


_SPECS = _load_specs()


class KraAllPack(MasterPack):
    """KRA - ALL DEPARTMENTS: its department tabs are the sub activity tracker Excel (30-Dec-2026, rs_kra_tracker.py)."""

    def __init__(self, spec, specs=None):
        super().__init__(rs_kra_tracker.apply(spec), specs)

    def _set_spec(self, spec):
        super()._set_spec(rs_kra_tracker.apply(spec))

    def _meta(self, uid, d=None):
        return super()._meta(uid, d)[0], rs_kra_tracker.AS_OF

    def _data(self, s, key, ctx, d=None):   # not cached: the links are the ones this user may open
        return rs_kra_tracker.rows(s, ctx) if s.get("tracker") else super()._data(s, key, ctx, d)


PACKS = {code: (KraAllPack if code == rs_kra_tracker.CODE else MasterPack)(spec, _SPECS) for code, spec in _SPECS.items()}
routers = [p.router for p in PACKS.values()]


def page_body(body, code):
    """The Retail Ops report page (rsmp/index.html, as app.py serves it) for one master report: its API, title, the SCM back link, the
    KPI cards script."""
    p = PACKS[code]
    title = html.escape(p.spec["title"])
    if table_only(code):   # RDC-OPS: the table only - no Dashboard view, no Dashboard / Table switch
        body = body.replace('<body class="dash" ', '<body class="" ', 1)
        body = re.sub(r'<div class="views"[^>]*>.*?</div>', "", body, count=1, flags=re.S)
    body = scm_oneliner.detail_switch(body, code)   # LOG-OPS > MASTER: Dashboard opens the one-liner dashboard (29-Dec-2026)
    files = [(_SPECS.get(s) or {}) for _t, s in COMBINE[code][1]] if code in COMBINE else [p.spec]
    src = html.escape("Logistics master · %s · " % " + ".join(os.path.basename(f.get("file") or f.get("source") or "") for f in files))
    tree, back = "dept:WAREHOUSE|SCM", "/reports?tree=dept:WAREHOUSE\">Back to SCM"
    # route masters (24-Dec-2026, V64150: "make the cards shorter, the cards will show in one line"): one row of equal cards; a
    # per-DC card (hub picked) shows a line per DC
    one_line = ("#scmm-tiles{grid-auto-flow:column;grid-template-columns:none;grid-auto-columns:minmax(105px,1fr);overflow-x:auto}"
                "#scmm-tiles .rs-tile{padding:6px 8px}#scmm-tiles .rs-tile .v{font-size:17px}"
                "#scmm-tiles .rs-tile.dcs .v{white-space:pre-line;font-size:12.5px;line-height:1.35;padding-top:2px}"
                # 24-Dec-2026 (V64150: "fix the rows and columns size"): the table at its set widths (LAYOUT), every row one line high
                # (width 1px: the table is the sum of its columns - stretched to the page, the spare width went to the HL column)
                "#wrap table{table-layout:fixed;width:1px!important;min-width:0!important}"
                "#wrap tbody td{white-space:nowrap!important;overflow:hidden;text-overflow:ellipsis;height:22px;line-height:22px;"
                "padding-top:0;padding-bottom:0}") \
        if code in ROUTE_PAGES else ""
    if code.startswith(RS_KRA):   # Retail Support > Y/N (21-Dec-2026): its source line; the page's own Retail Support back link stays
        src = html.escape("Retail Support KRA planned blocks · Snowflake PULSE.RS_KRA_PLANNED_BLOCKS · ")
        if code == rs_kra_tracker.CODE:
            src = html.escape("Sub activity tracker · %s · person tabs: Snowflake PULSE.RS_KRA_TABS · " % rs_kra_tracker.FILE)
        tree, back = "custom:retailsupport|Retail Support", "/reports?tree=custom:retailsupport\">Back to Retail Support"
    if code.startswith(ALC):   # Allocation > ALLOCATION > HR / T_CODE (28-Dec-2026)
        src = html.escape("Allocation · %s · " % (p.spec.get("source") or ""))
        tree, back = "custom:allocation|Allocation", "/reports?tree=custom:allocation\">Back to Allocation"
    return (body.replace("/api/v1/hr-manpower-plan", "%s/%s" % (API, code))
            .replace("Hierarchy Tracker - Manpower Plan", title)
            .replace("BGT vs ACT vs EXCESS per role · territory / zone / cluster / store · ", src)
            .replace("custom:retailsupport|Retail Support", tree)
            .replace("<body ", "<body data-colpick ", 1)   # 17-Dec-2026: the "Columns" picker (show / hide columns) on every SCM master
            .replace("/reports?tree=custom:retailsupport\">Back to Retail Support", back)
            .replace("</head>", "<style>.tabgrp.one>b{display:none}"   # just the Excel's sheet tabs
                     ".rs-tile.xwarn{background:#FFF2CC;color:#7A5200}.rs-tile.xwarn .l{color:#7A5200}"
                     ".rs-tile.sm .v{font-size:14px;padding-top:4px;line-height:1.3}" + one_line +
                     "</style></head>", 1)
            .replace('<script src="/rsmp/rs-grid.js"></script>',
                     '<script src="/rsmp/rs-grid.js"></script><script src="/rsmp/scm-master-kpi.js"></script>', 1))
