"""ALL VEHICLE MASTER REPORT in the Excel's own format (16-Dec-2026, V64150: SCM > LOG-OPS > MASTER > 01-VEHICLE MASTER - "2 reports ...
the exact excel format" of 01-ALL-VEHICLE MASTER REPORT.xlsx; the tree version was dropped the same day). KPI cards on top, counted
from the filtered rows: pulse/rsmp/scm-veh-kpi.js.

Page /scm-vehicle-master (the Retail Ops report page, pulse/rsmp/index.html: a tab per sheet, Excel-coloured grouped headings, Excel-style
column filters, freeze / sort / hide, Excel export), data API /api/v1/scm-vehicle-master. Two tabs = the workbook's two visible sheets:
V2 MASTER-RDC and V2 MASTER-HUB - the same 38 columns under the 4 heading bands (VEHICLE DETAILS, ONLINE PAPER DETAILS, PHYSICAL
PAPER DETAILS, VEHICLE TOOL DETAILS), rows in the Excel's order, no TOTAL row (a master list). Dates show as in the Excel (d-Mon-yyyy);
NOT REQ / _ / OK stay as typed. Read live from V2RETAIL.PULSE.SCM_VEHICLE_MASTER_RPT (snowflake/scm-vehicle-master/load_vehicle_master.py)."""
from .mis_explorer_engine import make_reader
from .rs_live import LivePack

TABLE = "V2RETAIL.PULSE.SCM_VEHICLE_MASTER_RPT"
API, PAGE = "/api/v1/scm-vehicle-master", "/scm-vehicle-master"
TITLE = "ALL VEHICLE MASTER REPORT"
REPORT_CODE = "scm-vehicle-master"

_read, _connect = make_reader("scm-vehicle-master")

B_VEH, B_ON, B_PH, B_TL = "VEHICLE DETAILS", "ONLINE PAPER DETAILS", "PHYSICAL PAPER DETAILS", "VEHICLE TOOL DETAILS"
_BG = {B_VEH: "#DDEBF7", B_ON: "#E2EFDA", B_PH: "#FCE4D6", B_TL: "#FFF2CC"}
# (column, Excel heading, band, fmt) in the sheet's order A..AL
COLS = [("S_NO", "S. NO", B_VEH, "num"), ("VEH_IS_AT", "VEH IS AT", B_VEH, "text"), ("VEHICLE_STATION", "VEHICLE STATION", B_VEH, "text"),
        ("VEHICLE_NO", "VEHICLE NO", B_VEH, "text"), ("SIZE", "SIZE", B_VEH, "text"), ("TANK_SIZE", "TANK SIZE", B_VEH, "text"),
        ("VEH_RANGE", "VEH RANGE", B_VEH, "text"), ("EMI_STATUS", "EMI STATUS", B_VEH, "text"), ("LAST_EMI_DATE", "LAST EMI DATE", B_VEH, "text"),
        ("MONTHLY_EMI_RENT", "MONTHLY EMI/RENT", B_VEH, "num"), ("VEHICLE_OWNER", "VEHICLE OWNER", B_VEH, "text"),
        ("CHASIS_NUMBER", "CHASIS NUMBER", B_VEH, "text"), ("ENGINE_NUMBER", "ENGINE NUMBER", B_VEH, "text"),
        ("VEHICLE_BRAND", "VEHICLE BRAND", B_VEH, "text"), ("MODEL_NO", "MODEL NO", B_VEH, "text"), ("FUEL", "FUEL", B_VEH, "text"),
        ("MODEL_YEAR", "MODEL YEAR", B_VEH, "text"), ("REGN_START_DATE", "REGISTRATION START DATE", B_VEH, "date"),
        ("REGN_END_DATE", "END DATE", B_VEH, "date"),
        ("ON_FITNESS", "FITNESS REGN", B_ON, "date"), ("ON_PUCC", "PUCC", B_ON, "date"), ("ON_ROAD_TAX", "ROAD TAX/TAX VALID UPTO", B_ON, "date"),
        ("ON_INSURANCE", "Insurance validity", B_ON, "date"), ("ON_PERMIT", "PERMIT Valid upto:", B_ON, "date"),
        ("ON_NP_AUTH", "NP Auth upto:", B_ON, "date"),
        ("PH_RC_STATUS", "R C STUTAS", B_PH, "text"), ("PH_PUCC", "PUCC", B_PH, "text"), ("PH_ROAD_TAX", "ROAD TAX", B_PH, "text"),
        ("PH_INSURANCE", "Insurance", B_PH, "text"), ("PH_PERMIT", "PERMIT", B_PH, "text"), ("PH_NP_PERMIT", "NP PERMIT", B_PH, "text"),
        ("PH_HSRP", "HIGH SECURITY NUMBER", B_PH, "text"), ("PH_REFLECTOR", "REFLECTOR", B_PH, "text"),
        ("TL_STPNY", "STPNY", B_TL, "text"), ("TL_JACK", "JACK", B_TL, "text"), ("TL_ROD", "ROD", B_TL, "text"),
        ("TL_SEAL_CUTTER", "SEAL CUTTER", B_TL, "text"), ("TL_TOOL_KIT", "TOOL KIT", B_TL, "text")]
SHEETS = [("RDC", "V2 MASTER-RDC"), ("HUB", "V2 MASTER-HUB")]


def _col(c, name, band, fmt):
    out = {"col": c, "groups": [band], "name": name, "fmt": fmt, "bg": _BG[band], "gbg": [_BG[band]]}
    if fmt == "num":
        out["dp"] = 0
    return out


def _spec():
    cols = [_col(*c) for c in COLS]
    return {"source": "Logistics Excel 01-ALL-VEHICLE MASTER REPORT.xlsx (PULSE.SCM_VEHICLE_MASTER_RPT)", "loaded_at": "", "xlsx": True,
            "sheets": [{"key": k, "sheet": tab, "kind": "one", "title": "%s - %s" % (TITLE, tab), "depth": 2, "store_col": None,
                        "rows": 2000, "export": True, "nosub": True, "columns": [dict(c) for c in cols]} for k, tab in SHEETS]}


def _sheet_sql(key):
    sel = ", ".join("TO_VARCHAR(%s) AS %s" % (c, c) if f not in ("num",) else c for c, _n, _b, f in COLS)
    return "SELECT %s FROM %s WHERE SHEET = '%s' ORDER BY XL_ROW" % (sel, TABLE, key)


PACK = LivePack(REPORT_CODE.replace("-", ""), API, PAGE, _spec(), TITLE, lambda sql, p=None: _read(sql, p),
                {k: _sheet_sql(k) for k, _t in SHEETS},
                "SELECT TO_VARCHAR(MAX(LOADED_AT), 'YYYY-MM-DD HH24:MI') FROM %s" % TABLE, tree="dept:WAREHOUSE")
router = PACK.router
