"""Retail Head Dashboard (/retail-head): the Retail section's Mother Dashboard, one tab per subject (Sales first).

Sales tab data comes from two Snowflake views (live views, cached here for 15 minutes):
  PULSE.V_RHD_SALES_STORE  one row per store: zone / region / cluster / state, sale and GM for TD (latest sales day),
                           MTD and the last closed month, each against festival-aligned LYSP (the planning LYSP date
                           map AKS_SILVER.SLV_LYSP_MASTER_PLANNING over GOLD.MIS_STORE_DAY), and the same-store flags.
  PULSE.V_RHD_SEASON_STORE store x season: season-to-date sale per day vs the LYSP season (GOLD.ST_MJ_SALE).
Also QTD (financial quarter to date), budget per period (*_BGT, GOLD.MIS_STORE_DAY.BUDGET_DAY_V = RXL basis) and
                           this year / last year store area as in the MIS RXL file (PULSE.RHD_STORE_LY_AREA) for the
                           MIS GM growth (GM per sq ft vs LYSP GM per sq ft of last year's area).
Rows are limited to the caller's store scope; the page does the Zone / Region / Cluster / State / Store filtering and the
Top / Bottom lists in the browser (a few hundred stores).

GET /range?from=&to= serves the custom dates on the page (a custom current period, or a custom last-year period picked
by the user instead of the festival-aligned LYSP): per store sale and GM over the range, plus its festival-aligned LYSP
(PULSE.V_RHD_LYSP_MAP over GOLD.MIS_STORE_DAY). The same endpoint feeds the Annual Sale Plan tab (budget vs LYSP for
a FY / quarter / month, future days included) and the Store Sale Comparison tab (sale on two date ranges).
/sales also returns "fest": store -> comma list of festival tags (PULSE.V_RHD_STORE_FEST over the store master
AKS_SILVER.SLV_DIM_STORE), for selecting stores by festival on the Store Sale Comparison tab."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/retail-head")
VIEW = require("rhd.view")
DB = "V2RETAIL.PULSE."
CACHE_SECONDS = 900
SALES_COLS = ["STORE_CODE", "STORE_NAME", "ZONE", "REGION", "CLUSTER", "STATE", "SS_MTD", "SS_MC",
              "TD_SALE", "TD_LYSP", "TD_GM", "TD_LYSP_GM", "MTD_SALE", "MTD_LYSP", "MTD_GM", "MTD_LYSP_GM",
              "MC_SALE", "MC_LYSP", "MC_GM", "MC_LYSP_GM", "SS_YTD", "YTD_SALE", "YTD_LYSP", "YTD_GM", "YTD_LYSP_GM",
              "SS_QTD", "QTD_SALE", "QTD_LYSP", "QTD_GM", "QTD_LYSP_GM",
              "TD_BGT", "MTD_BGT", "MC_BGT", "QTD_BGT", "YTD_BGT", "AREA_SQFT", "LY_AREA_SQFT"]
SEASON_COLS = ["STORE_CODE", "SEASON_CODE", "SEASON", "SSN_SALE_PD", "SSN_LYSP_PD", "SSN_DAYS"]


def _scope(ctx: Ctx, binds: dict) -> tuple[str, list]:
    """SQL condition on STORE_CODE for the caller's stores, and the cache-key part that captures it."""
    if ctx.scope.all:
        return "1=1", ["ALL"]
    sites = sorted(ctx.scope.sites or [])
    if not sites:
        return "1=0", ["NONE"]
    names = []
    for i, s in enumerate(sites):
        binds["site%d" % i] = s
        names.append("%%(site%d)s" % i)
    return "STORE_CODE in (%s)" % ", ".join(names), sites


def _run(code: str, sql: str, binds: dict, key: list, ctx: Ctx) -> tuple[list[dict], str | None]:
    try:
        res = gateway.run_sql(code, sql, binds, key, ctx.user_id, cache_seconds=CACHE_SECONDS, max_rows=20000,
                              bucket="bi", limit=600)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e
    names = [str(c).upper() for c in res["columns"]]   # the gateway may return column names in lower case
    return [dict(zip(names, r)) for r in res["rows"]], res.get("as_of")


@router.get("/sales")
def sales(ctx: Ctx = Depends(VIEW)):
    binds: dict = {}
    cond, key = _scope(ctx, binds)
    head, _ = _run("rhd:sales-head", "select max(AS_OF) AS_OF, max(MONTH_START) MONTH_START, max(LAST_MONTH_START) "
                   "LAST_MONTH_START, max(LAST_MONTH_END) LAST_MONTH_END, max(FY_START) FY_START, max(QTR_START) QTR_START from %sV_RHD_SALES_STORE" % DB,
                   {}, ["head", "qtr"], ctx)
    stores, cached = _run("rhd:sales:v4", "select %s from %sV_RHD_SALES_STORE where %s order by STORE_CODE"
                          % (", ".join(SALES_COLS), DB, cond), dict(binds), ["sales", key], ctx)
    seasons, _ = _run("rhd:season", "select %s, AS_OF from %sV_RHD_SEASON_STORE where %s"
                      % (", ".join(SEASON_COLS), DB, cond), dict(binds), ["season", key], ctx)
    fest, _ = _run("rhd:fest", "select STORE_CODE, FEST from %sV_RHD_STORE_FEST where %s" % (DB, cond),
                   dict(binds), ["fest", key], ctx)
    h = head[0] if head else {}
    ssn_asof = seasons[0].pop("AS_OF", None) if seasons else None
    for r in seasons:
        r.pop("AS_OF", None)
    return {"data": {
        "as_of": h.get("AS_OF"), "month_start": h.get("MONTH_START"),
        "last_month_start": h.get("LAST_MONTH_START"), "last_month_end": h.get("LAST_MONTH_END"),
        "fy_start": h.get("FY_START"), "qtr_start": h.get("QTR_START"),
        "season_as_of": ssn_asof, "stores": stores, "seasons": seasons, "cached_at": cached,
        "fest": {r["STORE_CODE"]: r.get("FEST") or "" for r in fest},
        "user": {"name": ctx.display_name, "scope": ctx.scope_label}}}


FIRST_DAY = date(2025, 4, 1)   # GOLD.MIS_STORE_DAY sales history starts 1-Apr-2025
RANGE_SQL = """select * from (
  with cy as (select STORE_CODE st, sum(SALE_V) sale, sum(GM_V) gm, sum(BUDGET_DAY_V) bgt from V2RETAIL.GOLD.MIS_STORE_DAY
              where SALES_DATE between %(f)s::date and %(t)s::date group by 1),
  ly as (select m.STORE_CODE st, sum(s.SALE_V) lysp, sum(s.GM_V) lyspgm
         from V2RETAIL.PULSE.V_RHD_LYSP_MAP m
         join V2RETAIL.GOLD.MIS_STORE_DAY s on s.STORE_CODE = m.STORE_CODE and s.SALES_DATE = m.LYS_DATE
         where m.CAL_DATE between %(f)s::date and %(t)s::date group by 1),
  k as (select st from cy union select st from ly)
  select k.st STORE_CODE, coalesce(a.STORE_NAME, k.st) STORE_NAME,
    coalesce(nullif(trim(a.ZONE_CODE), ''), 'UNMAPPED') ZONE, coalesce(nullif(trim(a.REGION_CODE), ''), 'UNMAPPED') REGION,
    coalesce(nullif(trim(a.CLUSTER_CODE), ''), 'UNMAPPED') CLUSTER, coalesce(nullif(trim(a.STATE), ''), 'UNMAPPED') STATE,
    to_varchar(a.OPENING_DATE) OPENING_DATE, coalesce(cy.sale, 0) SALE, coalesce(cy.gm, 0) GM,
    coalesce(ly.lysp, 0) LYSP, coalesce(ly.lyspgm, 0) LYSP_GM, coalesce(cy.bgt, 0) BGT,
    iff(la.STORE_CODE is not null, la.MIS_AREA_SQFT, coalesce(a.AREA_SQFT, 0)) AREA_SQFT, coalesce(la.LY_AREA_SQFT, 0) LY_AREA_SQFT
  from k left join cy on cy.st = k.st left join ly on ly.st = k.st
  left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.STORE_CODE = k.st
  left join V2RETAIL.PULSE.RHD_STORE_LY_AREA la on la.STORE_CODE = k.st
) where {COND}"""


@router.get("/range")
def sales_range(frm: date = Query(..., alias="from"), to: date = Query(...), ctx: Ctx = Depends(VIEW)):
    """Per-store sale / GM / budget for any date range (custom period, custom last-year period, Annual Sale Plan
    period, Store Sale Comparison ranges), with festival-aligned LYSP. Future days (up to the end of the current
    financial year) are allowed for the plan: they carry budget and LYSP but no sale."""
    today = date.today()
    fy_end = date(today.year + 1 if today.month >= 4 else today.year, 3, 31)
    if frm > to or (to - frm).days > 400 or frm < FIRST_DAY or to > fy_end:
        raise HTTPException(422, "Pick dates from 1 Apr 2025 up to %s, up to 400 days, with the start on or before the end."
                            % fy_end.strftime("%d %b %Y"))
    binds: dict = {"f": frm.isoformat(), "t": to.isoformat()}
    cond, key = _scope(ctx, binds)
    rows, cached = _run("rhd:range:v2", RANGE_SQL.replace("{COND}", cond), binds, ["range", frm.isoformat(), to.isoformat(), key], ctx)
    return {"data": {"from": frm.isoformat(), "to": to.isoformat(), "stores": rows, "cached_at": cached}}


# ---------------------------------------------------------------------------------------------------------------------
# Growth / De-growth Analysis tab: what is working in growth stores and what is not working in de-growth stores, by
# major category, "grid" (range segment, fit, MRP band, vendor) and fabric (fabric pattern MVGR-2, weave).
# Data: PULSE.RHD_GD_SNAP (built by PULSE.SP_RHD_GD_BUILD from SILVER.HERO_SALE_DAILY, store x generic article x day,
# and the generic-article attributes of SILVER.VW_PRODUCT_MASTER): per preset period x store x level x major category x
# value, sale / qty / GM this year and on the MIS LYSP dates (PULSE.V_MIS_LYSP_MAP, the Sales tab's LY).
# The page picks the stores (all growth stores, all de-growth stores, or one store, under its filters) and posts them.
import re as _re

from fastapi import Request
from pydantic import BaseModel, Field

GD_DIMS = [("MC", "Major category"), ("SEG", "Range segment"), ("FIT", "Fit"), ("MRP", "MRP band"), ("VND", "Vendor"),
           ("FAB", "Fabric (MVGR)"), ("WVE", "Weave")]
GD_KEEP = 40            # rows kept per list (top and bottom by change in sale)
_STORE_RE = _re.compile(r"^[A-Z0-9]{2,8}$")


class GrowthIn(BaseModel):
    period: str = Field(pattern=r"^(TD|MTD|QTD|MC|YTD|CUS)$")
    stores: list[str] = Field(min_length=1, max_length=2000)
    mode: str = Field("growth", pattern=r"^(growth|degrowth)$")
    label: str = Field("", max_length=300)
    # Live mode (custom period, a closed quarter, or custom LY dates): the current dates, and optionally the LY dates
    # to compare with instead of LYSP; scale = LY scaled to the current period's days when the lengths differ.
    date_from: date | None = None
    date_to: date | None = None
    ly_from: date | None = None
    ly_to: date | None = None
    scale: bool = True


def _gd_dates(body: GrowthIn):
    """(live, cy, ly, sc): live = query HERO_SALE_DAILY for the dates; else the preset snapshot."""
    if not body.date_from and not body.ly_from:
        if body.period == "CUS":
            raise HTTPException(422, "Pick the custom dates.")
        return False, None, None, 1.0
    if not body.date_from or not body.date_to:
        raise HTTPException(422, "Pick the period dates.")
    cy = (body.date_from, body.date_to)
    ly = (body.ly_from, body.ly_to) if body.ly_from or body.ly_to else None
    today = date.today()
    for r in [cy] + ([ly] if ly else []):
        if not r[0] or not r[1] or r[0] > r[1] or r[0] < FIRST_DAY or r[1] > today or (r[1] - r[0]).days > 400:
            raise HTTPException(422, "Pick dates from 1 Apr 2025 up to today, up to 400 days, with the start on or "
                                     "before the end.")
    cyd = (cy[1] - cy[0]).days + 1
    lyd = (ly[1] - ly[0]).days + 1 if ly else cyd
    return True, cy, ly, (cyd / lyd if ly and body.scale and lyd != cyd else 1.0)


_GD_KEYS = ("coalesce(a.MC, h.MAJ_CAT, 'NA') mc, coalesce(a.SEG, 'NA') seg, coalesce(a.FIT, 'NA') fit, "
            "coalesce(a.MRPB, 'NA') mrp, coalesce(a.VND, 'NA') vnd, coalesce(a.FAB, 'NA') fab, coalesce(a.WVE, 'NA') wve, "
            "sum(h.SALE_V) v, sum(h.SALE_Q) q, sum(h.GM_V) gm")
_GD_ART = "left join V2RETAIL.PULSE.RHD_GD_ART a on a.G = h.GEN_ART_NUMBER::varchar"


def _gd_live_rows(codes: list[str], cy, ly, ctx: Ctx) -> tuple[list[dict], str | None]:
    """Same rows as the snapshot (DIM, MAJ_CAT, VAL, CY_*, LY_*) for any dates, straight from SILVER.HERO_SALE_DAILY.
    LY = LYSP (PULSE.V_MIS_LYSP_MAP over the current dates) or the sale on the LY dates given (unscaled here)."""
    binds: dict = {"f": cy[0].isoformat(), "t": cy[1].isoformat()}
    names = []
    for i, c in enumerate(codes):
        binds["s%d" % i] = c
        names.append("%%(s%d)s" % i)
    inl = ", ".join(names)
    cy_sql = ("select %s from V2RETAIL.SILVER.HERO_SALE_DAILY h %s where h.DT between %%(f)s::date and %%(t)s::date "
              "and h.ST_CD in (%s) group by 1, 2, 3, 4, 5, 6, 7" % (_GD_KEYS, _GD_ART, inl))
    if ly:
        binds.update({"lf": ly[0].isoformat(), "lt": ly[1].isoformat()})
        ly_sql = ("select %s from V2RETAIL.SILVER.HERO_SALE_DAILY h %s where h.DT between %%(lf)s::date and %%(lt)s::date "
                  "and h.ST_CD in (%s) group by 1, 2, 3, 4, 5, 6, 7" % (_GD_KEYS, _GD_ART, inl))
    else:
        ly_sql = ("select %s from V2RETAIL.PULSE.V_MIS_LYSP_MAP m join V2RETAIL.SILVER.HERO_SALE_DAILY h "
                  "on h.ST_CD = m.STORE_CODE and h.DT = m.LYS_DATE %s where m.CAL_DATE between %%(f)s::date and %%(t)s::date "
                  "and m.STORE_CODE in (%s) group by 1, 2, 3, 4, 5, 6, 7" % (_GD_KEYS, _GD_ART, inl))
    sql = ("with cy as (%s), ly as (%s), u as (select mc, seg, fit, mrp, vnd, fab, wve, v cv, q cq, gm cg, 0 lv, 0 lq, 0 lg from cy "
           "union all select mc, seg, fit, mrp, vnd, fab, wve, 0, 0, 0, v, q, gm from ly) "
           "select case when grouping(seg) = 0 then 'SEG' when grouping(fit) = 0 then 'FIT' when grouping(mrp) = 0 then 'MRP' "
           "when grouping(vnd) = 0 then 'VND' when grouping(fab) = 0 then 'FAB' when grouping(wve) = 0 then 'WVE' else 'MC' end DIM, "
           "mc MAJ_CAT, coalesce(seg, fit, mrp, vnd, fab, wve, mc) VAL, sum(cv) CY_V, sum(cq) CY_Q, sum(cg) CY_GM, "
           "sum(lv) LY_V, sum(lq) LY_Q, sum(lg) LY_GM, %%(t)s::date AS_OF from u "
           "group by grouping sets ((mc), (mc, seg), (mc, fit), (mc, mrp), (mc, vnd), (mc, fab), (mc, wve))" % (cy_sql, ly_sql))
    return _run("rhd:gd:live:v1", sql, binds, ["gdl", binds["f"], binds["t"], binds.get("lf"), binds.get("lt"), codes], ctx)


def _gd_fetch(body: GrowthIn, codes: list[str], ctx: Ctx):
    live, cy, ly, sc = _gd_dates(body)
    if not live:
        return _gd_rows(body.period, codes, ctx) + (None,)
    rows, cached = _gd_live_rows(codes, cy, ly, ctx)
    if sc != 1.0:
        for r in rows:
            for k in ("LY_V", "LY_Q", "LY_GM"):
                r[k] = float(r.get(k) or 0) * sc
    desc = "%s to %s vs %s" % (cy[0].strftime("%d %b %Y"), cy[1].strftime("%d %b %Y"),
                               ("LY %s to %s%s" % (ly[0].strftime("%d %b %Y"), ly[1].strftime("%d %b %Y"),
                                                   " scaled to the same days" if sc != 1.0 else "")) if ly else "LYSP")
    return rows, cached, desc


def _gd_stores(body: GrowthIn, ctx: Ctx) -> list[str]:
    codes = sorted({s.strip().upper() for s in body.stores if _STORE_RE.match(s.strip().upper())})
    if not ctx.scope.all:
        allowed = set(ctx.scope.sites or [])
        codes = [c for c in codes if c in allowed]
    if not codes:
        raise HTTPException(422, "Pick at least one store in your scope.")
    return codes


def _gd_rows(period: str, codes: list[str], ctx: Ctx) -> tuple[list[dict], str | None]:
    binds: dict = {"p": period}
    names = []
    for i, c in enumerate(codes):
        binds["s%d" % i] = c
        names.append("%%(s%d)s" % i)
    sql = ("select DIM, MAJ_CAT, VAL, sum(CY_V) CY_V, sum(CY_Q) CY_Q, sum(CY_GM) CY_GM, sum(LY_V) LY_V, sum(LY_Q) LY_Q, "
           "sum(LY_GM) LY_GM, max(AS_OF) AS_OF from %sRHD_GD_SNAP where P = %%(p)s and ST_CD in (%s) group by 1, 2, 3"
           % (DB, ", ".join(names)))
    return _run("rhd:gd:v1", sql, binds, ["gd", period, codes], ctx)


def _gd_item(name: str, a: list) -> dict:
    return {"n": name, "cy": round(a[0]), "ly": round(a[3]), "cyq": round(a[1]), "lyq": round(a[4]),
            "cygm": round(a[2]), "lygm": round(a[5]), "d": round(a[0] - a[3])}


def _gd_build(rows: list[dict]) -> dict:
    """Per level: totals by value and by major category x value, cut to the GD_KEEP biggest gains and losses."""
    by_val: dict = {}
    by_mc: dict = {}
    tot = [0.0] * 6
    for r in rows:
        dim = r["DIM"]
        v = [float(r.get(k) or 0) for k in ("CY_V", "CY_Q", "CY_GM", "LY_V", "LY_Q", "LY_GM")]
        if dim == "MC":
            tot = [a + b for a, b in zip(tot, v)]
        val = str(r.get("VAL") or "NA")
        for store, key in ((by_val, (dim, val)), (by_mc, (dim, str(r.get("MAJ_CAT") or "NA"), val))):
            cur = store.get(key)
            store[key] = [a + b for a, b in zip(cur, v)] if cur else v

    def cut(items):
        items.sort(key=lambda x: x["d"], reverse=True)
        if len(items) <= 2 * GD_KEEP:
            return items
        return items[:GD_KEEP] + items[-GD_KEEP:]

    out = {}
    for dim, _ in GD_DIMS:
        vals = [_gd_item(k[1], a) for k, a in by_val.items() if k[0] == dim]
        mcs = [] if dim == "MC" else [dict(_gd_item(k[2], a), mc=k[1]) for k, a in by_mc.items() if k[0] == dim]
        out[dim] = {"by_val": cut(vals), "by_mc": cut(mcs), "n_val": len(vals)}
    return {"levels": out, "total": _gd_item("Total", tot)}


def _pct(a, b):
    return (a / b - 1) * 100 if b else None


def _lk(v):   # rupees -> "12.3 L"
    return "%s L" % format(round(v / 1e5, 1), ",")


def _gd_points(data: dict, mode: str) -> list[str]:
    """Rule-based action points from the figures (shown at once; the AI suggestions add to them on request)."""
    lv, t = data["levels"], data["total"]
    pts = []
    growth = mode == "growth"
    if t["ly"]:
        g, gq = _pct(t["cy"], t["ly"]), _pct(t["cyq"], t["lyq"])
        asp_cy = t["cy"] / t["cyq"] if t["cyq"] else 0
        asp_ly = t["ly"] / t["lyq"] if t["lyq"] else 0
        if g is not None and gq is not None and asp_ly:
            ga = (asp_cy / asp_ly - 1) * 100      # change in selling price per piece
            if abs(gq) >= abs(ga):
                drv = ("mainly by more pieces sold" if gq >= 0
                       else "mainly by fewer pieces sold (footfall, availability or range)")
            else:
                drv = ("mainly by a higher price per piece (mix moved to costlier items)" if ga >= 0
                       else "mainly by a lower price per piece (mix moved to cheaper items, or more discount)")
            pts.append("Sale %+.1f%% vs LYSP: pieces sold %+.1f%%, selling price per piece %+.1f%% (Rs %s → Rs %s). "
                       "The change is driven %s." % (g, gq, ga, format(round(asp_ly), ","), format(round(asp_cy), ","), drv))
    # No GM comparison here: SILVER.HERO_SALE_DAILY carries no usable GM for last year's dates (0 for Oct-Nov 2025);
    # GM growth stays on the Sales tab (MIS basis).
    mc =[x for x in lv["MC"]["by_val"] if (x["d"] > 0 if growth else x["d"] < 0)]
    mc.sort(key=lambda x: x["d"], reverse=growth)
    for x in mc[:3]:
        gg = _pct(x["cy"], x["ly"])
        gtxt = ", %+d%%" % round(gg) if gg is not None else ", new"
        if growth:
            pts.append("%s is a top driver: %s → %s (+%s%s). Keep depth and display, and push it in the de-growth stores."
                       % (x["n"], _lk(x["ly"]), _lk(x["cy"]), _lk(x["d"]), gtxt))
        elif x["cy"] < 0.2 * x["ly"]:
            pts.append("%s has almost stopped selling: %s last year vs %s now. Check whether the range is in the store "
                       "at all (stock, listing, allocation)." % (x["n"], _lk(x["ly"]), _lk(x["cy"])))
        else:
            pts.append("%s is the biggest loss: %s → %s (-%s%s). Check stock / fill rate, size availability and display."
                       % (x["n"], _lk(x["ly"]), _lk(x["cy"]), _lk(-x["d"]), gtxt))
    for dim, what in (("SEG", "Range segment"), ("MRP", "MRP band"), ("FAB", "Fabric"), ("FIT", "Fit")):
        items = [x for x in lv[dim]["by_val"] if x["n"] != "NA" and (x["d"] > 0 if growth else x["d"] < 0)]
        items.sort(key=lambda x: x["d"], reverse=growth)
        if items:
            x = items[0]
            gg = _pct(x["cy"], x["ly"])
            pts.append("%s %s %s: %s → %s (%s%s%s)." % (
                what, x["n"], "is working best" if growth else "is losing most", _lk(x["ly"]), _lk(x["cy"]),
                "+" if x["d"] >= 0 else "-", _lk(abs(x["d"])), ", %+d%%" % round(gg) if gg is not None else ", new"))
    return pts


@router.post("/growth")
def growth(body: GrowthIn, ctx: Ctx = Depends(VIEW)):
    codes = _gd_stores(body, ctx)
    rows, cached, desc = _gd_fetch(body, codes, ctx)
    data = _gd_build(rows)
    as_of = next((r.get("AS_OF") for r in rows if r.get("AS_OF")), None)
    data.update({"period": body.period, "dates": desc, "stores": len(codes), "as_of": as_of, "cached_at": cached,
                 "dims": [{"k": k, "l": l} for k, l in GD_DIMS], "points": _gd_points(data, body.mode)})
    return {"data": data}


GD_AI_SYSTEM = """You are a senior retail merchandising analyst for V2 Retail, an Indian value-fashion retail chain \
(apparel, footwear and general merchandise; stores mostly in tier 2-4 towns of North, East and North-East India).
The Retail Head is looking at %(what)s: %(label)s, period %(period)s, compared with LYSP (last year's sale on the \
festival-aligned dates). The user message has the exact figures: sale this year (CY) and last year (LY) in lakh rupees \
and growth %%, by major category, range segment (E economy, V value, P premium, SP super premium), MRP band (rupees), \
fit, fabric pattern (MVGR codes such as SLD solid, PRT print, DNM denim, OD over-dyed, CHK check, STP stripe), weave \
and vendor, overall and within major category.
Write %(ask)s
Rules: use ONLY these figures, quote the numbers you rely on, name the exact categories / segments / fabrics / vendors, \
no generic advice, no preamble, no headings. 6-8 bullets starting with "- ", each one or two lines, most valuable \
first, each starting with a short title in **bold**. Then one line starting "Watch:" with the 2-3 numbers to track."""


@router.post("/growth/ai")
def growth_ai(body: GrowthIn, request: Request, ctx: Ctx = Depends(VIEW)):
    from .. import audit
    from . import assist
    try:
        gateway._rate_limit(ctx.user_id, "assist", assist.RATE_PER_HOUR)
    except gateway.GatewayError:
        raise HTTPException(429, "You have asked for AI suggestions %d times this hour. Try again later."
                            % assist.RATE_PER_HOUR)
    codes = _gd_stores(body, ctx)
    rows, _, desc = _gd_fetch(body, codes, ctx)
    data = _gd_build(rows)
    growth_mode = body.mode == "growth"
    t = data["total"]
    lines = ["TOTAL: CY %.1f L, LY %.1f L, growth %s, qty CY %d LY %d, GM%% this year %.1f (no LY GM), stores %d" % (
        t["cy"] / 1e5, t["ly"] / 1e5, ("%+.1f%%" % _pct(t["cy"], t["ly"])) if t["ly"] else "n/a", t["cyq"], t["lyq"],
        t["cygm"] / t["cy"] * 100 if t["cy"] else 0, len(codes))]

    def fmt(x):
        g = _pct(x["cy"], x["ly"])
        return "%s%s CY %.1f LY %.1f %s" % ((x["mc"] + " · ") if x.get("mc") else "", x["n"], x["cy"] / 1e5,
                                             x["ly"] / 1e5, ("%+.0f%%" % g) if g is not None else "new")
    for dim, name in GD_DIMS:
        lv = data["levels"][dim]
        if lv["by_val"]:
            lines.append("%s, biggest gains: %s" % (name, "; ".join(fmt(x) for x in lv["by_val"][:12])))
            lines.append("%s, biggest losses: %s" % (name, "; ".join(fmt(x) for x in reversed(lv["by_val"][-12:]))))
        if lv["by_mc"]:
            lst = lv["by_mc"][:12] if growth_mode else list(reversed(lv["by_mc"][-12:]))
            lines.append("%s within major category, biggest %s: %s" % (name, "gains" if growth_mode else "losses",
                                                                      "; ".join(fmt(x) for x in lst)))
    what = ("the GROWTH stores (sale above LYSP)" if growth_mode else "the DE-GROWTH stores (sale at or below LYSP)")
    ask = ("what is working well in these stores, as action points to sustain it and replicate it in other stores."
           if growth_mode else "what is not working in these stores, as action points for a major turnaround (range, "
           "depth, price mix, fabric, vendor, display, stock), with the size of the prize where the figures allow.")
    sysmsg = GD_AI_SYSTEM % {"what": what, "label": body.label or ("%d stores" % len(codes)),
                             "period": desc or body.period, "ask": ask}
    msgs = [{"role": "system", "content": sysmsg}, {"role": "user", "content": "\n".join(lines)[:40000]}]
    try:
        text, usage = assist._complete(msgs)
    except Exception as e:  # noqa: BLE001
        audit.action_now(ctx, "rhd.growth_ai", "page", "/retail-head", {"error": str(e)[:300]}, outcome="error",
                         req=request)
        raise HTTPException(502, "Claude could not answer just now. Try again in a minute.")
    audit.action_now(ctx, "rhd.growth_ai", "page", "/retail-head",
                     {"period": body.period, "mode": body.mode, "stores": len(codes),
                      "tokens": usage.get("total_tokens")}, req=request)
    return {"data": {"text": text.strip(), "model": assist.MODEL}}
