"""ALL VEHICLE MASTER REPORT in the Excel's own format (16-Dec-2026, V64150: SCM > LOG-OPS > MASTER > 01-VEHICLE MASTER - "2 reports ...
the exact excel format" of 01-ALL-VEHICLE MASTER REPORT.xlsx; the tree version was dropped the same day). KPI cards on top, counted
from the filtered rows: pulse/rsmp/scm-veh-kpi.js.

Page /scm-vehicle-master (the Retail Ops report page, pulse/rsmp/index.html: a tab per sheet, Excel-coloured grouped headings, Excel-style
column filters, freeze / sort / hide, Excel export), data API /api/v1/scm-vehicle-master. Two tabs = the workbook's two visible sheets:
V2 MASTER-RDC and V2 MASTER-HUB - the same 23 columns under 2 heading bands (VEHICLE DETAILS, ONLINE PAPER DETAILS; PHYSICAL PAPER
and VEHICLE TOOL DETAILS removed 18-Dec-2026), rows in the Excel's order, no TOTAL row (a master list). Dates show as in the Excel (d-Mon-yyyy);
NOT REQ / _ / OK stay as typed. Read live from V2RETAIL.PULSE.SCM_VEHICLE_MASTER_RPT (snowflake/scm-vehicle-master/load_vehicle_master.py).

24-Dec-2026 (V64150: "use this excel data and update the vehicle master report ... i need exact excel data nothing else"): the page now
shows VEHICLE ONLINE PAPER MASTER REPORT-2026.xlsx exactly - one tab V2 MASTER, its 13 columns under VEHICLE DETAILS, its 123 rows in
the Excel's order - read from V2RETAIL.PULSE.SCM_VEHICLE_MASTER_XL (snowflake/scm-vehicle-master/load_online_paper_master.py). The RDC /
HUB tabs, station, EMI, brand and ONLINE PAPER DETAILS columns are gone (that workbook has none of them)."""
from .mis_explorer_engine import make_reader
from .rs_live import LivePack

TABLE = "V2RETAIL.PULSE.SCM_VEHICLE_MASTER_XL"
API, PAGE = "/api/v1/scm-vehicle-master", "/scm-vehicle-master"
TITLE = "ALL VEHICLE MASTER REPORT"
REPORT_CODE = "scm-vehicle-master"

_read, _connect = make_reader("scm-vehicle-master")

B_VEH, B_ON = "VEHICLE DETAILS", "ONLINE PAPER DETAILS"
_BG = {B_VEH: "#DDEBF7", B_ON: "#E2EFDA"}
# (column, Excel heading, band, fmt) in the sheet's order. 18-Dec-2026 (V64150): the PHYSICAL PAPER DETAILS and VEHICLE TOOL DETAILS
# sections "totally" and the VEH RANGE / MONTHLY EMI/RENT columns removed from the page (still loaded in the table, not shown)
# 24-Dec-2026: exactly the V2 MASTER sheet's 13 columns, headings as in the Excel
COLS = [("S_NO", "S. NO", B_VEH, "num"), ("VEHICLE_NO", "VEHICLE NO", B_VEH, "text"), ("SIZE", "SIZE", B_VEH, "text"),
        ("TANK_SIZE", "TANK SIZE", B_VEH, "text"), ("VEH_AVG_KM", "VEH AVG./ KM", B_VEH, "text"),
        ("VEHICLE_OWNER", "VEHICLE OWNER", B_VEH, "text"), ("CHASIS_NUMBER", "CHASIS NUMBER", B_VEH, "text"),
        ("ENGINE_NUMBER", "ENGINE NUMBER", B_VEH, "text"), ("MODEL_NO", "MODEL NO", B_VEH, "text"), ("FUEL", "FUEL", B_VEH, "text"),
        ("MODEL_YEAR", "MODEL YEAR", B_VEH, "text"), ("REGN_START_DATE", "REGISTRATION START DATE", B_VEH, "date"),
        ("REGN_END_DATE", "END DATE", B_VEH, "date")]
SHEETS = [("V2", "V2 MASTER")]


def _col(c, name, band, fmt):
    out = {"col": c, "groups": [band], "name": name, "fmt": fmt, "bg": _BG[band], "gbg": [_BG[band]]}
    if fmt == "num":
        out["dp"] = 0
    return out


def _spec():
    cols = [_col(*c) for c in COLS]
    return {"source": "Logistics Excel VEHICLE ONLINE PAPER MASTER REPORT-2026.xlsx (PULSE.SCM_VEHICLE_MASTER_XL)", "loaded_at": "", "xlsx": True,
            "sheets": [{"key": k, "sheet": tab, "kind": "one", "title": "%s - %s" % (TITLE, tab), "depth": 2, "store_col": None,
                        "rows": 2000, "export": True, "nosub": True, "columns": [dict(c) for c in cols]} for k, tab in SHEETS]}


def _sheet_sql(key):
    sel = ", ".join("TO_VARCHAR(%s) AS %s" % (c, c) if f not in ("num",) else c for c, _n, _b, f in COLS)
    return "SELECT %s FROM %s ORDER BY XL_ROW" % (sel, TABLE)   # one tab: the whole sheet


PACK = LivePack(REPORT_CODE.replace("-", ""), API, PAGE, _spec(), TITLE, lambda sql, p=None: _read(sql, p),
                {k: _sheet_sql(k) for k, _t in SHEETS},
                "SELECT TO_VARCHAR(MAX(LOADED_AT), 'YYYY-MM-DD HH24:MI') FROM %s" % TABLE, tree="dept:WAREHOUSE")
router = PACK.router
