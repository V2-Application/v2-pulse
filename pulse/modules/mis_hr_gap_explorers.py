"""Retail Support GAP REPORT in the Excel format (10-Dec-2026, V65022: "change the format of this report, I want the Excel format
like CURRENT MRST DISPLAY GAP"): the four Retail HR gap reports of Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT,
each as a MIS explorer grid with the Excel's heading bands (STORE DETAILS / STORE NAPS / DC EXECUTIVE ...), frozen store
columns, TOTAL rows, Tree by zone / territory and an Excel download in the same layout. Page /mis/hr-gap?rpt=<code>, opened
inside the report page (pulse-misxl.js). Same pattern as mis_hr_retail_explorer.py (HR DASHBOARD ONE LINER).

    hr-gap-seat   SEAT BGT VS ACT MANPOWER - GAP REPORT        PULSE.V_HR_SEAT_BGT_VS_ACT      (store)
    hr-gap-naps   NAPS BGT VS ACT GAP REPORT                   PULSE.V_HR_NAPS_BGT_VS_ACT      (store)
    hr-gap-geo    GEO FACING ATTENDANCE GAP REPORT             PULSE.V_HR_GEO_ATTENDANCE       (store)
    hr-gap-punch  BASED LOCATION VS PUNCH LOCATION GAP REPORT  PULSE.V_HR_PUNCH_LOCATION_GAP   (employee)
    hr-gap-mngmt     MANAGEMENT GAP REPORT                     PULSE.V_HR_MNGMT_GAP_REPORT      (store) } 11-Dec-2026: GRC PEND
    hr-gap-nonmngmt  NON MANAGEMENT GAP REPORT                 PULSE.V_HR_NON_MNGMT_GAP_REPORT  (store) } PO WISE look + folds
    hr-gap-absent    LOC._ABSENT TD/MTD GAP REPORT             PULSE.HR_LOC_ABSENT_GAP          (location) HR > ATTENDANCE
    hr-gap-attend    LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT  PULSE.HR_LOC_ATTEND_GAP          (location) HR > ATTENDANCE
    hr-gap-bgt       LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT  PULSE.V_HR_LOC_BGT_GAP           (location) HR > ATTENDANCE
    hr-gap-empabs    LOC_EMP._TD/MTD ABSENT GAP REPORT         PULSE.HR_LOC_EMP_ABSENT_GAP      (employee) HR > ATTENDANCE
    hr-gap-sepage    LAST PUNCH VS. SEPERATION HIGH AGEING     PULSE.HR_SEP_AGEING_GAP          (employee) HR > ATTENDANCE

DATA: the same views the Masters grids (hr-seat-bgt-vs-act, hr-naps-bgt-vs-act, hr-geo-attendance, hr-punch-location-gap)
read - V2 Parivar HRMS, refreshed by their own tasks. Nothing is copied. A row = a row of the view (S.N. = the view's order).
TOTAL / SUB TOTAL add the counts up; COMP% on totals = ACT / BGT of the rows inside (GEO), NAPS COMP% = the rows' average
(the view's NAPS COMP% is not NAPS ACT / NAPS BGT, so it cannot be rebuilt from the totals).

ACCESS: as the master grids - everyone who sees the Retail Support folder (every role holds mis.view).
Heading bands: the default layout below until a MIS admin saves another one (config table PULSE.HR_GAP_CFG_<code>).
"""
import collections
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
_read, _connect = make_reader("mis-hr-gap")

# store columns of the three store reports (the Excel's A..Q), all in the STORE DETAILS band
_STORE = [("S_N", "S.N."), ("ST_CD", "ST-CD"), ("ST_NM", "ST-NAME"), ("STATE", "STATE"), ("STORE_AREA", "STORE AREA"),
          ("LOC_TYPE", "LOC TYPE"), ("TERRITORY", "TERRITORY"), ("ZONE", "ZONE"), ("ZM_NM", "ZM NM"), ("CLUSTER", "CLUSTER"),
          ("CM_NAME", "CM_NAME"), ("REGION", "REGION"), ("RM", "RM"), ("NEW_ST_OP_MONTH", "NEW ST.OP.MONTH"),
          ("NEW_ST_OP_DATE", "NEW ST.OP.DATE"), ("ST_STATUS", "ST-STATUS"), ("OLD_NEW", "OLD/NEW")]
_STORE_LV = collections.OrderedDict([
    ("ZONE", ("ZONE", "ZONE", "ZM_NM")), ("TERRITORY", ("TERRITORY", "TERRITORY", None)),
    ("REGION", ("REGION", "REGION", "RM")), ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")),
    ("ST", ("STORE", "ST_CD", "ST_NM")), ("STATUS", ("ST-STATUS", "ST_STATUS", None)), ("OLD_NEW", ("OLD / NEW", "OLD_NEW", None))])


def _slug(s):
    return re.sub(r"[^A-Z0-9]+", "_", s.upper()).strip("_")


class _Spec:
    """One report: columns in the Excel's order. col(): a view column shown as it is (a Detail column, blank on TOTAL rows);
    num(): a number that adds up (or `sql`) - each under its heading band."""

    def __init__(self, code, title, view, grain):
        self.code, self.title, self.view, self.grain = code, title, view, grain
        self.items = []          # ("d", column, label, band) | ("m", measure dict, band)
        self.ref_col = "LAST_REFRESHED"   # the view's refresh-time column
        self.formats = None      # default column formats (saved formats win) - None = the engine's plain look
        self.outline = None      # default column folds {column id: 1} ([+] / [-], folded at first)

    def col(self, c, label, band):
        self.items.append(("d", c, label, band))

    def num(self, c, label, band, sql=None, fmt="q"):
        m = {"id": "g_" + c.lower(), "col": c, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
             "sql": sql or f"SUM({c})", "band": band, "shown": True}
        self.items.append(("m", m, band))

    @property
    def measures(self):
        return [x[1] for x in self.items if x[0] == "m"]

    @property
    def dims(self):
        return [(x[1], x[2]) for x in self.items if x[0] == "d"]

    def layout(self):
        """The Excel's heading bands, in its order; a column without a band is a single full-height heading."""
        order, groups = [], []
        for x in self.items:
            cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
            band = x[3] if x[0] == "d" else x[2]
            order.append(cid)
            if not band:
                continue
            if groups and groups[-1]["name"] == band:
                groups[-1]["cols"].append(cid)
            else:
                groups.append({"name": band, "cols": [cid]})
        out = {"order": order, "groups": groups, "frozen": self.frozen}
        if self.outline:
            out["outline"] = dict(self.outline)
        return out


SPECS = collections.OrderedDict()

# ── SEAT BGT VS ACT MANPOWER ──
s = _Spec("hr-gap-seat", "SEAT BGT VS ACT MANPOWER - GAP REPORT", f"{SCH}.V_HR_SEAT_BGT_VS_ACT", ["ST_CD"])
for c, lab in _STORE:
    s.col(c, lab, "STORE DETAILS")
for c, lab in [("BGT_SEAT_MASTER", "BGT AS PER SEAT BGT-MASTER"), ("TTL_EMP_ACT", "TTL EMP ACT."), ("TTL_EMP_VACANT", "TTL EMP VACANT"),
               ("TTL_EXCESS_DESG_EMP", "TTL EXCESS DESG EMP"), ("WRONG_DEPT_UPDATED", "WRONG DEPARTMENT UPDATED"),
               ("TTL_EMP_AVAILABLE", "TTL EMP AVAILABLE"), ("TTL_MNPR_SHORT_EXCESS", "TTL MNPR SHORT/EXCESS")]:
    s.num(c, lab, "MANPOWER")
s.col("LAST_REFRESHED", "LAST REFRESHED", None)
s.levels, s.frozen, s.tiles = _STORE_LV, {"_d_S_N": 1, "_d_ST_CD": 1, "_d_ST_NM": 1}, {
    "T_ST": "COUNT(*)", "T_BGT": "SUM(BGT_SEAT_MASTER)", "T_ACT": "SUM(TTL_EMP_ACT)", "T_GAP": "SUM(TTL_MNPR_SHORT_EXCESS)"}
SPECS[s.code] = s

# ── NAPS BGT VS ACT ──
s = _Spec("hr-gap-naps", "NAPS BGT VS ACT GAP REPORT", f"{SCH}.V_HR_NAPS_BGT_VS_ACT", ["ST_CD"])
for c, lab in _STORE:
    s.col(c, lab, "STORE DETAILS")
s.num("STORE_NAPS_BGT", "BGT", "STORE NAPS")
s.num("STORE_NAPS_ACT", "ACT", "STORE NAPS")
s.num("STORE_NAPS_SH_EX", "SH/EX", "STORE NAPS")
s.num("NAPS_COMP_PCT", "NAPS COMP%", "STORE NAPS", sql="ROUND(AVG(NAPS_COMP_PCT), 1)", fmt="d")   # rows: the view's value; totals: average
for d in ["DC EXECUTIVE", "TINNY/WINNY - LOBM", "SG", "CASHIER", "HK", "LOBM", "HANDLER", "COMMANDO-LOBM", "COMMANDO-DC EXECUTIVE"]:
    p = "NAPS_" + _slug(d)
    s.num(p + "_BGT", "BGT", d)
    s.num(p + "_V2_PAYROLL", "V2 PAYROLL", d)
    s.num(p + "_SH_EX", "SH/EX", d)
s.col("LAST_REFRESHED", "LAST REFRESHED", None)
s.levels, s.frozen, s.tiles = _STORE_LV, {"_d_S_N": 1, "_d_ST_CD": 1, "_d_ST_NM": 1}, {
    "T_ST": "COUNT(*)", "T_BGT": "SUM(STORE_NAPS_BGT)", "T_ACT": "SUM(STORE_NAPS_ACT)", "T_GAP": "SUM(STORE_NAPS_SH_EX)"}
SPECS[s.code] = s

# ── GEO FACING ATTENDANCE ──
s = _Spec("hr-gap-geo", "GEO FACING ATTENDANCE GAP REPORT", f"{SCH}.V_HR_GEO_ATTENDANCE", ["ST_CD"])
for c, lab in _STORE:
    s.col(c, lab, "STORE DETAILS")
_B = "TTL PRESENT ATT. MANPOWER"
s.num("ATT_MANPOWER_BGT", "BGT", _B)
s.num("ATT_MANPOWER_ACT", "ACT", _B)
s.num("ATT_MANPOWER_COMP_PCT", "COMP%", _B, sql="COALESCE(ROUND(SUM(ATT_MANPOWER_ACT) * 100 / NULLIF(SUM(ATT_MANPOWER_BGT), 0), 0), 0)")   # = the view's value on a row
s.num("ATT_MANPOWER_SHT_EXC", "SHT/EXC", _B)
for p, band in [("PRESENT", "PRESENT"), ("ABSENT", "ABSENT"), ("MIS", "MIS"), ("QTR_DAY_ABSENT", "QUARTER DAY ABSENT"),
                ("HALF_DAY_ABSENT", "HALF DAY ABSENT"), ("GF", "GF"), ("OTHER_LOC_PUNCH", "OTHER LOCATION PUNCHING")]:
    s.num(p + "_TD", "TD", band)
    s.num(p + "_MTD", "MTD", band)
s.col("ATTENDANCE_TD", "ATTENDANCE TD DATE", None)
s.col("LAST_REFRESHED", "LAST REFRESHED", None)
s.levels, s.frozen, s.tiles = _STORE_LV, {"_d_S_N": 1, "_d_ST_CD": 1, "_d_ST_NM": 1}, {
    "T_ST": "COUNT(*)", "T_BGT": "SUM(ATT_MANPOWER_BGT)", "T_ACT": "SUM(ATT_MANPOWER_ACT)", "T_GAP": "SUM(ATT_MANPOWER_SHT_EXC)"}
SPECS[s.code] = s

# ── BASED LOCATION VS PUNCH LOCATION (one row per employee) ──
s = _Spec("hr-gap-punch", "BASED LOCATION VS PUNCH LOCATION GAP REPORT", f"{SCH}.V_HR_PUNCH_LOCATION_GAP", ["EMP_ID"])
for c, lab in [("S_N", "S.NO."), ("EMP_ID", "EMP ID"), ("EMP_NAME", "EMPLOYEE NAME"), ("DEPARTMENT", "DEPARTMENT"),
               ("DESIGNATION", "DESIGNATION"), ("DOJ", "DOJ")]:
    s.col(c, lab, "EMPLOYEE")
s.num("AGING", "AGING", "EMPLOYEE", sql="ROUND(AVG(AGING), 0)")   # an employee's aging; on totals the average
for c, lab in [("REPORTING_EMP_ID", "REPORTING EMP. ID"), ("REPORTING_MANAGER", "REPORTING MANAGER")]:
    s.col(c, lab, "EMPLOYEE")
for c, lab in [("LOC_TYPE", "LOC TYPE"), ("JOINED_LOCATION", "JOINED LOCATION"), ("JOINED_LOCATION_NAME", "JOINED LOCATION NAME"),
               ("TERRITORY", "TERRITORY"), ("ZONE", "ZONE"), ("CLUSTER", "CLUSTER"), ("ST_OP_MONTH", "ST. OP. MONTH"),
               ("ST_OP_DATE", "ST. OP. DATE"), ("STORE_STATUS", "STORE STATUS")]:
    s.col(c, lab, "LOCATION")
for c, lab in [("LAST_PUNCH_DATE", "LAST PUNCH DATE"), ("LAST_PUNCH_LOCATION_CODE", "LAST PUNCH LOCATION CODE"),
               ("LAST_PUNCH_LOCATION_NAME", "LAST PUNCH LOCATION NAME"), ("LOCATION_GAP", "LOCATION GAP"),
               ("LOCATION_GAP_STATUS", "LOCATION GAP STATUS"), ("ACTION_REQUIRED", "ACTION REQUIRED"), ("REMARK", "REMARK")]:
    s.col(c, lab, "LAST PUNCH & GAP")
s.num("EMPLOYEES", "EMPLOYEES", None, sql="COUNT(*)")
s.col("LAST_REFRESHED", "LAST REFRESHED", None)
s.levels = collections.OrderedDict([
    ("ZONE", ("ZONE", "ZONE", None)), ("TERRITORY", ("TERRITORY", "TERRITORY", None)), ("CLUSTER", ("CLUSTER", "CLUSTER", None)),
    ("ST", ("JOINED LOCATION", "JOINED_LOCATION", "JOINED_LOCATION_NAME")), ("DEPT", ("DEPARTMENT", "DEPARTMENT", None)),
    ("DESIG", ("DESIGNATION", "DESIGNATION", None)), ("GAP_STATUS", ("LOCATION GAP STATUS", "LOCATION_GAP_STATUS", None)),
    ("ACTION", ("ACTION REQUIRED", "ACTION_REQUIRED", None)), ("EMP", ("EMPLOYEE", "EMP_ID", "EMP_NAME"))])
s.frozen = {"_d_S_N": 1, "_d_EMP_ID": 1, "_d_EMP_NAME": 1}
s.tiles = {"T_ST": "COUNT(*)", "T_GAP": "COUNT_IF(LOCATION_GAP_STATUS <> 'Joined Location')",
           "T_ACT": "COUNT_IF(ACTION_REQUIRED ILIKE 'Verify%')", "T_BGT": "COUNT(DISTINCT JOINED_LOCATION)"}
SPECS[s.code] = s

# ── MANAGEMENT / NON MANAGEMENT GAP REPORT (11-Dec-2026, Pinku: "MANAGEMENT GAP REPORT same like" the SEAT BGT VS ACT grid -
# the T&A - GRC PEND PO WISE look with collapsible columns; then "NON MANAGEMENT GAP REPORT same like this"). The masters
# hr-mngmt-gap-report / hr-non-mngmt-gap-report: one row per store, each role a band of BGT / ACT (V2 PAYROLL for some
# non-management roles, as the master heads it) / SH/EX / AGEING. AGEING adds up on TOTAL / ZONE / TERRITORY rows, as the
# masters' ZONE / TERRITORY views do.
# Look (as /mis/hr-seat-gap): #DDEBF7 headings, key columns yellow, white cells, every SH/EX below 0 red; TOTAL / band row /
# Calibri 8 are the grid's own. Folds (closed at first): LOC TYPE + AREA, TERRITORY NM, ZM NM + OP DT and each role's AGEING.
_G_HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "wr": 1}
_G_YEL = dict(_G_HEAD, bg="#FFFF00")
_G_CELL = {"bg": "#FFFFFF", "fc": "#000000"}
_G_RED = {"t": "cell", "op": "lt", "v1": 0, "s": {"fc": "#FF0000", "b": 1}}
_MG_STORE = [("ST_CD", "ST-CD"), ("ST_NAME", "ST-NAME"), ("STATE", "STATE"), ("LOC_TYPE", "LOC TYPE"), ("AREA", "AREA"),
             ("TERRITORY", "TERRITORY"), ("TERRITORY_NM", "TERRITORY NM"), ("ZONE", "ZONE"), ("ZM_NM", "ZM NM"),
             ("OP_DT", "OP DT"), ("LOC_STATUS", "LOC STATUS")]


def _mgap_spec(code, title, view, roles):
    """roles: [(column prefix, band, ACT label)] in the master's order; the first is the TTL block."""
    s = _Spec(code, title, view, ["ST_CD"])
    for c, lab in _MG_STORE:
        s.col(c, lab, "STORE DETAILS")
    for p, band, act in roles:
        for sfx, lab in [("BGT", "BGT"), ("ACT", act), ("SH_EX", "SH/EX"), ("AGEING", "AGEING")]:
            s.num(f"{p}_{sfx}", lab, band)
    s.col("REFRESHED_AT", "REFRESHED AT", None)
    s.ref_col = "REFRESHED_AT"
    s.levels = collections.OrderedDict([
        ("ZONE", ("ZONE", "ZONE", "ZM_NM")), ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_NM")),
        ("ST", ("STORE", "ST_CD", "ST_NAME")), ("STATUS", ("LOC STATUS", "LOC_STATUS", None)),
        ("LOC_TYPE", ("LOC TYPE", "LOC_TYPE", None)), ("STATE", ("STATE", "STATE", None))])
    s.frozen = {"_d_ST_CD": 1, "_d_ST_NAME": 1}
    s.tiles = {"T_ST": "COUNT(*)", "T_BGT": "SUM(TTL_BGT)", "T_ACT": "SUM(TTL_ACT)", "T_GAP": "SUM(TTL_SH_EX)"}
    yel = {"_d_ST_CD", "_d_ST_NAME", "_d_LOC_STATUS", "g_ttl_bgt", "g_ttl_act", "g_ttl_sh_ex"}
    s.formats = {}
    for x in s.items:
        cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
        f = {"head": dict(_G_YEL if cid in yel else _G_HEAD), "cell": dict(_G_CELL)}
        if x[0] == "d" and x[1] not in ("ST_NAME", "ZM_NM", "TERRITORY_NM"):
            f["cell"]["al"] = "c"
        if x[0] == "m":
            f["num"] = {"dec": 0, "sep": "in"}
            if cid.endswith("_sh_ex"):
                f["rules"] = [dict(_G_RED)]
        s.formats[cid] = f
    s.outline = {k: 1 for k in ["_d_LOC_TYPE", "_d_AREA", "_d_TERRITORY_NM", "_d_ZM_NM", "_d_OP_DT"]
                 + [f"g_{p.lower()}_ageing" for p, _b, _a in roles]}
    SPECS[s.code] = s


_mgap_spec("hr-gap-mngmt", "MANAGEMENT GAP REPORT", f"{SCH}.V_HR_MNGMT_GAP_REPORT",
           [(p, b, "ACT") for p, b in [("TTL", "TOTAL MANAGEMENT"), ("LCM", "LCM"), ("SM", "SM"), ("BENCH_SM", "BENCH-SM"),
                                       ("ASM", "ASM"), ("BENCH_ASM", "BENCH-ASM"), ("LP", "LP"), ("FM", "FM"),
                                       ("INTERNAL", "INTERNAL"), ("DC_HEAD", "DC HEAD"), ("COMMANDO_SM", "COMMANDO-SM"),
                                       ("COMMANDO_ASM", "COMMANDO-ASM")]])
_mgap_spec("hr-gap-nonmngmt", "NON MANAGEMENT GAP REPORT", f"{SCH}.V_HR_NON_MNGMT_GAP_REPORT",
           [("TTL", "TOTAL NON MANAGEMENT", "ACT"), ("HEAD_CASHIER", "HEAD CASHIER", "ACT"), ("ELECTRICIAN", "ELECTRICIAN", "ACT"),
            ("INTERNAL", "INTERNAL", "ACT"), ("CASHIER", "CASHIER", "ACT"), ("LOBM", "LOBM", "ACT"),
            ("TINNY_WINNY_LOBM", "TINNY/WINNY - LOBM", "ACT"), ("DC_EXECUTIVE", "DC EXECUTIVE", "ACT"),
            ("HK", "HK", "V2 PAYROLL"), ("SG", "SG", "V2 PAYROLL"), ("CUSTOMER_RETURN", "CUSTOMER RETURN", "V2 PAYROLL"),
            ("EXECUTIVE", "EXECUTIVE", "V2 PAYROLL"), ("CSD", "CSD", "V2 PAYROLL"), ("COMMANDO_CASHIER", "COMMANDO-CASHIER", "ACT"),
            ("COMMANDO_LOBM", "COMMANDO-LOBM", "ACT"), ("COMMANDO_FM", "COMMANDO-FM", "ACT"), ("COMMANDO_DCH", "COMMANDO-DCH", "ACT"),
            ("COMMANDO_DC_EXECUTIVE", "COMMANDO-DC EXECUTIVE", "ACT"), ("COMMANDO_HEAD_CASHIER", "COMMANDO-HEAD CASHIER", "ACT")])

# ── LOC._ABSENT TD/MTD GAP REPORT (11-Dec-2026, Pinku: the Excel "LOC._ABSENT TD MTD GAP REPORT-2026-12-08", sheet LOC. WISE,
# "exactly Excel format with colour"): one row per location (store / hub / DC / HO) - active employees, absent today (TD),
# ACT - TD and absent days month to date (26th..report date), then the ATR / RCA / HR REMARKS columns the HR team fills.
# PULSE.V_HR_LOC_ABSENT_GAP (snowflake/hr-attendance/01_v_hr_loc_absent_gap.sql). Look as the Excel: peach (#F8CBAD) bold
# headings / SUBTOTAL, ABSENT band and column before ATR yellow, red rows (page CSS), ATR / RCA / HR REMARKS headings green
# #92D050, numbers centred; RCA folded behind [+] as in the Excel's outline. Filed in HR > ATTENDANCE (deploy/add_hr_loc_absent_gap.sql).
_A_HEAD = {"al": "c", "bg": "#F8CBAD", "fc": "#000000", "b": 1, "wr": 1}   # theme accent 2 + 60%
_A_GRN = dict(_A_HEAD, bg="#92D050")
# reads the stored copy PULSE.HR_LOC_ABSENT_GAP (02_hr_loc_absent_gap_table.sql, task 09:30 / 15:30 IST): the view itself
# recomputes a month of HRMS attendance on every read and the page sat on "Loading..."
s = _Spec("hr-gap-absent", "LOC._ABSENT TD/MTD GAP REPORT", f"{SCH}.HR_LOC_ABSENT_GAP", ["LOC_CD"])
for c, lab in [("LOC_CD", "LOC CD"), ("LOC_NM", "LOC NM"), ("LOC_TYPE", "LOC TYPE"), ("LOC_STATUS", "LOC STATUS")]:
    s.col(c, lab, None)
s.num("ACT_EMP", "ACT EMP.", None)
for c in ("TD", "DIFF", "MTD"):
    s.num(c, c, "ABSENT")
for c, lab in [("ATR", "ATR"), ("RCA", "RCA"), ("HR_REMARKS", "HR REMARKS"), ("REPORT_DATE", "REPORT DATE"), ("REFRESHED_AT", "REFRESHED AT")]:
    s.col(c, lab, None)
s.ref_col = "REFRESHED_AT"
s.levels = collections.OrderedDict([
    ("LOC_TYPE", ("LOC TYPE", "LOC_TYPE", None)), ("STATUS", ("LOC STATUS", "LOC_STATUS", None)),
    ("ST", ("LOCATION", "LOC_CD", "LOC_NM"))])
s.frozen = {"_d_LOC_CD": 1, "_d_LOC_NM": 1}
s.tiles = {"T_ST": "COUNT(*)", "T_BGT": "SUM(ACT_EMP)", "T_ACT": "SUM(TD)", "T_GAP": "SUM(MTD)"}
s.formats = {}
for x in s.items:
    cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
    f = {"head": dict(_A_GRN if cid in ("_d_ATR", "_d_RCA", "_d_HR_REMARKS") else _A_HEAD), "cell": dict(_G_CELL, ff="Calibri", fs=8)}
    if cid not in ("_d_LOC_NM", "_d_ATR", "_d_HR_REMARKS"):
        f["cell"]["al"] = "c"
    if x[0] == "m":
        f["num"] = {"dec": 0, "sep": "in"}
    s.formats[cid] = f
s.outline = {"_d_RCA": 1, "_d_REPORT_DATE": 1, "_d_REFRESHED_AT": 1}
SPECS[s.code] = s

# ── LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT (11-Dec-2026, Pinku: the Excel "LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT-2026-12-08",
# sheet LOC. WISE): one row per location - active employees vs employees attended on the report date (Present / MIS / Half or
# Quarter Day Absent), DIFF. = ACT - ATTEND, then RCA / ATR / HR REMARKS for HR. Stored copy PULSE.HR_LOC_ATTEND_GAP
# (snowflake/hr-attendance/03_hr_loc_attend_gap.sql, task 09:30 / 15:30 IST). Look as the Excel: peach headings, TD band over
# ACT EMP. / ACT ATTEND. (yellow, page CSS), DIFF. heading yellow, yellow column before RCA, RCA / ATR / HR REMARKS green,
# numbers right-aligned as in the sheet; HR REMARKS folded behind [+] as in the Excel's outline.
s = _Spec("hr-gap-attend", "LOC._ACT EMP. VS. ACT ATTEND. GAP REPORT", f"{SCH}.HR_LOC_ATTEND_GAP", ["LOC_CD"])
for c, lab in [("LOC_CD", "LOC CD"), ("LOC_NM", "LOC NM"), ("LOC_TYPE", "LOC TYPE"), ("LOC_STATUS", "LOC STATUS")]:
    s.col(c, lab, None)
s.num("ACT_EMP", "ACT EMP.", "TD")
s.num("ACT_ATTEND", "ACT ATTEND.", "TD")
s.num("DIFF", "DIFF.", None)
for c, lab in [("RCA", "RCA"), ("ATR", "ATR"), ("HR_REMARKS", "HR REMARKS"), ("REPORT_DATE", "REPORT DATE"), ("REFRESHED_AT", "REFRESHED AT")]:
    s.col(c, lab, None)
s.ref_col = "REFRESHED_AT"
s.levels = collections.OrderedDict([
    ("LOC_TYPE", ("LOC TYPE", "LOC_TYPE", None)), ("STATUS", ("LOC STATUS", "LOC_STATUS", None)),
    ("ST", ("LOCATION", "LOC_CD", "LOC_NM"))])
s.frozen = {"_d_LOC_CD": 1, "_d_LOC_NM": 1}
s.tiles = {"T_ST": "COUNT(*)", "T_BGT": "SUM(ACT_EMP)", "T_ACT": "SUM(ACT_ATTEND)", "T_GAP": "SUM(DIFF)"}
s.formats = {}
for x in s.items:
    cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
    head = _A_GRN if cid in ("_d_RCA", "_d_ATR", "_d_HR_REMARKS") else dict(_A_HEAD, bg="#FFFF00") if cid == "g_diff" else _A_HEAD
    f = {"head": dict(head), "cell": dict(_G_CELL, ff="Calibri", fs=8)}
    if x[0] == "m":
        f["num"] = {"dec": 0, "sep": "in"}
        f["cell"]["al"] = "r"
    elif cid == "_d_LOC_STATUS":
        f["cell"]["al"] = "c"
    s.formats[cid] = f
s.outline = {"_d_HR_REMARKS": 1, "_d_REPORT_DATE": 1, "_d_REFRESHED_AT": 1}
SPECS[s.code] = s

# ── LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT (11-Dec-2026, Pinku: the Excel "LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT-2026-12-08",
# sheet STORE): one row per location - seat budget (PULSE.HR_SEAT_MASTER) vs active HRMS employees (the Excel heads that column
# ACT ATTEND.), DIFF. = BGT - ACT, then ATR / RCA for HR. View PULSE.V_HR_LOC_BGT_GAP (snowflake/hr-attendance/04_*.sql), read
# live (no attendance rows, ~0.5 s). Look as the Excel: peach headings, DIFF. heading yellow, yellow column before ATR, ATR /
# RCA green, numbers centred.
s = _Spec("hr-gap-bgt", "LOC._BGT EMP. VS. ACT ATTEND. GAP REPORT", f"{SCH}.V_HR_LOC_BGT_GAP", ["LOC_CD"])
for c, lab in [("LOC_CD", "LOC CD"), ("LOC_NM", "LOC NM"), ("LOC_TYPE", "LOC TYPE"), ("LOC_STATUS", "LOC STATUS")]:
    s.col(c, lab, None)
s.num("BGT_EMP", "BGT EMP.", None)
s.num("ACT_ATTEND", "ACT ATTEND.", None)
s.num("DIFF", "DIFF.", None)
for c, lab in [("ATR", "ATR"), ("RCA", "RCA"), ("REFRESHED_AT", "REFRESHED AT")]:
    s.col(c, lab, None)
s.ref_col = "REFRESHED_AT"
s.levels = collections.OrderedDict([
    ("LOC_TYPE", ("LOC TYPE", "LOC_TYPE", None)), ("STATUS", ("LOC STATUS", "LOC_STATUS", None)),
    ("ST", ("LOCATION", "LOC_CD", "LOC_NM"))])
s.frozen = {"_d_LOC_CD": 1, "_d_LOC_NM": 1}
s.tiles = {"T_ST": "COUNT(*)", "T_BGT": "SUM(BGT_EMP)", "T_ACT": "SUM(ACT_ATTEND)", "T_GAP": "SUM(DIFF)"}
s.formats = {}
for x in s.items:
    cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
    head = _A_GRN if cid in ("_d_ATR", "_d_RCA") else dict(_A_HEAD, bg="#FFFF00") if cid == "g_diff" else _A_HEAD
    f = {"head": dict(head), "cell": dict(_G_CELL, ff="Calibri", fs=8)}
    if x[0] == "m":
        f["num"] = {"dec": 0, "sep": "in"}
    if cid not in ("_d_LOC_CD", "_d_LOC_NM", "_d_ATR", "_d_RCA"):
        f["cell"]["al"] = "c"
    s.formats[cid] = f
s.outline = {"_d_REFRESHED_AT": 1}
SPECS[s.code] = s

# ── LOC_EMP._TD/MTD ABSENT GAP REPORT (11-Dec-2026, Pinku: the Excel "LOC_EMP._TD-MTD ABSENT GAP REPORT-2026-12-08", sheet
# EMP.-WISE): one row per employee absent at least once this attendance month - location, employee, department, designation,
# DOJ, absent TD / MTD, then ATR / HR REMARKS for HR. Stored copy PULSE.HR_LOC_EMP_ABSENT_GAP (snowflake/hr-attendance/
# 05_hr_loc_emp_absent_gap.sql, task 09:30 / 15:30 IST). Look as the Excel: light blue (#DDEBF7) bold headings, ABSENT band
# over TD / MTD yellow (page CSS), ATR / HR REMARKS green, DOJ / TD / MTD centred, SUBTOTAL light peach (page CSS).
_E_HEAD = dict(_A_HEAD, bg="#DDEBF7")   # theme accent 5 + 80%
s = _Spec("hr-gap-empabs", "LOC_EMP._TD/MTD ABSENT GAP REPORT", f"{SCH}.HR_LOC_EMP_ABSENT_GAP", ["EMP_CODE"])
for c, lab in [("LOC_CD", "LOC CD"), ("LOC_NM", "LOC NM"), ("LOC_TYPE", "LOC TYPE"), ("ST_STATUS", "ST-STATUS"),
               ("EMP_CODE", "EMP CODE"), ("EMP_NM", "EMP-NM"), ("DEPT", "DEPT."), ("SUB_DEPT", "SUB.-DEPT."), ("DESGN", "DESGN."),
               ("DOJ", "DOJ")]:
    s.col(c, lab, None)
s.num("TD", "TD", "ABSENT")
s.num("MTD", "MTD", "ABSENT")
for c, lab in [("ATR", "ATR"), ("HR_REMARKS", "HR REMARKS"), ("REPORT_DATE", "REPORT DATE"), ("REFRESHED_AT", "REFRESHED AT")]:
    s.col(c, lab, None)
s.ref_col = "REFRESHED_AT"
s.levels = collections.OrderedDict([
    ("LOC_TYPE", ("LOC TYPE", "LOC_TYPE", None)), ("STATUS", ("ST-STATUS", "ST_STATUS", None)),
    ("ST", ("LOCATION", "LOC_CD", "LOC_NM")), ("DEPT", ("DEPT.", "DEPT", None)), ("SUBDEPT", ("SUB.-DEPT.", "SUB_DEPT", None)),
    ("DESIG", ("DESGN.", "DESGN", None)), ("EMP", ("EMPLOYEE", "EMP_CODE", "EMP_NM"))])
s.frozen = {"_d_LOC_CD": 1, "_d_LOC_NM": 1, "_d_LOC_TYPE": 1, "_d_ST_STATUS": 1, "_d_EMP_CODE": 1, "_d_EMP_NM": 1}   # A..F frozen keeps the Excel order
s.tiles = {"T_ST": "COUNT(*)", "T_BGT": "COUNT(DISTINCT LOC_CD)", "T_ACT": "SUM(TD)", "T_GAP": "SUM(MTD)"}
s.formats = {}
for x in s.items:
    cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
    f = {"head": dict(_A_GRN if cid in ("_d_ATR", "_d_HR_REMARKS") else _E_HEAD), "cell": dict(_G_CELL, ff="Calibri", fs=8)}
    if x[0] == "m":
        f["num"] = {"dec": 0, "sep": "in"}
    if cid in ("_d_DOJ", "g_td", "g_mtd", "_d_ST_STATUS", "_d_REPORT_DATE", "_d_REFRESHED_AT"):
        f["cell"]["al"] = "c"
    s.formats[cid] = f
s.outline = {"_d_REPORT_DATE": 1, "_d_REFRESHED_AT": 1}
SPECS[s.code] = s

# ── LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT (14-Dec-2026, Pinku: the Excel "6.1.3-LAST PUNCH VS. SEPERATION HIGH AGEING
# GAP REPORT-2026-12-07", sheet SEPARATION-PEND): one row per employee separated in HRMS 4+ days after the last punch -
# location, employee, DOJ / DOL, department, designation, separation date, last punch, AGEING (days), then RCA / ATR / HR
# REMARKS for HR. Stored copy PULSE.HR_SEP_AGEING_GAP (snowflake/hr-attendance/07_hr_sep_ageing_gap.sql, task 09:30 / 15:30
# IST). Look as the Excel: blue (#BDD7EE, theme accent 5 + 60%) bold headings, yellow column before RCA (page CSS), RCA / ATR /
# HR REMARKS green, codes / dates / AGEING centred. AGEING on TOTAL rows = the average of the rows inside.
_S_HEAD = dict(_A_HEAD, bg="#BDD7EE")
s = _Spec("hr-gap-sepage", "LAST PUNCH VS. SEPERATION HIGH AGEING GAP REPORT", f"{SCH}.HR_SEP_AGEING_GAP", ["EMP_CODE"])
for c, lab in [("LOC_CD", "LOC CD"), ("LOC_NM", "LOC NM"), ("LOC_TYPE", "LOC TYPE"), ("OLD_NEW", "STATS OLD/NEW"),
               ("EMP_CODE", "EMP CODE"), ("EMP_NM", "EMP NM"), ("DOJ", "DOJ"), ("DOL", "DOL"), ("DEPT", "DEPT."),
               ("SUB_DEPT", "SUB.-DEPT."), ("DESGN", "DESGN."), ("EMP_STATUS", "EMP. STATUS (ACT/INACT)"),
               ("SEP_DATE", "SEPERATION DATE"), ("L_PUNCH_DATE", "L.PUNCH DATE")]:
    s.col(c, lab, None)
s.num("AGEING", "L.PUNCH VS. SEPERATION AGEING", None, sql="ROUND(AVG(AGEING), 0)")
for c, lab in [("RCA", "RCA"), ("ATR", "ATR"), ("HR_REMARKS", "HR REMARKS"), ("AGEING_BUCKET", "AGEING BUCKET"),
               ("REPORT_DATE", "REPORT DATE"), ("REFRESHED_AT", "REFRESHED AT")]:
    s.col(c, lab, None)
s.ref_col = "REFRESHED_AT"
s.levels = collections.OrderedDict([
    ("LOC_TYPE", ("LOC TYPE", "LOC_TYPE", None)), ("STATUS", ("STATS OLD/NEW", "OLD_NEW", None)),
    ("ST", ("LOCATION", "LOC_CD", "LOC_NM")), ("BUCKET", ("AGEING BUCKET", "AGEING_BUCKET", None)), ("DEPT", ("DEPT.", "DEPT", None)),
    ("SUBDEPT", ("SUB.-DEPT.", "SUB_DEPT", None)), ("DESIG", ("DESGN.", "DESGN", None)), ("EMP", ("EMPLOYEE", "EMP_CODE", "EMP_NM"))])
s.frozen = {"_d_LOC_CD": 1, "_d_LOC_NM": 1, "_d_LOC_TYPE": 1, "_d_OLD_NEW": 1, "_d_EMP_CODE": 1, "_d_EMP_NM": 1}   # A..F, as the Excel
s.tiles = {"T_ST": "COUNT(*)", "T_BGT": "COUNT(DISTINCT LOC_CD)", "T_ACT": "ROUND(AVG(AGEING), 0)", "T_GAP": "COUNT_IF(AGEING > 15)"}
s.formats = {}
for x in s.items:
    cid = "_d_" + x[1] if x[0] == "d" else x[1]["id"]
    f = {"head": dict(_A_GRN if cid in ("_d_RCA", "_d_ATR", "_d_HR_REMARKS") else _S_HEAD), "cell": dict(_G_CELL, ff="Calibri", fs=8)}
    if x[0] == "m":
        f["num"] = {"dec": 0, "sep": "in"}
    if cid not in ("_d_LOC_NM", "_d_EMP_NM", "_d_DEPT", "_d_SUB_DEPT", "_d_DESGN", "_d_EMP_STATUS", "_d_ATR", "_d_HR_REMARKS"):
        f["cell"]["al"] = "c"
    s.formats[cid] = f
s.outline = {"_d_AGEING_BUCKET": 1, "_d_REPORT_DATE": 1, "_d_REFRESHED_AT": 1}
SPECS[s.code] = s


def _make(spec):
    cache = {"at": 0.0, "val": None}

    def catalogue():
        groups = collections.OrderedDict()
        for m in spec.measures:
            groups.setdefault(m["band"] or m["label"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
        gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
        cols = sorted({m["col"] for m in spec.measures if m["sql"] != "COUNT(*)"} | {c for c, _l in spec.dims})
        return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}

    def meta(refresh=False):
        if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
            return cache["val"]
        _n, rows = _read(f"SELECT MAX({spec.ref_col}), COUNT(*) FROM {spec.view}")
        ref, n = rows[0] if rows else (None, 0)
        iso = ref.isoformat() if hasattr(ref, "isoformat") else str(ref or "")
        ready = None
        if n:
            ready = {"run_id": iso[:16].replace("T", " "), "as_of": iso[:10], "status": "OK", "started_at": None, "finished_at": iso,
                     "rows": int(n), "requested_by": None, "build_id": f"{iso}:{int(n)}"}
        val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": catalogue() if ready else None,
               "notices": [f"{spec.title} - Retail HR, from V2 Parivar HRMS ({spec.view.split('.')[-1]}). Last refreshed "
                           f"{iso[:16].replace('T', ' ')}. Same rows as the master grid; TOTAL / SUB TOTAL add the counts up."]}
        cache.update(at=time.time(), val=val)
        return val

    ex = Explorer(
        key="hrgap-" + spec.code, prefix=f"/api/v1/mis/hr-gap/{spec.code}", name=spec.title, read=_read, connect=_connect,
        meta=meta, source=lambda ready: spec.view, source_label=f"PULSE.{spec.view.split('.')[-1]} (V2 Parivar HRMS)",
        levels=spec.levels,
        presets={"store": [k for k in ("ZONE", "TERRITORY", "ST") if k in spec.levels],
                 "product": [k for k in spec.levels if k not in ("ZONE", "TERRITORY", "ST", "EMP")]},
        cfg_table=f"{SCH}.HR_GAP_CFG_" + _slug(spec.code),   # made by the engine on an admin's first save
        default_cols=[m["id"] for m in spec.measures], tile_sql=dict(spec.tiles),
        grain=spec.grain, first_dims=spec.dims, unique_grain=False, detail_levels=[],
        level_order={k: "1" for k in spec.levels},
        search=[k for k in ("ST", "ZONE", "TERRITORY", "CLUSTER", "EMP") if k in spec.levels], rank_sql="COUNT(*)",
        sort_re=r"^" + re.escape(spec.measures[0]["id"]) + r"$", file_stem=_slug(spec.code))
    engine_config = ex.config

    def config(refresh=False):
        """Until an admin saves a layout, the Excel's bands and column order are the layout (nothing is written)."""
        v = engine_config(refresh)
        if not v.get("updated_by"):
            v = dict(v, layout=dict(spec.layout(), **(v.get("layout") or {})))
        if spec.outline and not (v.get("layout") or {}).get("outline"):
            v = dict(v, layout=dict(v.get("layout") or {}, outline=dict(spec.outline)))
        if spec.formats:   # the spec's look under each column's saved format (saved keys win)
            fm = {k: dict(f) for k, f in spec.formats.items()}
            for k, f in (v.get("formats") or {}).items():
                fm[k] = dict(fm.get(k) or {}, **(f or {}))
            v = dict(v, formats=fm)
        return v

    ex.config = config
    return ex


EXPLORERS = {code: _make(spec) for code, spec in SPECS.items()}


def routers():
    return [e.router for e in EXPLORERS.values()]
