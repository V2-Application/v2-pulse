"""RXL report page (/rxl): store sale vs budget for any dates, with the LYSP comparison picked by the user.

Same data and access as the dynamic report "RXL report" (dataset rxl_daily, view PULSE.V_BI_RXL_DAILY): the caller needs
reports.view and the dataset's audience roles (bi._dataset), and rows are limited to the caller's store scope.
LYSP basis:
  same      same date last year (default)              all rows of the view (main + adjustment rows)
  festival  festival-aligned LYSP, MIS old-store rule  main rows only (LY_BASIS = 'Festival dates')
  custom    last year's sale on dates the user picks   this year from the main rows, last year from GOLD.MIS_STORE_DAY
            over ly_from..ly_to (scaled to this year's days with sales when scale=1); same store = opened on or before
            ly_from and has sale in the LY range.
The page sums the store rows for every level (zone / region / cluster / state / store); /trend serves the daily line and
the state x month matrix with the filters applied in SQL."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from . import bi

router = APIRouter(prefix="/api/v1/rxl")
VIEW = require("reports.view")
V = "V2RETAIL.PULSE.V_BI_RXL_DAILY"
CACHE_SECONDS = 900
FIRST_DAY = date(2025, 4, 1)
MAX_DAYS = 800

SUMS = ("sum(BUDGET_MONTH_D1) MONTH_BUDGET, sum(BUDGET_V) BUDGET, sum(SALE_V) ACTUAL, sum(BUDGETED_SALE_V) ACTUAL_BGT,"
        " sum(BUDGET_ACH_V) BUDGET_ACH, sum(LYSP_V) LYSP, sum(GM_V) GM, sum(LYSP_GM_V) LY_GM, sum(SS_FEST_SALE_V) SSCY,"
        " sum(SS_LYSP_V) SSLY, sum(AREA_DAY) AREA_DAY, sum(AREA_BDAY) AREA_BDAY, sum(SALE_Q) QTY")
ATTRS = ("max(STORE_NAME) STORE_NAME, max(STATE) STATE, max(ZONE_CODE) ZONE, max(REGION_CODE) REGION,"
         " max(CLUSTER_CODE) CLUSTER, to_varchar(max(OPENING_DATE)) OPENING_DATE,"
         " case when max(iff(BUDGET_STATUS = 'BUDGETED', 1, 0)) = 1 then 'BUDGETED'"
         " when max(iff(BUDGET_STATUS = 'UNBUDGETED', 1, 0)) = 1 then 'UNBUDGETED' else 'NO SALES' end BUDGET_STATUS")


def _access(ctx: Ctx):
    with db.tx() as cur:
        bi._dataset(cur, "rxl_daily", ctx)   # 404 when the caller may not use the RXL dataset


def _scope(ctx: Ctx, binds: dict, col: str = "STORE_CODE") -> tuple[str, list]:
    if ctx.scope.all:
        return "1=1", ["ALL"]
    sites = sorted(ctx.scope.sites or [])
    if not sites:
        return "1=0", ["NONE"]
    names = []
    for i, s in enumerate(sites):
        binds["site%d" % i] = s
        names.append("%%(site%d)s" % i)
    return "%s in (%s)" % (col, ", ".join(names)), sites


def _in(binds: dict, prefix: str, col: str, values: list[str]) -> str:
    vals = [v for v in values if v]
    if not vals:
        return ""
    names = []
    for i, v in enumerate(vals[:500]):
        binds["%s%d" % (prefix, i)] = v
        names.append("%%(%s%d)s" % (prefix, i))
    return " and %s in (%s)" % (col, ", ".join(names))


def _run(code: str, sql: str, binds: dict, key: list, ctx: Ctx, max_rows: int = 20000) -> tuple[list[dict], str | None]:
    try:
        res = gateway.run_sql(code, sql, binds, key, ctx.user_id, cache_seconds=CACHE_SECONDS, max_rows=max_rows,
                              bucket="bi", limit=900)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e
    names = [str(c).upper() for c in res["columns"]]   # the gateway may return column names in lower case
    return [dict(zip(names, r)) for r in res["rows"]], res.get("as_of")


def _dates(frm: date, to: date, what: str):
    if frm > to or (to - frm).days > MAX_DAYS or frm < FIRST_DAY:
        raise HTTPException(422, "%s: pick dates from 1 Apr 2025, up to %d days, start on or before end." % (what, MAX_DAYS))


@router.get("/meta")
def meta(ctx: Ctx = Depends(VIEW)):
    _access(ctx)
    rows, _ = _run("rxl:meta", "select to_varchar(max(LAST_SALE_DATE)) LAST_SALE_DATE from %s"
                   " where SALES_DATE >= dateadd(day, -7, current_date())" % V, {}, ["meta"], ctx, 1)
    return {"data": {"last_sale_date": rows[0]["LAST_SALE_DATE"] if rows else None, "first_day": FIRST_DAY.isoformat(),
                     "user": {"name": ctx.display_name, "scope": ctx.scope_label}}}


@router.get("/stores")
def stores(frm: date = Query(..., alias="from"), to: date = Query(...), ly: str = Query("same", pattern="^(same|festival|custom)$"),
           ly_from: date | None = None, ly_to: date | None = None, scale: int = 1, ctx: Ctx = Depends(VIEW)):
    """One row per store: budget, actual, LYSP (by the chosen basis), GM, same-store legs, PSF areas, qty."""
    _access(ctx)
    _dates(frm, to, "Dates")
    binds = {"f": frm.isoformat(), "t": to.isoformat()}
    cond, skey = _scope(ctx, binds)
    if ly in ("same", "festival"):
        basis = " and LY_BASIS = 'Festival dates'" if ly == "festival" else ""
        sql = ("select STORE_CODE, %s, %s from %s where SALES_DATE between %%(f)s::date and %%(t)s::date%s and %s"
               " group by STORE_CODE" % (ATTRS, SUMS, V, basis, cond))
        rows, cached = _run("rxl:stores", sql, binds, ["stores", ly, binds["f"], binds["t"], skey], ctx)
        return {"data": {"stores": rows, "ly": ly, "cached_at": cached}}
    if not ly_from or not ly_to:
        raise HTTPException(422, "Pick the last-year from and to dates.")
    _dates(ly_from, ly_to, "LY dates")
    binds.update({"lf": ly_from.isoformat(), "lt": ly_to.isoformat()})
    m, _ = _run("rxl:meta", "select to_varchar(max(LAST_SALE_DATE)) LAST_SALE_DATE from %s"
                " where SALES_DATE >= dateadd(day, -7, current_date())" % V, {}, ["meta"], ctx, 1)
    last = date.fromisoformat(m[0]["LAST_SALE_DATE"]) if m and m[0]["LAST_SALE_DATE"] else to
    cy_days = max((min(to, last) - frm).days + 1, 0)
    ly_days = (ly_to - ly_from).days + 1
    sc = (cy_days / ly_days) if scale and ly_days and cy_days and cy_days != ly_days else 1.0
    binds["sc"] = sc
    lcond, _ = _scope(ctx, binds, "d.STORE_CODE")
    sql = ("with cy as (select STORE_CODE, %s, %s from %s where SALES_DATE between %%(f)s::date and %%(t)s::date"
           " and LY_BASIS = 'Festival dates' and %s group by STORE_CODE),"
           " ly as (select d.STORE_CODE, sum(d.SALE_V) LY, sum(d.GM_V) LY_GM from V2RETAIL.GOLD.MIS_STORE_DAY d"
           " where d.SALES_DATE between %%(lf)s::date and %%(lt)s::date and %s group by d.STORE_CODE having sum(d.SALE_V) <> 0)"
           " select coalesce(cy.STORE_CODE, ly.STORE_CODE) STORE_CODE, coalesce(cy.STORE_NAME, a.STORE_NAME, ly.STORE_CODE) STORE_NAME,"
           " coalesce(cy.STATE, a.STATE) STATE, coalesce(cy.ZONE, a.ZONE_CODE) ZONE, coalesce(cy.REGION, a.REGION_CODE) REGION,"
           " coalesce(cy.CLUSTER, a.CLUSTER_CODE) CLUSTER, coalesce(cy.OPENING_DATE, to_varchar(a.OPENING_DATE)) OPENING_DATE,"
           " coalesce(cy.BUDGET_STATUS, 'NO SALES') BUDGET_STATUS,"
           " cy.MONTH_BUDGET, cy.BUDGET, cy.ACTUAL, cy.ACTUAL_BGT, cy.BUDGET_ACH, ly.LY * %%(sc)s LYSP, cy.GM, ly.LY_GM * %%(sc)s LY_GM,"
           " iff(a.OPENING_DATE <= %%(lf)s::date and ly.LY > 0, cy.ACTUAL, null) SSCY,"
           " iff(a.OPENING_DATE <= %%(lf)s::date and ly.LY > 0, ly.LY * %%(sc)s, null) SSLY,"
           " coalesce(cy.AREA_DAY, 0) AREA_DAY, cy.AREA_BDAY, cy.QTY"
           " from cy full join ly on ly.STORE_CODE = cy.STORE_CODE"
           " left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.STORE_CODE = coalesce(cy.STORE_CODE, ly.STORE_CODE)"
           % (ATTRS, SUMS, V, cond, lcond))
    rows, cached = _run("rxl:stores-custom", sql, binds, ["custom", binds["f"], binds["t"], binds["lf"], binds["lt"], sc, skey], ctx)
    return {"data": {"stores": rows, "ly": ly, "cy_days": cy_days, "ly_days": ly_days, "scale": sc, "cached_at": cached}}


@router.get("/trend")
def trend(frm: date = Query(..., alias="from"), to: date = Query(...), zone: list[str] = Query([]), region: list[str] = Query([]),
          cluster: list[str] = Query([]), state: list[str] = Query([]), store: list[str] = Query([]),
          budget_status: list[str] = Query([]), ctx: Ctx = Depends(VIEW)):
    """Daily actual vs budget, and Ach% by state and month, for the filtered stores."""
    _access(ctx)
    _dates(frm, to, "Dates")
    binds = {"f": frm.isoformat(), "t": to.isoformat()}
    cond, skey = _scope(ctx, binds)
    flt = (_in(binds, "z", "ZONE_CODE", zone) + _in(binds, "r", "REGION_CODE", region) + _in(binds, "c", "CLUSTER_CODE", cluster)
           + _in(binds, "s", "STATE", state) + _in(binds, "st", "STORE_CODE", store) + _in(binds, "b", "BUDGET_STATUS", budget_status))
    base = "from %s where SALES_DATE between %%(f)s::date and %%(t)s::date and LY_BASIS = 'Festival dates' and %s%s" % (V, cond, flt)
    key = [binds["f"], binds["t"], zone, region, cluster, state, store, budget_status, skey]
    daily, cached = _run("rxl:trend", "select to_varchar(SALES_DATE) D, sum(SALE_V) ACTUAL, sum(BUDGET_V) BUDGET %s"
                         " group by SALES_DATE order by SALES_DATE" % base, dict(binds), ["daily"] + key, ctx, 1000)
    matrix, _ = _run("rxl:trend", "select STATE, to_varchar(date_trunc('month', SALES_DATE)) M, sum(BUDGETED_SALE_V) ACTUAL_BGT,"
                     " sum(BUDGET_ACH_V) BUDGET_ACH %s group by 1, 2 order by 1, 2" % base, dict(binds), ["matrix"] + key, ctx, 5000)
    return {"data": {"daily": daily, "matrix": matrix, "cached_at": cached}}
