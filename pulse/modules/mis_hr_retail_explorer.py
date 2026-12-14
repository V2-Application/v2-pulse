"""HR DASHBOARD ONE LINER - sheet HR RETAIL as an Excel grid (09-Dec-2026, V64150: "create the same format detailed section report
like the Excel"): the MIS explorer page /mis/hr-retail - the Excel's column sections and 3-row headings (BLOCK / SUB-BLOCK /
column), one row per store in Detail, and the ZONE SUMMARY / TERRITORY SUMMARY sheets as the tree's Zone and Territory rows.
Opened from Reports > Retail Support > 03-RETAIL HR > Dashboard (report hr-retail-detailed).

DATA: V2RETAIL.PULSE.HR_RETAIL_EXP - a daily copy (task TSK_HR_RETAIL_DAILY, 07:45 and 13:45 IST, after the HRMS sync) of
PULSE.V_HR_RETAIL_ONE_LINER (snowflake/hr-retail/build_view.py: V2 Parivar HRMS in BRONZE.HRMS_*). Counts only.
BGV block: HRMS Candidate List of the daily HRMS sync (BRONZE.HRMS_CANDIDATE + HRMS_CANDIDATE_APPROVAL), see _BGV.
Blank columns (no source yet): RETAIL HR name, store area, handover ageing, op-date revision count, other-location
punching, gap remark.

ACCESS: HR, EXEC and PLATFORM only (mis.py includes the router with hr_only), like the report in the library - every role
holds mis.view, so the role check is added here.
"""
import collections
import re
import time

from fastapi import Depends, HTTPException

from ..iam.context import Ctx
from ..web import require
from .mis_explorer_engine import VIEW, Explorer, make_reader
from . import rs_hier

SCH = "V2RETAIL.PULSE"
T_DATA = f"{SCH}.HR_RETAIL_EXP"
AUDIENCE = {"HR", "EXEC", "PLATFORM"}

_read, _connect = make_reader("mis-hr-retail")
_META = {"at": 0.0, "val": None}


def hr_only(ctx: Ctx = Depends(require(VIEW))):
    if not (set(ctx.roles or []) & AUDIENCE) and not ctx.can("reports.tree.all"):
        raise HTTPException(403, "HR RETAIL is open to HR, EXEC and PLATFORM roles only.")
    return ctx


def _slug(s):
    return re.sub(r"[^A-Z0-9]+", "_", s.upper()).strip("_")


MEASURES = []


def _m(col, label, band, sql=None, fmt="q"):
    MEASURES.append({"id": "h_" + col.lower(), "col": col, "label": label, "kind": "measure", "fmt": fmt, "qty": False,
                     "sql": sql or f"SUM({col})", "band": band, "shown": True})


def _mid(cid, col, label, band, sql=None):
    """A measure with a fixed column id (kept when the source column changes)."""
    _m(col, label, band, sql=sql)
    MEASURES[-1]["id"] = cid


def _ratio(cid, num, den, label, band):
    MEASURES.append({"id": cid, "col": num, "label": label, "kind": "measure", "fmt": "p", "qty": False,
                     "sql": f"SUM({num}) * 100 / NULLIF(SUM({den}), 0)", "band": band, "shown": True})


# ---- the Excel's sections, in its order (row 1 / row 2 headings -> band "BLOCK / SUB-BLOCK", row 3 -> label)
_m("ST_CNT", "TOTAL STORES", "STATUS", sql="COUNT(*)")
_m("ST_ACTIVE", "ACTIVE STORES", "STATUS", sql="COUNT_IF(ST_STATUS = 'Active')")
_m("ST_UPC", "UPC STORES", "STATUS", sql="COUNT_IF(ST_STATUS = 'Upcoming')")
_m("ST_CLOSED", "CLOSED STORES", "STATUS", sql="COUNT_IF(ST_STATUS = 'Closed')")
_m("STORE_OP_DT_REVISED_COUNT", "STORE OP DT REVISED COUNT", "STATUS")
_m("HANDOVER_AGING", "HANDOVER AGING", "STATUS")
# NON-MANAGEMENT / TTL SM / TTL ASM right after STATUS (14-Dec-2026, V64150: the Excel's NON-MANAGEMENT, TTL SM, TTL ASM blocks,
# "arranged after the STATUS section"). From the Seat Master (PULSE.HR_SEAT_MASTER, as the SEAT MASTER block): TTL SM = SM +
# BENCH-SM + COMMANDO-SM seats, TTL ASM = ASM + BENCH-ASM + COMMANDO-ASM, NON-MANAGEMENT = every other seat of the store, so the
# three add up to the SEAT MASTER block. SH/EX = ACT - BGT. Checked against the Excel store by store (HS07 31/25, 1/1, 1/2; HY02,
# HP24, HS05, HL08 exact). TTL SM / TTL ASM keep their column ids (they were the last block, from HR_RETAIL_EXP - same counts).
for _p, _band, _ids in [("SEATM_NM", "NON-MANAGEMENT", ("h_nonmgmt_bgt", "h_nonmgmt_act", "h_nonmgmt_sh_ex")),
                        ("SEATM_SM", "TTL SM", ("h_ttl_sm_bgt", "h_ttl_sm_act", "h_ttl_sm_sh_ex")),
                        ("SEATM_ASM", "TTL ASM", ("h_ttl_asm_bgt", "h_ttl_asm_act", "h_ttl_asm_sh_ex"))]:
    _mid(_ids[0], _p + "_BGT", "BGT", _band)
    _mid(_ids[1], _p + "_ACT", "ACT", _band)
    _mid(_ids[2], _p + "_ACT", "SH/EX", _band, sql=f"SUM({_p}_ACT - {_p}_BGT)")
# SEAT MASTER block = HRMS's Seat Master (bgt-seat-uploader / dbo.proc_BGTSEATMASTER): manpower AS PER E-CODE on the seats
# (10-Dec-2026, V64150: "the seat master data fetching wrong", "take manpower as per ecode"). Source PULSE.HR_SEAT_MASTER,
# one row per budget seat or excess employee, refreshed from HRMS daily: active employees placed on their location x
# department x designation's budget seats in e-code order; seats left = VACANT, employees left = EXCESS. NAPS included, HRMS
# store login accounts (no department / designation) left out - as the Seat Master screen. Checked against the Seat Master
# download of 10-Dec 14:17 for the 445 active stores: BGT 12,217 vs 12,197 (HB39's 20 seats removed after the 06:00 sync),
# ACT 11,973 vs 11,997, 387 stores exact, the rest +/-1-4 (employees moved after the sync). Before: BGT 11,526 (no NAPS),
# ACT 12,325 (employees by HRMS location, login accounts included).
# The per-store totals are joined to HR_RETAIL_EXP in SOURCE below; the designation blocks keep HR_RETAIL_EXP's counts.
T_SEAT = f"{SCH}.HR_SEAT_MASTER"
# BGV block (14-Dec-2026, V64150: "all reports should use the new candidate list table data"): HR_RETAIL_EXP's BGV_* columns
# are empty, so they are replaced here from the HRMS Candidate List of the daily HRMS sync (BRONZE.HRMS_CANDIDATE +
# HRMS_CANDIDATE_APPROVAL, store = LOCATION -> HRMS_LOCATION_MASTER.STCode), as the BGV BGT VS ACT REPORT REVIEW counts them:
# candidates by upload date (the approval row's CreatedOn) - TD = uploaded on the report's TD_DATE, MTD = from the 1st to
# TD_DATE - by their status now: APPROVED = Status Approved, REJECTED = rejected at any stage (Status, LP, Cluster, HR),
# HOLD = still pending. Job applicants (IsApplicant, no store) and deleted rows left out.
BRZ = "V2RETAIL.BRONZE"
_BGV = (f"(SELECT UPPER(TRIM(l.\"STCode\")) AS ST, "
        f"COUNT_IF(c.UP = t.TD AND c.F = 'A') AS BGV_TD_APPROVED, COUNT_IF(c.UP = t.TD AND c.F = 'R') AS BGV_TD_REJECTED, "
        f"COUNT_IF(c.UP = t.TD AND c.F = 'P') AS BGV_TD_HOLD, COUNT_IF(c.F = 'A') AS BGV_MTD_APPROVED, "
        f"COUNT_IF(c.F = 'R') AS BGV_MTD_REJECTED, COUNT_IF(c.F = 'P') AS BGV_MTD_HOLD "
        f"FROM (SELECT k.\"LOCATION\" AS LOC, a.\"CreatedOn\"::DATE AS UP, "
        f"CASE WHEN k.\"StatusId\" = 1 THEN 'A' WHEN 2 IN (k.\"StatusId\", a.\"AuditApprovalStatus\", a.\"ClusterManagerApprovalStatus\", "
        f"a.\"HRApprovalStatus\") THEN 'R' ELSE 'P' END AS F "
        f"FROM {BRZ}.HRMS_CANDIDATE k JOIN {BRZ}.HRMS_CANDIDATE_APPROVAL a ON a.\"CandidateId\" = k.\"Id\" "
        f"WHERE COALESCE(k.\"IsApplicant\", FALSE) = FALSE AND COALESCE(k.\"IsDeleted\", FALSE) = FALSE) c "
        f"JOIN (SELECT MAX(TD_DATE) AS TD FROM {T_DATA}) t ON c.UP >= DATE_TRUNC('month', t.TD) AND c.UP <= t.TD "
        f"JOIN {BRZ}.HRMS_LOCATION_MASTER l ON l.\"LocationId\" = TRY_TO_NUMBER(c.LOC) GROUP BY 1)")
SOURCE = (f"(SELECT e.* EXCLUDE (BGV_TD_APPROVED, BGV_TD_REJECTED, BGV_TD_HOLD, BGV_MTD_APPROVED, BGV_MTD_REJECTED, BGV_MTD_HOLD), "
          f"COALESCE(sm.SEATM_BGT, 0) AS SEATM_BGT, COALESCE(sm.SEATM_ACT, 0) AS SEATM_ACT, COALESCE(sm.SEATM_VACANT, 0) AS SEATM_VACANT, "
          f"COALESCE(sm.SEATM_EXCESS, 0) AS SEATM_EXCESS, COALESCE(sm.SEATM_WRONG_DEPT, 0) AS SEATM_WRONG_DEPT, "
          f"COALESCE(sm.SEATM_SM_BGT, 0) AS SEATM_SM_BGT, COALESCE(sm.SEATM_SM_ACT, 0) AS SEATM_SM_ACT, "
          f"COALESCE(sm.SEATM_ASM_BGT, 0) AS SEATM_ASM_BGT, COALESCE(sm.SEATM_ASM_ACT, 0) AS SEATM_ASM_ACT, "
          f"COALESCE(sm.SEATM_BGT - sm.SEATM_SM_BGT - sm.SEATM_ASM_BGT, 0) AS SEATM_NM_BGT, "
          f"COALESCE(sm.SEATM_ACT - sm.SEATM_SM_ACT - sm.SEATM_ASM_ACT, 0) AS SEATM_NM_ACT, "
          f"COALESCE(bg.BGV_TD_APPROVED, 0) AS BGV_TD_APPROVED, COALESCE(bg.BGV_TD_REJECTED, 0) AS BGV_TD_REJECTED, "
          f"COALESCE(bg.BGV_TD_HOLD, 0) AS BGV_TD_HOLD, COALESCE(bg.BGV_MTD_APPROVED, 0) AS BGV_MTD_APPROVED, "
          f"COALESCE(bg.BGV_MTD_REJECTED, 0) AS BGV_MTD_REJECTED, COALESCE(bg.BGV_MTD_HOLD, 0) AS BGV_MTD_HOLD FROM {T_DATA} e LEFT JOIN "
          f"(SELECT UPPER(TRIM(ST_CODE)) AS ST, SUM(BGT) AS SEATM_BGT, SUM(ACT) AS SEATM_ACT, SUM(VACANT) AS SEATM_VACANT, SUM(EXCESS) AS SEATM_EXCESS, "
          f"COUNT_IF(ACT = 1 AND COALESCE(UPPER(TRIM(DEPT)), '') <> 'RETAIL OPERATIONS') AS SEATM_WRONG_DEPT, "
          f"SUM(IFF(UPPER(TRIM(DESIG)) IN ('SM', 'BENCH-SM', 'COMMANDO-SM'), BGT, 0)) AS SEATM_SM_BGT, "
          f"SUM(IFF(UPPER(TRIM(DESIG)) IN ('SM', 'BENCH-SM', 'COMMANDO-SM'), ACT, 0)) AS SEATM_SM_ACT, "
          f"SUM(IFF(UPPER(TRIM(DESIG)) IN ('ASM', 'BENCH-ASM', 'COMMANDO-ASM'), BGT, 0)) AS SEATM_ASM_BGT, "
          f"SUM(IFF(UPPER(TRIM(DESIG)) IN ('ASM', 'BENCH-ASM', 'COMMANDO-ASM'), ACT, 0)) AS SEATM_ASM_ACT "
          f"FROM {T_SEAT} GROUP BY 1) sm ON sm.ST = e.ST_CD "
          f"LEFT JOIN {_BGV} bg ON bg.ST = UPPER(TRIM(e.ST_CD)))")
for col, label, sql in [("SEATM_BGT", "BGT AS PER SEAT BGT-MASTER", None), ("SEATM_ACT", "TTL EMP ACT.", None),
                        ("SEATM_VACANT", "TTL EMP VACANT", None), ("SEATM_EXCESS", "TTL EXCESS DESG EMP", None),
                        ("SEATM_WRONG_DEPT", "WRONG DEPARTMENT UPDATED", None),
                        ("SEATM_ACT", "TTL EMP AVAILABLE", "SUM(SEATM_ACT - SEATM_WRONG_DEPT)"),
                        ("SEATM_ACT", "TTL MNPR SHORT/EXCESS", "SUM(SEATM_ACT - SEATM_BGT)")]:
    _m(col, label, "SEAT MASTER", sql=sql)
# keep the column ids the page and saved layouts use (h_bgt_seats, h_emp_act, ...)
for _c, _id in zip(MEASURES[-7:], ["h_bgt_seats", "h_emp_act", "h_emp_vacant", "h_emp_excess", "h_wrong_dept_updated",
                                   "h_emp_available", "h_mnpr_short_excess"]):
    _c["id"] = _id
for pre, head in [("DOJ", "D.O.J"), ("BANK_NAME", "NAME OF BANK"), ("AC_NO", "A/C NO."), ("IFSC", "IFSC CODE"),
                  ("PERMANENT_ADDRESS", "PERMANENT ADDRESS"), ("PRESENT_ADDRESS", "PRESENT ADDRESS"), ("MOBILE", "MOB NO."),
                  ("EMAIL", "EMAIL ID"), ("AADHAAR", "AADHAR NO."), ("PAN", "PAN NO."), ("REPORTING_HEAD", "REPORTING HEAD ECODE"),
                  ("UAN", "UAN"), ("ESIC", "ESIC")]:
    _m(pre + "_AVL", "AVL", head)
    _m(pre + "_NOT_AVL", "NOT AVL", head)
_m("TTL_AVL", "TTL AVL", "DISP. TOTAL")
_m("TTL_NOT_AVL", "TTL NOT AVL", "DISP. TOTAL")
_m("ATT_MANPOWER_BGT", "BGT", "TTL PRESENT ATT. MANPOWER")
_m("ATT_MANPOWER_ACT", "ACT", "TTL PRESENT ATT. MANPOWER")
_ratio("h_att_manpower_comp", "ATT_MANPOWER_ACT", "ATT_MANPOWER_BGT", "COMP", "TTL PRESENT ATT. MANPOWER")
_m("ATT_MANPOWER_SHT_EXC", "SHT/EXC", "TTL PRESENT ATT. MANPOWER")
for pre, head in [("PRESENT", "PRESENT"), ("ABSENT", "ABSENT"), ("MIS", "MIS"), ("QTR_DAY_ABSENT", "QUARTER DAY ABSENT"),
                  ("HALF_DAY_ABSENT", "HALF DAY ABSENT"), ("GF", "GF"), ("OTHER_LOC_PUNCH", "OTHER LOCATION PUNCHING"), ("JOINING", "JOINING")]:
    _m(pre + "_TD", "TD", head)
    _m(pre + "_MTD", "MTD", head)
for col, label in [("BGV_TD_APPROVED", "TD APPROVED"), ("BGV_TD_REJECTED", "TD REJECTED"), ("BGV_TD_HOLD", "TD HOLD"),
                   ("BGV_MTD_APPROVED", "MTD APPROVED"), ("BGV_MTD_REJECTED", "MTD REJECTED"), ("BGV_MTD_HOLD", "MTD HOLD")]:
    _m(col, label, "BGV")
_m("SEPARATION_TD", "TD", "SEPERATION")
_m("SEPARATION_MTD", "MTD", "SEPERATION")
_ratio("h_attrition_mtd", "SEPARATION_MTD", "EMP_ACT", "MTD", "ATTRITION %")
_m("STORE_NAPS_BGT", "BGT", "STORE NAPS")
_m("STORE_NAPS_ACT", "ACT", "STORE NAPS")
_m("STORE_NAPS_SH_EX", "SH/EX", "STORE NAPS")
_ratio("h_naps_comp", "STORE_NAPS_ACT", "STORE_NAPS_BGT", "NAPS COMP%", "STORE NAPS")
for d in ["NAPS DC EXECUTIVE", "NAPS TINNY/WINNY - LOBM", "NAPS SG", "NAPS CASHIER", "NAPS HK", "NAPS LOBM", "NAPS HANDLER",
          "NAPS COMMANDO-LOBM", "NAPS COMMANDO-DC EXECUTIVE"]:
    s = _slug(d)
    _m(s + "_BGT", "BGT", d)
    _m(s + "_ACT", "V2 PAYROLL", d)
    _m(s + "_SH_EX", "SH/EX", d)
_m("WITHOUT_NAPS_STORE", "WITHOUT NAPS STORE", "WITHOUT NAPS STORE")
_CMD = "COMMANDO HIERARCHY BGT VS ACT"
for d in ["SM", "BENCH-SM", "ASM", "BENCH-ASM", "LP", "FM", "HEAD CASHIER", "ELECTRICIAN", "INTERNAL", "CASHIER", "LOBM", "LCM",
          "TINNY/WINNY - LOBM", "DC EXECUTIVE", "DC HEAD", "HK", "SG", "CUSTOMER RETURN", "MANAGEMENT TRAINEE", "EXECUTIVE", "CSD",
          "COMMANDO-SM", "COMMANDO-ASM", "COMMANDO-CASHIER", "COMMANDO-LOBM", "COMMANDO-FM", "COMMANDO-DCH", "COMMANDO-DC EXECUTIVE",
          "COMMANDO-HEAD CASHIER"]:
    s = _slug(d)
    _m(s + "_BGT", "BGT", f"{_CMD} / {d}")
    _m(s + "_ACT", "ACT", f"{_CMD} / {d}")
    _m(s + "_SH_EX", "SH/EX", f"{_CMD} / {d}")
# (the TTL SM / TTL ASM block that ended the grid moved after STATUS, 14-Dec-2026 - see the top)

# detail (store) columns, in the Excel's order; GAP REMARK is the Excel's last column
DIMS = [("ST_CD", "ST-CD"), ("ST_NAME", "ST-NAME"), ("STATE", "STATE"), ("STORE_AREA", "STORE AREA"), ("LOC_TYPE", "LOC TYPE"),
        ("RETAIL_HR_NM", "RETAIL_HR_NM"), ("TERRITORY", "TERRIOTORY"), ("TERRITORY_NM", "TERRITORY NM"), ("ZONE", "ZONE"),
        ("ZM_NM", "ZM NM"), ("CLUSTER", "CLUSTER"), ("CM_NAME", "CM_NAME"), ("REGION", "REGION"), ("RM", "RM"),
        ("NEW_ST_OP_MONTH", "NEW ST.OP.MONTH"), ("NEW_ST_OP_DATE", "NEW ST.OP.DATE"), ("ST_STATUS_OLD_NEW", "ST-STATUS OLD/NEW"),
        ("ST_STATUS", "STATUS"), ("GAP_REMARK", "GAP REMARK")]
BASE_COLS = sorted({c["col"] for c in MEASURES if not c["sql"].startswith("COUNT")} | {d for d, _l in DIMS} | {"TD_DATE", "ATTENDANCE_TD_DATE"})
LEVELS = collections.OrderedDict([
    ("ZONE", ("ZONE", "ZONE", "ZM_NM")), ("TERRITORY", ("TERRITORY", "TERRITORY", "TERRITORY_NM")),
    ("REGION", ("REGION", "REGION", "RM")), ("CLUSTER", ("CLUSTER", "CLUSTER", "CM_NAME")),
    ("ST", ("STORE", "ST_CD", "ST_NAME")), ("STATUS", ("ST STATUS", "ST_STATUS", None)), ("OLD_NEW", ("OLD / NEW", "ST_STATUS_OLD_NEW", None))])


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(TD_DATE), MAX(ATTENDANCE_TD_DATE), MAX(LAST_REFRESHED), COUNT(*) FROM {T_DATA}")
    td, att, ref, n = rows[0] if rows else (None, None, None, 0)
    iso = lambda d: d.isoformat() if hasattr(d, "isoformat") else str(d or "")[:10]   # noqa: E731
    ready = None
    if n:
        ready = {"run_id": iso(ref), "as_of": iso(td), "status": "OK", "started_at": None, "finished_at": iso(ref),
                 "rows": int(n), "requested_by": None, "build_id": f"{iso(ref)}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"HR DASHBOARD ONE LINER - HR RETAIL from V2 Parivar HRMS. Attendance TD = {iso(att)}, joining / separation "
                       f"TD = {iso(td)}, MTD from the 1st. Refreshed {iso(ref)[:16].replace('T', ' ')} (07:45 and 13:45 IST). "
                       "BGV = HRMS Candidate List by upload date (status now: approved / rejected at any stage / pending = HOLD). "
                       "Blank until a source exists: RETAIL HR name, store area, handover ageing, other-location punching, gap remark."]}
    _META.update(at=time.time(), val=val)
    return val


# 14-Dec-2026 (V64150: "use the Retail Operations hierarchy, like the retail app"): territory / zone / cluster and their
# heads from the Retail Ops store hierarchy (see rs_hier); a store not in it shows NOT IN HIERARCHY
RS_SRC = rs_hier.over(SOURCE, {"TERRITORY": "TERRITORY", "TERRITORY_NM": "TERRITORY_NM", "ZONE": "ZONE", "ZM_NM": "ZM_NM", "REGION": "REGION", "RM": "RM_NM", "CLUSTER": "CLUSTER", "CM_NAME": "CM_NM", "ST_NAME": "ST_NM", "STATE": "STATE"}, keep_own="x.LOC_TYPE <> 'STORE'")


EXP = Explorer(
    key="hrretail", prefix="/api/v1/mis/hr-retail", name="HR Retail", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: RS_SRC,
    source_label="PULSE.HR_RETAIL_EXP + PULSE.HR_SEAT_MASTER + BRONZE.HRMS_CANDIDATE / HRMS_CANDIDATE_APPROVAL (V2 Parivar HRMS, daily)",
    levels=LEVELS,
    presets={"store": ["TERRITORY", "ZONE", "ST"], "product": ["STATUS", "OLD_NEW", "REGION", "CLUSTER"]},
    cfg_table=f"{SCH}.HR_RETAIL_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[c["id"] for c in MEASURES],
    tile_sql={"T_ST": "COUNT_IF(ST_STATUS = 'Active')", "T_BGT": "SUM(SEATM_BGT)", "T_ACT": "SUM(SEATM_ACT)",
              "T_PRES": "SUM(PRESENT_TD)", "T_SEP": "SUM(SEPARATION_MTD)", "T_JOIN": "SUM(JOINING_MTD)"},
    grain=["ST_CD"],
    first_dims=DIMS,
    unique_grain=False,   # ~600 rows: GROUP BY is cheap, and the store-count columns (COUNT_IF) need it
    detail_levels=[],
    level_order={"ZONE": "1", "TERRITORY": "1", "REGION": "1", "CLUSTER": "1", "STATUS": "1", "OLD_NEW": "1"},
    search=["ST", "ZONE", "TERRITORY", "CLUSTER"], rank_sql="SUM(EMP_ACT)",
    sort_re=r"^h_emp_act$", file_stem="HR_RETAIL")
_engine_config = EXP.config


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append(c["id"])
    dims = ["_d_" + d for d, _l in DIMS if d != "GAP_REMARK"]
    return {"order": dims + [c["id"] for c in MEASURES] + ["_d_GAP_REMARK"],
            "groups": [{"name": g, "cols": ids} for g, ids in groups.items()],
            "frozen": {"_d_ST_CD": 1, "_d_ST_NAME": 1}}


# Every short / excess column (each SH/EX, SHT/EXC, TTL MNPR SHORT/EXCESS - 14-Dec-2026, V64150: "if the value is negative then
# red cell colour and if positive then green ... cell colour, not text colour"): the whole cell filled, red below 0, green
# above 0, text kept black (0 stays plain). Under any format an admin saves for the column (saved keys win).
_SHEX_RULES = [{"t": "cell", "op": "lt", "v1": 0, "s": {"bg": "#FF7C80", "fc": "#000000"}},
               {"t": "cell", "op": "gt", "v1": 0, "s": {"bg": "#92D050", "fc": "#000000"}}]
FORMATS = {c["id"]: {"rules": [dict(r, s=dict(r["s"])) for r in _SHEX_RULES]}
           for c in MEASURES if c["label"] in ("SH/EX", "SHT/EXC", "TTL MNPR SHORT/EXCESS")}


def _outline():
    """Excel-style column grouping (14-Dec-2026, V64150: "add the grouping option to this report"): [+] / [-] over the columns
    fold the detail of each block and leave its summary column showing - as Excel's grouping, where the summary column sits
    beside the group. Adjacent grouped columns would merge into one fold, so every group is followed by a column that stays:
    NON-MANAGEMENT / TTL SM / TTL ASM, STORE NAPS, each NAPS and each COMMANDO designation -> SH/EX (STORE NAPS also NAPS
    COMP%); SEAT MASTER -> TTL MNPR SHORT/EXCESS; the 13 document blocks -> DISP. TOTAL; TTL PRESENT ATT. MANPOWER -> SHT/EXC;
    attendance PRESENT ... OTHER LOCATION PUNCHING -> JOINING; BGV -> SEPERATION. STATUS (6 store counts) is not grouped.
    Everything starts open; a viewer's folds are kept in the browser."""
    keep_bands = {"STATUS", "DISP. TOTAL", "JOINING", "SEPERATION", "ATTRITION %", "WITHOUT NAPS STORE"}
    keep_labels = {"SH/EX", "TTL MNPR SHORT/EXCESS", "SHT/EXC", "NAPS COMP%"}
    return {c["id"]: 1 for c in MEASURES if c["band"] not in keep_bands and c["label"] not in keep_labels}


OUTLINE = _outline()


def _config(refresh=False):
    """Until an admin saves a layout, the Excel's sections and column order are the layout (nothing is written)."""
    v = _engine_config(refresh)
    if not v.get("updated_by"):
        v = dict(v, layout=dict(_default_layout(), **(v.get("layout") or {})))
    lay = dict(v.get("layout") or {})
    if not lay.get("outline"):   # an admin's own grouping (Format > Group) wins
        lay["outline"] = dict(OUTLINE)
        v = dict(v, layout=lay)
    fm = {k: dict(f) for k, f in FORMATS.items()}
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router
