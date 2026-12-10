"""VENDOR PERFORMANCE (10-Dec-2026, V60755: "replicate https://srm.v2retail.com/analytics/vendor-performance in B&M >
VENDOR, format like /mis/tna-rtng-explorer?rpt=macro"): the SRM portal's Vendor Performance page as a MIS explorer
(same engine and drill-down grid as the T&A Routing Explorer).

DATA: V2RETAIL.PULSE.V_BI_SRM_VENDOR_PERF - latest snapshot of BRONZE.SRM_VENDOR_PERF_MV, a daily copy of SRM's
public.vendor_performance_comprehensive_mv (one row per vendor x major category; SRM refreshes it 07:45 IST) pushed by the
SRM edge function push-vendor-perf-to-snowflake. Rows kept as the SRM page keeps them: vendor code not blank / '0' and
qualified articles, sales or open PO value > 0.

NUMBERS (as SRM): qualified article = lifetime sale >= Rs 1 lakh; sales = lifetime sales of qualified articles; HH/H/N/V/VV
= article performance buckets; HH% = HH / (HH+H+N+V+VV); GP PSF and GP PSF achievement % = area-weighted over qualified
articles; ROI % = EBITDA / investment x 1200; open PO = SRM pending PO lines and value; PO coverage = open PO / sales.
VENDOR SCORE (SRM vendorScoring.ts): GP PSF achievement 40 + ROI 35 + HH% 25 points, 0-100 - computed from each row's
own (aggregated) achievement, ROI and HH%, so a vendor's score at division or company level is the SRM "Vendor-wise"
score. RANK VALUE = sales x GP factor x ROI multiplier x HH multiplier; RANK IN MC = the vendor's position in its major
category by rank value (SRM "Vendor Rank in MC"). REQUIRED PO = 10% / 5% / 3% of sales for HH% >= 70 / >= 50 / lower,
PO SHORTAGE = required - open PO (summed over vendor x major category rows).
"""
import collections
import time

from .mis_explorer_engine import Explorer, make_reader

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_BI_SRM_VENDOR_PERF"

_read, _connect = make_reader("mis-vendor-perf")

# ── the score from aggregates (vendorScoring.ts $() / R()), so every tree level scores its own rows like SRM's vendor-wise view
ACH = "COALESCE(SUM(GP_PSF_ACH_WEIGHTED_SUM) / NULLIF(SUM(ROI_AREA_SQFT), 0), 0)"
ROI = "COALESCE(SUM(ROI_EBITDA_SUM) / NULLIF(SUM(ROI_INVESTMENT_SUM), 0) * 1200, 0)"
HHP = "COALESCE(SUM(HH_COUNT) * 100 / NULLIF(SUM(RATED_ART), 0), 0)"


def _score(ach, roi, hhp):
    return ("LEAST(100, GREATEST(0, "
            f"CASE WHEN {ach} >= 250 THEN 40 WHEN {ach} >= 200 THEN 35 WHEN {ach} >= 150 THEN 30 WHEN {ach} >= 120 THEN 25"
            f" WHEN {ach} >= 100 THEN 20 WHEN {ach} >= 80 THEN 10 WHEN {ach} >= 50 THEN 0 ELSE -10 END"
            f" + CASE WHEN {roi} >= 200 THEN 35 WHEN {roi} >= 150 THEN 30 WHEN {roi} >= 100 THEN 25 WHEN {roi} >= 50 THEN 20"
            f" WHEN {roi} >= 25 THEN 15 WHEN {roi} >= 0 THEN 5 WHEN {roi} >= -25 THEN 0 ELSE -10 END"
            f" + CASE WHEN {hhp} >= 60 THEN 25 WHEN {hhp} >= 45 THEN 20 WHEN {hhp} >= 30 THEN 15 WHEN {hhp} >= 15 THEN 10"
            f" WHEN {hhp} >= 5 THEN 5 ELSE 0 END))")


SCORE_SQL = _score(ACH, ROI, HHP)
RANK_SQL = (f"SUM(TOTAL_SALES) * IFF({ACH} < 100, {ACH} / 100 * 0.5, {ACH} / 100) * GREATEST(0.5, 1 + {ROI} / 100)"
            f" * (1 + {HHP} / 100)")

MEASURES = []


def _m(mid, label, band, sql, fmt="q"):
    MEASURES.append({"id": mid, "label": label, "band": band, "sql": sql, "fmt": fmt})


_A = "ARTICLES"
_m("m_vendors", "Vendors", _A, "COUNT(DISTINCT VENDOR_CODE)")
_m("m_all_art", "All Art", _A, "SUM(ALL_ARTICLES_COUNT)")
_m("m_qual_art", "Qualified Art (>= 1 L sale)", _A, "SUM(QUALIFIED_ARTICLES)")
for _k, _l in (("HH", "HH"), ("H", "H"), ("N", "N"), ("V", "V"), ("VV", "VV")):
    _m(f"m_{_k.lower()}", _l, _A, f"SUM({_k}_COUNT)")
_m("m_hh_pct", "HH %", _A, f"SUM(HH_COUNT) * 100 / NULLIF(SUM(RATED_ART), 0)", "p")
_m("m_high_pct", "High (HH+H) %", _A, "SUM(COALESCE(HH_COUNT, 0) + COALESCE(H_COUNT, 0)) * 100 / NULLIF(SUM(RATED_ART), 0)", "p")
_m("m_low_pct", "Low (V+VV) %", _A, "SUM(COALESCE(V_COUNT, 0) + COALESCE(VV_COUNT, 0)) * 100 / NULLIF(SUM(RATED_ART), 0)", "p")
_S = "SALES"
_m("m_sales", "Lifetime Sales", _S, "SUM(TOTAL_SALES)", "v")
_m("m_ytd", "YTD Sales", _S, "SUM(YTD_SALES)", "v")
_m("m_mtd", "MTD Sales", _S, "SUM(MTD_SALES)", "v")
_m("m_all_sales", "All-Art Lifetime Sales", _S, "SUM(ALL_ARTICLES_LIFETIME_SALES)", "v")
_P = "PROFITABILITY"
_m("m_gp_psf", "GP / Sq Ft", _P, "SUM(GP_PSF_WEIGHTED_SUM) / NULLIF(SUM(ROI_AREA_SQFT), 0)", "x")
_m("m_ach", "GP PSF Ach %", _P, "SUM(GP_PSF_ACH_WEIGHTED_SUM) / NULLIF(SUM(ROI_AREA_SQFT), 0)", "p")
_m("m_roi", "ROI %", _P, "SUM(ROI_EBITDA_SUM) / NULLIF(SUM(ROI_INVESTMENT_SUM), 0) * 1200", "p")
_O = "PO & GRC"
_m("m_po_n", "Open PO Lines", _O, "SUM(ACTIVE_PO_COUNT)")
_m("m_po_v", "Open PO Value", _O, "SUM(TOTAL_PO_VALUE)", "v")
_m("m_grc_v", "GRC Value", _O, "SUM(TOTAL_GRC_VALUE)", "v")
_m("m_po_cov", "PO Coverage %", _O, "SUM(TOTAL_PO_VALUE) * 100 / NULLIF(SUM(TOTAL_SALES), 0)", "p")
_m("m_req_po", "Required PO", _O, "SUM(REQ_PO_VALUE)", "v")
_m("m_po_short", "PO Shortage", _O, "SUM(PO_DEFICIT)", "v")
_m("m_grc_po", "GRC / PO", _O, "SUM(TOTAL_GRC_VALUE) / NULLIF(SUM(TOTAL_PO_VALUE), 0)", "x")
_R = "SCORE & RANK"
_m("m_score", "Vendor Score", _R, SCORE_SQL, "x")
_m("m_rank_val", "Rank Value", _R, RANK_SQL, "v")
_m("m_rank_mc", "Rank in MC", _R, "MIN(RANK_IN_MC)")
_m("m_vnd_mc", "Vendors in MC", _R, "MAX(VENDORS_IN_MC)")

BANDS = [("B1", "Excellent (80+)", 80, None), ("B2", "Good (60-79)", 60, 80), ("B3", "Average (40-59)", 40, 60),
         ("B4", "Below avg (20-39)", 20, 40), ("B5", "Poor (< 20)", None, 20)]

# the view + the row's score band (SRM getScoreBadge) as a slicer
SRC = (f"(SELECT v.*, CASE WHEN VENDOR_SCORE >= 80 THEN '1 EXCELLENT' WHEN VENDOR_SCORE >= 60 THEN '2 GOOD'"
       f" WHEN VENDOR_SCORE >= 40 THEN '3 AVERAGE' WHEN VENDOR_SCORE >= 20 THEN '4 BELOW AVG' ELSE '5 POOR' END AS SCORE_BAND,"
       f" IFF(PO_DEFICIT > 0, 'NEED PO', 'COVERED') AS PO_STATUS FROM {VIEW_} v)")
COLS = ["AS_OF", "DEPT", "VENDOR_CODE", "VENDOR_NAME", "VENDOR_NC", "DIVISION", "MAJOR_CATEGORY", "SCORE_BAND", "PO_STATUS",
        "ALL_ARTICLES_COUNT", "ALL_ARTICLES_LIFETIME_SALES", "QUALIFIED_ARTICLES", "TOTAL_SALES", "YTD_SALES", "MTD_SALES",
        "HH_COUNT", "H_COUNT", "N_COUNT", "V_COUNT", "VV_COUNT", "RATED_ART", "ROI_AREA_SQFT", "GP_PSF_WEIGHTED_SUM",
        "GP_PSF_ACH_WEIGHTED_SUM", "ROI_EBITDA_SUM", "ROI_INVESTMENT_SUM", "ACTIVE_PO_COUNT", "TOTAL_PO_VALUE",
        "TOTAL_GRC_VALUE", "REQ_PO_VALUE", "PO_DEFICIT", "VENDOR_SCORE", "RANK_VALUE", "RANK_IN_MC", "VENDORS_IN_MC"]


def _catalogue():
    groups = collections.OrderedDict()
    for c in MEASURES:
        groups.setdefault(c["band"], []).append({"id": c["id"], "label": c["label"], "fmt": c["fmt"], "sql": c["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": COLS}


_META = {"at": 0.0, "val": None}


def _meta(refresh=False):
    if not refresh and _META["val"] is not None and time.time() - _META["at"] < 300:
        return _META["val"]
    _n, rows = _read(f"SELECT MAX(AS_OF), COUNT(*), ROUND(SUM(TOTAL_SALES), 0), MAX(SRM_REFRESHED_AT) FROM {VIEW_}")
    as_of, n, v, ref = rows[0] if rows else (None, 0, 0, None)
    ready = None
    if as_of is not None and n:
        as_of = as_of.isoformat() if hasattr(as_of, "isoformat") else str(as_of)
        ready = {"run_id": as_of, "as_of": as_of, "status": "OK", "started_at": None, "finished_at": str(ref or ""),
                 "rows": int(n), "requested_by": None, "build_id": f"{as_of}:{n}:{v}"}
    val = {"ready": ready, "latest": ready, "history": [ready] if ready else [], "cat": _catalogue() if ready else None,
           "notices": ["SRM Vendor Performance (srm.v2retail.com/analytics/vendor-performance), one row per vendor x major "
                       "category, copied from the SRM portal every morning after it refreshes (07:45 IST). Qualified article = "
                       "lifetime sale of Rs 1 lakh or more; sales = lifetime sales of qualified articles. Vendor score (0-100) = "
                       "GP PSF achievement 40 + ROI 35 + HH% 25 points, from the row's own totals. Rank in MC = position in the "
                       "major category by rank value (sales x GP factor x ROI multiplier x HH multiplier). Required PO = 10% / 5% "
                       "/ 3% of sales for HH% 70+ / 50+ / lower; PO shortage = required PO - open PO."]}
    _META.update(at=time.time(), val=val)
    return val


LEVELS = collections.OrderedDict([
    ("DIV", ("Division", "DIVISION", None)),
    ("MC", ("Major category", "MAJOR_CATEGORY", None)),
    ("VENDOR", ("Vendor", "VENDOR_NC", None)),
    ("BAND", ("Score band", "SCORE_BAND", None)),
    ("POST", ("PO status", "PO_STATUS", None)),
])

DEFAULT_COLS = [c["id"] for c in MEASURES if c["id"] not in ("m_all_sales", "m_grc_po", "m_vnd_mc", "m_rank_val")]

EXP = Explorer(
    key="vndperf", prefix="/api/v1/mis/vendor-perf", name="Vendor Performance", read=_read, connect=_connect,
    meta=_meta, source=lambda ready: SRC, source_label="SRM vendor_performance_comprehensive_mv (daily copy, BRONZE.SRM_VENDOR_PERF_MV)",
    levels=LEVELS,
    presets={"store": ["DIV", "MC", "VENDOR"], "product": ["VENDOR", "MC"]},
    cfg_table=f"{SCH}.VENDOR_PERF_EXP_CONFIG",
    default_cols=DEFAULT_COLS,
    tile_sql={"T_VND": "COUNT(DISTINCT VENDOR_CODE)", "T_SALES": "SUM(TOTAL_SALES)", "T_PO": "SUM(TOTAL_PO_VALUE)",
              "T_GRC": "SUM(TOTAL_GRC_VALUE)", "T_HH": "SUM(HH_COUNT)", "T_RATED": "SUM(RATED_ART)",
              "T_SHORT": "SUM(PO_DEFICIT)", "T_SCORE": SCORE_SQL},
    grain=["DEPT", "DIVISION", "MAJOR_CATEGORY", "VENDOR_NC"],
    first_dims=[("DEPT", "DEPT"), ("DIVISION", "DIVISION"), ("MAJOR_CATEGORY", "MAJOR CAT"), ("VENDOR_NC", "VENDOR")],
    detail_levels=[],
    lead_dims=[("DEPT", "DEPT")],
    rollup=True,
    level_order={"DIV": "1", "MC": "1", "BAND": "1", "POST": "1"},   # vendors: largest sales first (rank_sql)
    search=["VENDOR", "MC", "DIV"], rank_sql="SUM(TOTAL_SALES)",
    sort_re=r"^m_sales$", file_stem="VENDOR_PERFORMANCE")
_engine_config = EXP.config


def _default_layout():
    groups = collections.OrderedDict()
    for c in MEASURES:
        if c["id"] in DEFAULT_COLS:
            groups.setdefault(c["band"], []).append(c["id"])
    return {"groups": [{"name": g, "cols": ids} for g, ids in groups.items()],
            "frozen": {"_d_DEPT": 1}, "widths": {"_d_DEPT": 40}}


def _config(refresh=False):
    """Until an admin saves a layout, the SRM page's blocks are the layout (nothing is written)."""
    v = _engine_config(refresh)
    if not (v.get("layout") or {}).get("groups"):
        v = dict(v, layout=dict(_default_layout(), **{k: x for k, x in (v.get("layout") or {}).items() if x}))
    return v


EXP.config = _config


# ── SUMMARY: the SRM page's company totals for the rows matching the slicers, and the vendors by score band per
# division (each vendor scored on its division totals, as SRM's vendor-wise view does with a division filter)
from fastapi import Depends  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from ..iam.context import Ctx  # noqa: E402
from ..web import require  # noqa: E402
from .mis_var_explorer import _cached, _num  # noqa: E402


class SummaryReq(BaseModel):
    filters: dict = {}


@EXP.router.post("/summary")
def summary(req: SummaryReq, ctx: Ctx = Depends(require("mis.view"))):
    m = EXP._ready()
    conds, params = EXP._where([], req.filters or {})
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    src = EXP.source(m["ready"])
    sql_t = (f"SELECT COUNT(DISTINCT VENDOR_CODE) VND, SUM(QUALIFIED_ARTICLES) QA, SUM(HH_COUNT) HH, SUM(RATED_ART) RA,"
             f" SUM(TOTAL_SALES) SALES, SUM(TOTAL_PO_VALUE) PO, SUM(TOTAL_GRC_VALUE) GRC, SUM(PO_DEFICIT) SHORT,"
             f" COUNT(DISTINCT IFF(TOTAL_PO_VALUE > 0, VENDOR_CODE, NULL)) VND_PO,"
             f" COUNT(DISTINCT IFF(PO_DEFICIT > 0, VENDOR_CODE, NULL)) VND_SHORT, {SCORE_SQL} SCORE,"
             f" SUM(GP_PSF_ACH_WEIGHTED_SUM) / NULLIF(SUM(ROI_AREA_SQFT), 0) ACH,"
             f" SUM(ROI_EBITDA_SUM) / NULLIF(SUM(ROI_INVESTMENT_SUM), 0) * 1200 ROI FROM {src}{where}")
    band = ", ".join(f"COUNT_IF(S >= {lo if lo is not None else -1}" + (f" AND S < {hi}" if hi else "") + f") AS {k}"
                     for k, _l, lo, hi in BANDS)
    sql_d = (f"SELECT DIVISION, COUNT(*) N, {band}, SUM(SALES) SALES FROM (SELECT DIVISION, VENDOR_CODE, {SCORE_SQL} S,"
             f" SUM(TOTAL_SALES) SALES FROM {src}{where} GROUP BY 1, 2) GROUP BY 1 ORDER BY SALES DESC NULLS LAST")

    def run():
        names, rows = EXP.read(sql_t, params)
        t = {n: _num(v) for n, v in zip(names, rows[0])} if rows else {}
        names, rows = EXP.read(sql_d, params)
        divs = [{n: (_num(v) if n != "DIVISION" else v) for n, v in zip(names, x)} for x in rows]
        return {"total": t, "divisions": divs, "bands": [{"key": k, "label": lab} for k, lab, _lo, _hi in BANDS]}

    return _cached(EXP._ck("sum", m, req.model_dump()), run)


router = EXP.router
