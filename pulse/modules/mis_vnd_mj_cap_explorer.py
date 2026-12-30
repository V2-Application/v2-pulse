"""VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE as an MIS Excel grid (30-Dec-2026: "REQUIRE REPORT IN PULSE IN NEW
FOLDER VENDOR MANAGEMENT IN T&A, same format" - the team's Excel VENDOR WISE MAJ CAT WISE REPORT.xlsx): /mis/vnd-mj-cap, in
the T&A - GRC PEND PO WISE grid look. One row per vendor x MAJ CAT (VENDOR CODE, VENDOR NAME, DIV, SUB DIV, MAJ CAT), then a
band per month - this month and the next 12, headed with the month (Dec-26 ...) - of the Excel's 8 columns:
V2 CAP, V2 PLAN, V2PO, V2 PO GRC, OTB FOR VEND (= PLAN - PO), CAP VS PLAN %, PL VS PO RAISE %, V2 CAP VS PO RAISE %,
with the Excel's yellow column between months (grid and Excel download).

DATA: V2RETAIL.PULSE.V_VND_MJ_CAP_PLAN_PO (snowflake/vendor-mgmt/vnd_mj_cap_plan_po.sql, 09:15 and 15:15 IST). Sources chosen by
the user: V2 CAP = SAP ZVEND_CAPACITY monthly capacity (per vendor, the same every month); V2 PLAN = the PR budget
(GOLD.PRPO_OTB) split across vendors by their share of the MAJ CAT's PO qty; V2PO = 51-series PO qty by delivery month;
V2 PO GRC = GRC qty by posting month.
V2 CAP on a row of one vendor is that vendor's capacity; on a row adding several vendors (SUB TOTAL / TOTAL / tree) each vendor
counts once (its capacity spread over its MAJ CATs by PO share), so capacity is never added up per MAJ CAT.
ACCESS: like the other T&A MIS grids.
"""
import collections
import datetime
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
T_DATA = f"{SCH}.V_VND_MJ_CAP_PLAN_PO"
N_MONTHS = 13

_read, _connect = make_reader("mis-vnd-mj-cap")
_META = {"at": 0.0, "val": None, "m0": None}

B_VND = "VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE"
CAP = "IFF(COUNT(DISTINCT VND_CD) = 1, MAX(CAP_VND), SUM(CAP_SH))"   # each vendor once on a row of several vendors


def _mm(i):
    return f"M{i:02d}"


def _month_cols(i):
    """The Excel's 8 columns of month i (0 = this month)."""
    m = _mm(i)
    plan, po, grc = f"SUM({m}_PLAN)", f"SUM({m}_PO)", f"SUM({m}_GRC)"
    return [
        (f"m_cap_{i:02d}", "V2 CAP", "q", CAP),
        (f"m_plan_{i:02d}", "V2 PLAN", "q", f"ROUND({plan}, 0)"),
        (f"m_po_{i:02d}", "V2PO", "q", po),
        (f"m_grc_{i:02d}", "V2 PO GRC", "q", grc),
        (f"m_otb_{i:02d}", "OTB FOR VEND", "q", f"ROUND(COALESCE({plan}, 0) - COALESCE({po}, 0), 0)"),
        (f"m_cvp_{i:02d}", "CAP VS PLAN %", "p", f"100 * {plan} / NULLIF({CAP}, 0)"),
        (f"m_pvp_{i:02d}", "PL VS PO RAISE %", "p", f"100 * {po} / NULLIF({plan}, 0)"),
        (f"m_cvpo_{i:02d}", "V2 CAP VS PO RAISE %", "p", f"100 * {po} / NULLIF({CAP}, 0)"),
    ]


MONTHS = [_month_cols(i) for i in range(N_MONTHS)]
SN = ("x_sn", "S.NO.", "q", "IFF(COUNT(*) = 1, MIN(S_NO), NULL)")   # the row's serial (vendor, then MAJ CAT)
DIMS = [("VND_CD", "VENDOR CODE"), ("VND_NM", "VENDOR NAME"), ("DIVISION", "DIV"), ("SUB_DIV", "SUB DIV"), ("MAJ_CAT", "MAJ CAT")]
BASE_COLS = sorted({"VND_CD", "VND_NM", "DIVISION", "SUB_DIV", "MAJ_CAT", "LINE_KEY", "S_NO", "CAP_VND", "CAP_SH", "LAST_REFRESHED"}
                   | {f"{_mm(i)}_{k}" for i in range(N_MONTHS) for k in ("PLAN", "PO", "GRC")})
LEVELS = collections.OrderedDict([
    ("VND", ("VENDOR", "VND_CD", "VND_NM")), ("DIV", ("DIV", "DIVISION", None)), ("SUB_DIV", ("SUB DIV", "SUB_DIV", None)),
    ("MAJ_CAT", ("MAJ CAT", "MAJ_CAT", None))])


def _m0():
    """First day of this month (IST) as the data has it; today's month until the data is read."""
    return _META["m0"] or (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).date().replace(day=1)


def _month_label(i):
    d = _m0()
    y, m = divmod(d.month - 1 + i, 12)
    return datetime.date(d.year + y, m + 1, 1).strftime("%b-%y").upper()   # DEC-26


def _catalogue():
    gl = [{"group": B_VND, "cols": [{"id": SN[0], "label": SN[1], "fmt": SN[2], "sql": SN[3]}]}]
    for i, cols in enumerate(MONTHS):
        gl.append({"group": _month_label(i), "cols": [{"id": c, "label": lab, "fmt": f, "sql": sql} for c, lab, f, sql in cols]})
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": BASE_COLS}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(LAST_REFRESHED), COUNT(*), MAX(M0), COUNT(DISTINCT VND_CD) FROM {T_DATA}")
    ref, n, m0, nv = rows[0] if rows else (None, 0, None, 0)
    if m0:
        _META["m0"] = m0 if isinstance(m0, datetime.date) else datetime.date.fromisoformat(str(m0)[:10])
    ref = str(ref or "")[:16]
    ready = None
    if n:
        ready = {"run_id": ref, "as_of": ref[:10], "status": "OK", "started_at": None, "finished_at": ref, "rows": int(n),
                 "requested_by": None, "build_id": f"{ref}:{int(n)}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": [f"{int(nv or 0):,} vendors x MAJ CAT, {_month_label(0)} to {_month_label(N_MONTHS - 1)}. V2 CAP = SAP vendor capacity "
                       f"(ZVEND_CAPACITY, per vendor per month; each vendor counted once on TOTAL / SUB TOTAL rows). V2 PLAN = PR budget "
                       f"of the MAJ CAT split by the vendor's share of its 51-series PO qty (last 12 months + these 13). V2PO = 51-series "
                       f"PO qty by delivery month. V2 PO GRC = GRC qty by posting month. OTB = PLAN - PO. Updated {ref} (09:15 and 15:15 IST)."] if n else []}
    _META.update(at=time.time(), val=val)
    return val


EXP = Explorer(
    key="vndmjcap", prefix="/api/v1/mis/vnd-mj-cap", name="Vendor wise MAJ CAT wise capacity vs plan vs PO", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: T_DATA, source_label="PULSE.V_VND_MJ_CAP_PLAN_PO (SAP + PR budget, 09:15 / 15:15 IST)",
    levels=LEVELS,
    presets={"store": ["VND", "MAJ_CAT"], "product": ["DIV", "SUB_DIV", "MAJ_CAT"]},
    cfg_table=f"{SCH}.VND_MJ_CAP_EXP_CONFIG",   # made by the engine on an admin's first save
    default_cols=[SN[0]] + [c for cols in MONTHS for c, _l, _f, _s in cols],
    tile_sql={"T_VND": "COUNT(DISTINCT VND_CD)", "T_ROWS": "COUNT(*)", "T_CAP": "SUM(CAP_SH)",
              "T_PLAN": "SUM(M00_PLAN)", "T_PO": "SUM(M00_PO)", "T_GRC": "SUM(M00_GRC)"},
    grain=["LINE_KEY"],
    first_dims=DIMS,
    unique_grain=True,
    detail_levels=[],
    level_order={"VND": "1", "DIV": "1", "SUB_DIV": "1", "MAJ_CAT": "1"},
    search=["VND", "MAJ_CAT", "DIV", "SUB_DIV"], rank_sql="SUM(M00_PO)",
    sort_re=r"^x_sn$", file_stem="VENDOR_WISE_MAJ_CAT_WISE_CAP_VS_PLAN_VS_PO")
_engine_config = EXP.config

# ---- the Excel's look: headings bold, #DDEBF7 as the GRC PEND grid; the month heading row yellow (#FFFF00) as the Excel's;
# white cells, black text; quantities with Indian commas, percentages with one decimal.
_HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "wr": 1, "b": 1}
_CELL = {"bg": "#FFFFFF", "fc": "#000000"}


def _default_formats():
    out = {"_d_" + d: {"head": dict(_HEAD), "cell": dict(_CELL, **({"al": "c"} if d not in ("VND_NM",) else {}))} for d, _l in DIMS}
    out[SN[0]] = {"head": dict(_HEAD), "cell": dict(_CELL, al="c"), "num": {"dec": 0}}
    for cols in MONTHS:
        for c, _lab, f, _s in cols:
            out[c] = {"head": dict(_HEAD), "cell": dict(_CELL), "num": {"dec": 1, "cat": "pct"} if f == "p" else {"dec": 0, "sep": "in"}}
    return out


def _default_layout():
    dims = ["_d_" + d for d, _l in DIMS]
    return {"order": [SN[0]] + dims + [c for cols in MONTHS for c, _l, _f, _s in cols],
            "groups": [{"name": B_VND, "cols": [SN[0]] + dims}]
                      + [{"name": _month_label(i), "cols": [c for c, _l, _f, _s in cols]} for i, cols in enumerate(MONTHS)],
            "frozen": {SN[0]: 1, "_d_VND_CD": 1, "_d_VND_NM": 1, "_d_MAJ_CAT": 1}}


def _config(refresh=False):
    """Until an admin saves a layout, the Excel's order and month bands are the layout (nothing is written). The month bands
    always carry this month's names (they move on the 1st), whatever an admin saved."""
    v = _engine_config(refresh)
    dflt = _default_layout()
    lay = dict(v.get("layout") or {})
    if not v.get("updated_by"):
        lay = dict(dflt, **lay)
    by_first = {g["cols"][0]: g["name"] for g in dflt["groups"]}
    if lay.get("groups"):
        lay["groups"] = [dict(g, name=by_first.get((g.get("cols") or [None])[0], g.get("name"))) for g in lay["groups"]]
    fm = _default_formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, layout=lay, formats=fm)


EXP.config = _config
router = EXP.router
