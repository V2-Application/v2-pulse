"""T&A Routing Explorer: the B&M T&A "All Routing Dashboard" Excel (MACRO / MICRO / SUB-DIV / DIV / VENDOR WISE RTNG
DSBD sheets) as a MIS explorer (V2Pulse addition, same engine as the ST-MJ Explorer - pulse/modules/mis_explorer_engine.py).

DATA: V2RETAIL.PULSE.V_BI_TNA_RTNG_DSBD over GOLD.TNA_GRC_PEND_RPT (GRC-pending PO x article lines, rebuilt every
morning by the T&A build). Each line's current T&A status (CRNT STAT) is mapped there to the Excel's 12 macro / 40 micro
routings. The view also repeats every line once per overdue / current delivery month (COL_KEY <> '0000') for the BI
pivot; this explorer reads only the COL_KEY = '0000' copy (one row per line) and splits the months in its columns.

COLUMNS (the Excel's): YEAR TTL, then every overdue delivery month and the current month, each as Total (POs, qty in
000, value) / Normal (+ month count, photo count, photo %) / Overageing (+ avg days past INT DEL DT, overageing qty %, photo).
Normal / Overageing since 23-Nov-2026 = INT DEL DT not yet passed / passed (view OVR_F; before: over the stage TAT).
Normal = CRNT STAT OVER-AGING <= 0, Overageing = > 0. Photo = a routing image uploaded on the SRM portal.
Month columns are named M_<YYYYMM>__<measure> - NOT the engine's D_/L_ month names, which the page now folds into two
M1 / M2 month-picker columns; the Excel shows every month side by side. The default column set is refilled with the
current months on every meta refresh (DEFAULT_COLS, one list object the engine's config keeps a reference to).
"""
import collections
import re
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_BI_TNA_RTNG_DSBD"
# The Excel's 40 micro routings (S.N order) - every one is listed, with zeros where no PO line stands at it today.
ROUTING = "(1, 'PO', 1, 'PO CREATED'), (1, 'PO', 2, '360 FILE REC BY VND'), (1, 'PO', 3, 'PO HOLD V2'), (2, 'FAB', 4, 'FAB ORD BY VND'), (2, 'FAB', 5, 'FAB REC BY VND'), (3, 'ACCESSORIES', 6, 'ACC ORD BY VND'), (3, 'ACCESSORIES', 7, 'ACC REC BY VND'), (4, 'PP', 8, 'PP MAKING'), (4, 'PP', 9, 'PP SEND TO V2'), (4, 'PP', 10, 'PP APPROVAL'), (4, 'PP', 11, 'PP REJECTED'), (4, 'PP', 12, 'PP PACKED BY V2'), (4, 'PP', 13, 'PP DISPATCH BY V2'), (4, 'PP', 14, 'PP REC BY VND'), (5, 'CUTTING', 15, 'FAB CUTTING ST.'), (6, 'STITCHING', 16, 'STITCHING ST.'), (6, 'STITCHING', 17, 'END QC'), (7, 'VAL ADD', 18, 'PRINTING ST.'), (7, 'VAL ADD', 19, 'EMBROIDERY ST.'), (7, 'VAL ADD', 20, 'VAL. ADD. ST.'), (8, 'FINISHING', 21, 'IRONING ST.'), (8, 'FINISHING', 22, 'FINISHING ST.'), (8, 'FINISHING', 23, 'BARCODING ST.'), (8, 'FINISHING', 24, 'HU PACK ST.'), (8, 'FINISHING', 25, 'PACKAGING ST.'), (9, 'QC', 26, 'RFQC'), (9, 'QC', 27, 'QC DONE'), (9, 'QC', 28, 'QC REJECTED'), (10, 'ASN', 29, 'ASN APPLIED'), (10, 'ASN', 30, 'ASN APPROVED'), (10, 'ASN', 31, 'ASN ON HOLD'), (10, 'ASN', 32, 'ASN REJECTED'), (11, 'INTRANSIT', 33, 'INTRANSIT ST.'), (12, 'GRC', 34, 'GATE ENTRY ST.'), (12, 'GRC', 35, 'VEHICLE UNLOADING'), (12, 'GRC', 36, 'BARCODING DC'), (12, 'GRC', 37, 'SORTING ST.'), (12, 'GRC', 38, 'STAGING ST.'), (12, 'GRC', 39, 'GRC ST.'), (12, 'GRC', 40, 'PI ST.')"
_REAL = ("AS_OF", "MACRO_SN_Y", "MICRO_SN_Y", "MACRO", "MICRO", "DIVISION", "SUB_DIV", "MAJ_CAT", "VND_CD", "VND_NM",
         "VENDOR", "SITE_CD", "PO_TYPE", "TA_NAME", "ZONE_HEAD", "DELIVERY_MONTH", "PO_NUMBER", "QTY_K", "VAL_L", "PO_N",
         "QTY_K_N", "VAL_L_N", "MTH_N", "PIC_PO_N", "PO_O", "QTY_K_O", "VAL_L_O", "OVR_DAYS", "PIC_PO_O", "DEL_OVR_DAYS",
         "PIC_F", "S_NO", "SSN")   # 18-Nov-2026: S_NO (the line in GOLD.TNA_GRC_PEND_RPT) + SSN, added to the view
# the zero rows: every micro x each division / sub-div / vendor / TA / zone head that has pending lines, so the
# Div, Sub-div and Vendor sheets list all 40 micros under each of theirs too (quantities 0, PO counts NULL = 0)
_ZERO = {"AS_OF": "NULL", "MACRO_SN_Y": "m.MSN", "MICRO_SN_Y": "m.USN", "MACRO": "m.MAC", "MICRO": "m.MIC",
         "DIVISION": "c.DIVISION", "SUB_DIV": "c.SUB_DIV", "VND_CD": "c.VND_CD", "VND_NM": "c.VND_NM",
         "VENDOR": "c.VENDOR", "TA_NAME": "c.TA_NAME", "ZONE_HEAD": "c.ZONE_HEAD", "SSN": "c.SSN",
         "QTY_K": "0", "VAL_L": "0", "QTY_K_N": "0", "VAL_L_N": "0", "QTY_K_O": "0", "VAL_L_O": "0", "DEL_OVR_DAYS": "0", "PIC_F": "0"}
SRC = (f"(SELECT u.*, LPAD(TO_VARCHAR(u.MACRO_SN_Y), 2, '0') || ' ' || u.MACRO AS MACRO_K,"
       f" 'B&M' AS DEPT, IFF(u.MACRO = 'GRC', 'DC', 'T&A') AS SUB_DEPT, u.VND_NM || ' : ' || u.VND_CD AS VENDOR_NC,"
       f" LPAD(TO_VARCHAR(u.MICRO_SN_Y), 2, '0') || ' ' || u.MICRO AS MICRO_K FROM ("
       f"SELECT {', '.join(_REAL)} FROM {VIEW_} WHERE COL_KEY = '0000'"
       f" UNION ALL SELECT {', '.join(_ZERO.get(c, 'NULL') + ' AS ' + c for c in _REAL)}"
       f" FROM (SELECT DISTINCT DIVISION, SUB_DIV, VND_CD, VND_NM, VENDOR, TA_NAME, ZONE_HEAD, SSN FROM {VIEW_}"
       f" WHERE COL_KEY = '0000') c CROSS JOIN (SELECT * FROM VALUES {ROUTING}) m (MSN, MAC, USN, MIC)) u)")
COLS = ["AS_OF", "DEPT", "SUB_DEPT", "VENDOR_NC", "MACRO_K", "MICRO_K", "MACRO", "MICRO", "DIVISION", "SUB_DIV", "MAJ_CAT", "VND_CD", "VND_NM", "VENDOR",
        "SITE_CD", "PO_TYPE", "TA_NAME", "ZONE_HEAD", "DELIVERY_MONTH", "PO_NUMBER", "QTY_K", "VAL_L", "PO_N", "QTY_K_N",
        "VAL_L_N", "MTH_N", "PIC_PO_N", "PO_O", "QTY_K_O", "VAL_L_O", "OVR_DAYS", "PIC_PO_O", "DEL_OVR_DAYS", "PIC_F",
        "S_NO", "SSN"]

_read, _connect = make_reader("mis-tna-rtng-explorer")


def _measures(cond):
    """(suffix, group part, label, fmt, sql) for one column block; cond = SQL that keeps the block's lines (None = all)."""
    def w(col, other="NULL"):
        return col if cond is None else f"IFF({cond}, {col}, {other})"
    cd = lambda col: f"COUNT(DISTINCT {w(col)})"
    sm = lambda col: f"SUM({w(col, '0')})"
    return [
        ("TTL_PO", "Total", "POs", "q", cd("PO_NUMBER")),
        ("TTL_Q", "Total", "Qty (000)", "x", sm("QTY_K")),
        ("TTL_V", "Total", "Val.", "v", f"{sm('VAL_L')} * 100000"),
        # 23-Nov-2026 (Vaibhav: "photo compliance not matching"): the summary's photo % is over ALL pending POs, the grid's
        # Normal / Overageing photo % over that block's POs only - the Total block now has the all-PO figure too
        ("TTL_PIC", "Total", "Photo", "q", cd("IFF(PIC_F = 1, PO_NUMBER, NULL)")),
        ("TTL_PIC_P", "Total", "Photo %", "p", f"{cd('IFF(PIC_F = 1, PO_NUMBER, NULL)')} * 100 / NULLIF({cd('PO_NUMBER')}, 0)"),
        ("N_PO", "Normal", "POs", "q", cd("PO_N")),
        ("N_Q", "Normal", "Qty (000)", "x", sm("QTY_K_N")),
        ("N_V", "Normal", "Val.", "v", f"{sm('VAL_L_N')} * 100000"),
        ("N_MTH", "Normal", "Mth", "q", cd("MTH_N")),
        ("N_PIC", "Normal", "Photo", "q", cd("PIC_PO_N")),
        ("N_PIC_P", "Normal", "Photo %", "p", f"{cd('PIC_PO_N')} * 100 / NULLIF({cd('PO_N')}, 0)"),
        ("O_PO", "Overageing", "POs", "q", cd("PO_O")),
        ("O_Q", "Overageing", "Qty (000)", "x", sm("QTY_K_O")),
        ("O_V", "Overageing", "Val.", "v", f"{sm('VAL_L_O')} * 100000"),
        ("O_DAYS", "Overageing", "Avg Days", "d", f"AVG({w('OVR_DAYS')})"),
        ("O_Q_P", "Overageing", "Qty %", "p", f"{sm('QTY_K_O')} * 100 / NULLIF({sm('QTY_K')}, 0)"),
        ("O_PIC", "Overageing", "Photo", "q", cd("PIC_PO_O")),
        ("O_PIC_P", "Overageing", "Photo %", "p", f"{cd('PIC_PO_O')} * 100 / NULLIF({cd('PO_O')}, 0)"),
    ]


SUFFIXES = [m[0] for m in _measures(None)]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _catalogue(months):
    groups = collections.OrderedDict()
    for sfx, part, lab, fmt, sql in _measures(None):
        groups.setdefault(f"TOTAL · {part}", []).append({"id": f"Y__{sfx}", "label": lab, "fmt": fmt, "sql": sql})
    for ym in months:   # 'YYYY-MM', oldest first: the overdue months, then the current one
        y, mo = ym.split("-")
        name = f"{MON[int(mo) - 1]}-{y[2:]}"
        for sfx, part, lab, fmt, sql in _measures(f"DELIVERY_MONTH = '{ym}'"):
            groups.setdefault(f"{name} · {part}", []).append(
                {"id": f"M_{y}{mo}__{sfx}", "label": lab, "fmt": fmt, "sql": sql})
    gl = [{"group": g, "cols": c} for g, c in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": COLS}


_META = {"at": 0.0, "val": None}
WINDOW = []   # the months shown: the latest overdue month, the current month and every future month (rolls each day)


def _window(months, cur):
    """12-Nov-2026 (Vaibhav): only the most recent overdue month, then the current and ALL future months."""
    overdue = [m for m in months if m < cur]
    return overdue[-1:] + [m for m in months if m >= cur]
DEFAULT_COLS = [f"Y__{s}" for s in SUFFIXES]
DEFAULT_GROUPS = []


def _groups(months):
    """The Excel's two heading rows: TOTAL, then month after month (top), each over Total / Normal / Overageing.
    The page splits a heading named "TOP / SUB" into those two rows (stmj-explorer.js tiersOf)."""
    blocks = [("TOTAL", "Y")] + [(f"{MON[int(m[5:7]) - 1]}-{m[2:4]}", f"M_{m.replace('-', '')}") for m in months]
    out = []
    for name, pre in blocks:
        for part in ("Total", "Normal", "Overageing"):
            out.append({"name": f"{name} / {part}",
                        "cols": [f"{pre}__{sfx}" for sfx, pt, _l, _f, _q in _measures(None) if pt == part
                                 and (pre == "Y" or sfx not in ("TTL_PIC", "TTL_PIC_P"))]})
    return out


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 120:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(AS_OF), COUNT(*), ROUND(SUM(VAL_L), 2),"
                     f" LISTAGG(DISTINCT IFF(DELIVERY_MONTH <> 'No date', DELIVERY_MONTH, NULL), ',')"
                     f" FROM {VIEW_} WHERE COL_KEY = '0000'")
    as_of, n, v, months = rows[0] if rows else (None, 0, 0, None)
    ready = None
    if as_of is not None and n:
        as_of = as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of)
        ready = {"run_id": as_of, "as_of": as_of, "status": "OK", "started_at": None, "finished_at": None, "rows": n,
                 "requested_by": None, "build_id": f"{as_of}:{n}:{v}"}
    months = sorted(m for m in (months or "").split(",") if m)
    if ready:   # in place: the engine's cached config holds this same list
        WINDOW[:] = _window(months, as_of[:7])
        DEFAULT_COLS[:] = [f"Y__{s}" for s in SUFFIXES] + [f"M_{m.replace('-', '')}__{s}" for m in WINDOW for s in SUFFIXES
                                                            if s not in ("TTL_PIC", "TTL_PIC_P")]
        DEFAULT_GROUPS[:] = _groups(months)
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [],
           "cat": _catalogue(months) if ready else None,
           "notices": ["One row per GRC-pending PO x article line of the T&A report (GOLD.TNA_GRC_PEND_RPT), its current "
                       "status mapped to the Excel macro / micro routing. Month columns = the line's current delivery "
                       "month: the latest overdue month, this month and every future month are shown (older overdue "
                       "months under Columns); TOTAL = every pending line. Qty in thousands of pieces. Overageing = the line's initial "
                       "delivery date (INT DEL DT) has passed, Normal = not yet (since 23-Nov-2026; before: over the stage TAT); "
                       "Avg Days = days past INT DEL DT. Photo = routing image uploaded on the SRM portal."]}
    _META.update(at=time.time(), val=val)
    return val


LEVELS = collections.OrderedDict([
    ("MACRO", ("MACRO RTNG", "MACRO_K", None)),
    ("MICRO", ("MICRO RTNG", "MICRO_K", None)),
    ("DIV", ("Division", "DIVISION", None)),
    ("SUB_DIV", ("Sub-division", "SUB_DIV", None)),
    ("MAJ_CAT", ("Maj-cat", "MAJ_CAT", None)),
    ("SEASON", ("Season", "SSN", None)),         # Vaibhav 13-Nov (point 8)
    ("VENDOR", ("Vendor", "VENDOR_NC", None)),   # "NAME : CODE" (Deepesh 11-Nov)
    ("SITE", ("Site", "SITE_CD", None)),
    ("PO_TYPE", ("PO type", "PO_TYPE", None)),
    ("TA", ("TA name", "TA_NAME", None)),
    ("ZH", ("Zone head", "ZONE_HEAD", None)),
])

EXP = Explorer(
    key="tnartng", prefix="/api/v1/mis/tna-rtng-explorer", name="T&A Routing Explorer", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: SRC, source_label="GOLD.TNA_GRC_PEND_RPT (T&A All Routing Dashboard)",
    levels=LEVELS,
    presets={"store": ["MACRO", "MICRO"], "product": ["DIV", "SUB_DIV", "MACRO", "MICRO"]},
    cfg_table=f"{SCH}.TNA_RTNG_EXP_CONFIG",
    default_cols=DEFAULT_COLS,
    tile_sql={"T_PO": "COUNT(DISTINCT PO_NUMBER)", "T_Q": "SUM(QTY_K)", "T_V": "SUM(VAL_L) * 100000",
              "T_O_PO": "COUNT(DISTINCT PO_O)", "T_LINES": "COUNT(PO_NUMBER)", "T_O_Q": "SUM(QTY_K_O)", "T_O_V": "SUM(VAL_L_O) * 100000"},
    grain=["DEPT", "SUB_DEPT", "MACRO_K", "MICRO_K"],
    first_dims=[("DEPT", "DEPT"), ("SUB_DEPT", "SUB DEPT"), ("MACRO_K", "MACRO RTNG"), ("MICRO_K", "MICRO RTNG")],
    # 12-Nov-2026 (Vaibhav / Deepesh): attributes stay slicers but are not Detail columns (they cannot be attributed at a
    # micro routing level); slicer values in routing-number / alphabetical order instead of largest first
    detail_levels=[],
    lead_dims=[("DEPT", "DEPT"), ("SUB_DEPT", "SUB DEPT")],
    rollup=True,
    level_order={"MACRO": "1", "MICRO": "1", "VENDOR": "1", "MAJ_CAT": "1", "DIV": "1", "SITE": "1", "PO_TYPE": "1",
                 "TA": "1", "ZH": "1", "SEASON": "1", "SUB_DIV": "ANY_VALUE(DIVISION), 1"},
    search=["MICRO", "MACRO", "VENDOR", "SUB_DIV", "MAJ_CAT", "TA"], rank_sql="COUNT(DISTINCT PO_NUMBER)",
    sort_re=r"^Y__TTL_PO$", file_stem="TNA_ROUTING")
_engine_config = EXP.config


def _roll(v):
    """The admin's saved column set and headings with the month window of today (12-Nov-2026): the measures chosen for
    the months are kept, the months themselves are the current window, so a saved layout does not freeze its months."""
    cols = list(v.get("cols") or [])
    mon = [c for c in cols if c.startswith("M_")]
    if not mon or not WINDOW:
        return v
    sfx = {c.split("__", 1)[1] for c in mon if "__" in c}
    new = [f"M_{m.replace('-', '')}__{s}" for m in WINDOW for s in SUFFIXES if s in sfx]
    at = cols.index(mon[0])
    cols = [c for c in cols[:at] if not c.startswith("M_")] + new + [c for c in cols[at:] if not c.startswith("M_")]
    lay = dict(v.get("layout") or {})
    if lay.get("groups"):
        keep = [g for g in lay["groups"] if not any(str(c).startswith("M_") for c in (g.get("cols") or []))]
        lay["groups"] = keep + [dict(g) for g in DEFAULT_GROUPS if g["name"].split(" / ")[0] != "TOTAL"]
    return dict(v, cols=cols, layout=lay)


DIM_NAMES = {"_d_DEPT": "DEPT", "_d_SUB_DEPT": "SUB DEPT", "_d_MACRO_K": "MACRO RTNG", "_d_MICRO_K": "MICRO RTNG"}


def _config(refresh=False):
    """The engine's config; until an admin saves a layout of their own, the headings above are the default one.
    The template's row heads (12-Nov-2026) are default column names; a name an admin sets wins."""
    if not WINDOW:
        _meta()
    v = _roll(_engine_config(refresh))
    v = dict(v, labels=dict(DIM_NAMES, **(v.get("labels") or {})))
    # DEPT / SUB DEPT lead the grid, frozen with the macro routing (12-Nov-2026)
    lay = dict(v.get("layout") or {})
    fz = dict(lay.get("frozen") or {})
    if not fz or "_d_MACRO_K" in fz:
        lay["frozen"] = dict({"_d_DEPT": 1, "_d_SUB_DEPT": 1, "_d_MACRO_K": 1}, **fz)
        lay["widths"] = dict({"_d_DEPT": 40, "_d_SUB_DEPT": 48}, **(lay.get("widths") or {}))
        v = dict(v, layout=lay)
    if not (v.get("layout") or {}).get("groups"):
        if not DEFAULT_GROUPS:
            _meta()
        v = dict(v, layout=dict(v.get("layout") or {}, groups=[dict(g) for g in DEFAULT_GROUPS]))
    return _with_total_photo(v)


TOTAL_PHOTO = ["Y__TTL_PIC", "Y__TTL_PIC_P"]


def _with_total_photo(v):
    """23-Nov-2026: the TOTAL block's all-PO photo count and % (same base as the summary's Photo compliance %) after its
    value column, also when an admin's saved layout predates them; only for TOTAL (each extra COUNT DISTINCT costs
    Snowflake compile time on every grid query)."""
    cols = list(v.get("cols") or [])
    if not cols or all(c in cols for c in TOTAL_PHOTO) or "Y__TTL_V" not in cols:
        return v
    at = cols.index("Y__TTL_V") + 1
    cols[at:at] = [c for c in TOTAL_PHOTO if c not in cols]
    lay = dict(v.get("layout") or {})
    if lay.get("groups"):
        gs = []
        for g in lay["groups"]:
            g = dict(g)
            gc = list(g.get("cols") or [])
            if "Y__TTL_V" in gc and not any(c in gc for c in TOTAL_PHOTO):
                i = gc.index("Y__TTL_V") + 1
                gc[i:i] = TOTAL_PHOTO
                g["cols"] = gc
            gs.append(g)
        lay["groups"] = gs
    return dict(v, cols=cols, layout=lay)


EXP.config = _config


# ── SUMMARY (11-Nov-2026): the page's summary panel - pending POs / qty / value, delivery overdue (all, > 3, > 7,
# > 15 days past the current delivery date: GOLD DEL_OVR_AGING), photo count and compliance %, and the stage-wise
# delivery overdue (every macro routing, its overdue POs by days band). Distinct POs over the rows matching the
# slicers - one query each, not the engine's per-group tile sums (a PO on several routings would count twice there).
from fastapi import Depends, HTTPException  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from ..iam.context import Ctx  # noqa: E402
from ..web import require  # noqa: E402
from .mis_var_explorer import _cached, _num  # noqa: E402

MACROS = []
for _ms, _mac, _us, _mic in [tuple(x.strip(" '") for x in t.split(",")) for t in ROUTING.strip("()").split("), (")]:
    if not MACROS or MACROS[-1][0] != int(_ms):
        MACROS.append((int(_ms), _mac))
BANDS = [("B1", "1-3 days", 0, 3), ("B2", "4-7 days", 3, 7), ("B3", "8-15 days", 7, 15), ("B4", "> 15 days", 15, None)]


class SummaryReq(BaseModel):
    filters: dict = {}
    months: list[str] = []   # 12-Nov-2026: the delivery months picked under Time ("2026-10"); empty = every month


def _cnt(cond):
    return f"COUNT(DISTINCT IFF({cond}, PO_NUMBER, NULL))"


@EXP.router.post("/summary")
def summary(req: SummaryReq, ctx: Ctx = Depends(require("mis.view"))):
    m = EXP._ready()
    conds, params = EXP._where([], req.filters or {})
    mons = sorted({x for x in (req.months or []) if re.fullmatch(r"\d{4}-\d{2}", x or "")})
    if mons:
        conds = conds + ["DELIVERY_MONTH IN (" + ", ".join(f"'{x}'" for x in mons) + ")"]
    where = " WHERE " + " AND ".join(conds + ["PO_NUMBER IS NOT NULL"])
    src = EXP.source(m["ready"])
    tot = ["COUNT(DISTINCT PO_NUMBER) AS PO", "SUM(QTY_K) AS Q", "SUM(VAL_L) * 100000 AS V",
           f"{_cnt('PIC_F = 1')} AS PIC_PO", f"{_cnt('PO_O IS NOT NULL')} AS STG_O_PO"]
    for d in (0, 3, 7, 15):
        tot += [f"{_cnt(f'DEL_OVR_DAYS > {d}')} AS D{d}_PO", f"SUM(IFF(DEL_OVR_DAYS > {d}, QTY_K, 0)) AS D{d}_Q",
                f"SUM(IFF(DEL_OVR_DAYS > {d}, VAL_L, 0)) * 100000 AS D{d}_V"]
    # stage-wise: a PO counts once per routing, in the band of its most overdue line there (the bands add up)
    stg = ["SN", "COUNT(*) AS PO", "COUNT_IF(D > 0) AS OVD", "COUNT_IF(O = 1) AS STG_O"]
    for k, _lab, lo, hi in BANDS:
        stg.append(f"COUNT_IF(D > {lo}" + (f" AND D <= {hi}" if hi else "") + f") AS {k}")
    sql_t = f"SELECT {', '.join(tot)} FROM {src}{where}"
    sql_s = (f"SELECT {', '.join(stg)} FROM (SELECT MACRO_SN_Y AS SN, PO_NUMBER, MAX(DEL_OVR_DAYS) AS D,"
             f" MAX(IFF(PO_O IS NOT NULL, 1, 0)) AS O FROM {src}{where} GROUP BY 1, 2) GROUP BY 1")

    def run():
        names, rows = EXP.read(sql_t, params)
        t = {n: _num(v) for n, v in zip(names, rows[0])} if rows else {}
        names, rows = EXP.read(sql_s, params)
        by = {int(x[0]): {n: _num(v) for n, v in zip(names, x)} for x in rows if x[0] is not None}
        stages = []
        for sn, mac in MACROS:
            x = by.get(sn) or {}
            stages.append(dict({"sn": sn, "macro": mac}, **{k: x.get(k) or 0 for k in ("PO", "OVD", "STG_O", "B1", "B2", "B3", "B4")}))
        return {"total": t, "stages": stages, "bands": [{"key": k, "label": lab} for k, lab, _lo, _hi in BANDS]}

    return _cached(EXP._ck("sum", m, req.model_dump()), run)


# ── CELL DETAIL (18-Nov-2026, Vaibhav point 6): double-click a number - e.g. 76 POs overageing at "360 FILE REC BY VND"
# for Jan-27 - and see those lines of the T&A GRC-PEND report (PULSE.V_BI_TNA_GRC_PEND_RPT, report b7398d21): the
# dashboard's own lines for that cell (routing path, the column's month and Total / Normal / Overageing, the slicers),
# matched to the report by S_NO, so the list is exactly what the number counts.
RPT_VIEW = f"{SCH}.V_BI_TNA_GRC_PEND_RPT"
DETAIL_COLS = [("PO_NO", "PO NO", "t"), ("SITE_CD", "SITE", "t"), ("VENDOR_NAME", "VENDOR", "t"), ("VENDOR_CODE", "VND CD", "t"),
               ("GEN_ART", "GEN ART", "t"), ("MAJOR_CATEGORY", "MAJ CAT", "t"), ("SSN", "SSN", "t"),
               ("PO_QTY", "PO QTY", "n"), ("PEND_PO_QTY", "PEND QTY", "n"), ("PEND_PO_VAL", "PEND VAL", "v"),
               ("STATUS", "CRNT STAGE", "t"), ("C_STAT_DATE", "STAGE DATE", "d"), ("ROUTING_BGT_TAT", "STAGE TAT", "n"),
               ("CRNT_STAT_AGEING", "STAGE AGEING", "n"), ("CRNT_STAT_OVER_AGING", "DAYS OVER TAT", "n"),
               ("CUR_DELIVERY_DATE", "CUR DEL DATE", "d"), ("DEL_OVR_AGING", "DEL OVR AGING", "n"),
               ("ASN_REMARKS", "ASN REMARKS", "t"), ("ROUTING_IMAGES", "PHOTO", "u")]
_CELL = re.compile(r"(?:M_(\d{4})(\d{2})|Y)__(TTL|N|O)_(\w+)")


class CellReq(BaseModel):
    filters: dict = {}
    path: list[dict] = []      # the row: [{level, value}] down to the clicked row (empty = Grand total)
    col: str                   # the clicked column id, e.g. M_202701__O_PO or Y__TTL_Q


@EXP.router.post("/cell-lines")
def cell_lines(req: CellReq, ctx: Ctx = Depends(require("mis.view"))):
    m = EXP._ready()
    mt = _CELL.fullmatch(req.col or "")
    if not mt:
        raise HTTPException(422, "Double-click a number column to see its PO lines.")
    conds, params = EXP._where(req.path or [], req.filters or {})
    if mt.group(1):
        conds.append(f"DELIVERY_MONTH = '{mt.group(1)}-{mt.group(2)}'")
    conds.append({"TTL": "PO_NUMBER IS NOT NULL", "N": "PO_N IS NOT NULL", "O": "PO_O IS NOT NULL"}[mt.group(3)])
    if mt.group(4) == "PIC":
        conds.append("PIC_F = 1")
    conds.append("S_NO IS NOT NULL")
    sel = ", ".join(f'r.{c} AS "{c}"' for c, _l, _f in DETAIL_COLS)
    sql = (f"SELECT {sel} FROM {RPT_VIEW} r WHERE r.S_NO IN (SELECT S_NO FROM {EXP.source(m['ready'])}"
           f" WHERE {' AND '.join(conds)}) ORDER BY r.PO_NO, r.GEN_ART, r.SITE_CD LIMIT 5001")

    def run():
        t0 = time.time()
        names, rows = EXP.read(sql, params)
        more = len(rows) > 5000

        def cell(v):
            if v is None:
                return None
            if hasattr(v, "isoformat"):
                return v.isoformat()[:10]
            return _num(v) if not isinstance(v, str) else v
        out = [[cell(v) for v in x] for x in rows[:5000]]
        pos = len({x[0] for x in out})
        return {"cols": [{"k": c, "l": lb, "f": f} for c, lb, f in DETAIL_COLS], "rows": out, "pos": pos,
                "lines": len(out), "more": more, "ms": int((time.time() - t0) * 1000)}

    return _cached(EXP._ck("cell", m, req.model_dump()), run)


# ── WARM-UP (19-Nov-2026, "it takes time to load"): Snowflake spends ~5-8 s preparing each grid query (176 columns),
# however small the answer. After each T&A build (the report task runs 09:15 - 12:15 IST) the default micro and macro views
# are asked for once here, so the first viewer gets them from the cache too; a few queries a day, no polling.
import threading  # noqa: E402
from datetime import datetime, timedelta  # noqa: E402
from .mis_explorer_engine import RollupReq  # noqa: E402
from .mis_var_explorer import IST  # noqa: E402

# 03-Dec-2026: the T&A chain now builds by ~07:16 IST (PO_WISE 06:50, RPT 07:05, retries 07:50 / 08:50) - warm just after it
WARM_AT = [(7, 20), (8, 20), (9, 20), (10, 20)]


def _warm_once():
    fn = getattr(EXP, "rollup_data", None)
    if fn is None:
        return
    try:
        _meta(refresh=True)
        for lv in (["MACRO", "MICRO"], ["MACRO"]):
            fn(RollupReq(levels=lv))
    except Exception as e:  # noqa: BLE001 - a warm-up never breaks the page
        print("tna-rtng warm-up:", e)


def _warm_loop():
    time.sleep(90)
    _warm_once()
    while True:
        now = datetime.now(IST)
        nxt = min(now.replace(hour=h, minute=mi, second=0, microsecond=0) + timedelta(days=1)
                  if now.replace(hour=h, minute=mi, second=0, microsecond=0) <= now
                  else now.replace(hour=h, minute=mi, second=0, microsecond=0) for h, mi in WARM_AT)
        time.sleep(max(60.0, (nxt - now).total_seconds()))
        _warm_once()


threading.Thread(target=_warm_loop, name="tna-rtng-warm", daemon=True).start()

router = EXP.router
