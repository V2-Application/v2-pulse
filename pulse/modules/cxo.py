"""CXO dashboards (/cxo/...): the CEO Command Centre page reads one daily snapshot from Snowflake.

The snapshot is built every morning by V2RETAIL.PULSE.SP_BUILD_CXO_CEO (task TSK_BUILD_CXO_CEO) into
PULSE.CXO_CEO_DAILY: one row per section (sales_store, sales_div, sales_daily, inv_*, pur_*, fa_*), PAYLOAD = the
section's rows as a JSON array, ERROR set instead when that section failed to build. The page gets the latest
as-of date through the data gateway (cache, rate limit, query log). Figures are company level, so the gate is the
permission alone (cxo.ceo.view), not the caller's store scope."""
import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from ..data import gateway
from ..iam.context import Ctx
from ..web import require

router = APIRouter(prefix="/api/v1/cxo")
VIEW = require("cxo.ceo.view")
SRC = "V2RETAIL.PULSE.V_CXO_CEO_LATEST"
CACHE_SECONDS = 900
# Sections verified against the MIS Excel / Finance reports. The snapshot also builds work-in-progress sections
# (budgets, norms, T&A, GRC, cash, expenditure, debtors); they stay in Snowflake and are not served until signed off.
LIVE = {"sales_store", "sales_daily", "inv_net", "pur_otb", "pur_po", "fa_overdue"}
# Columns of sales_store that rest on the unverified day split / GP budget; dropped before serving.
WIP_COLS = {"BGT_MTD", "BGT_PSF", "ACH_PCT", "GP_BGT", "GP_BGT_PSF", "GP_ACH", "GM_BGT_PCT", "ST_UNDER", "ST_OVER",
            "GP_UNDER", "GP_OVER", "B_LT80", "B80_90", "B90_100", "B100_110", "B_GT110"}
# Columns of the other live sections that are proxies (₹ OTB via PO cost rate, pro-rated PO budget, daily budget).
WIP_OTHER = {"pur_otb": {"NEG_CR", "POS_CR", "NET_CR"}, "pur_po": {"BUDGET_MONTH_CR", "BUDGET_MTD_CR"},
             "sales_daily": {"BGT", "ACH", "BGT_PSF"}}


@router.get("/ceo")
def ceo(ctx: Ctx = Depends(VIEW)):
    try:
        res = gateway.run_sql("cxo:ceo", f"select AS_OF, SECTION, PAYLOAD, ERROR, BUILT_AT from {SRC}", {}, ["ceo"],
                              ctx.user_id, cache_seconds=CACHE_SECONDS, max_rows=200, bucket="bi", limit=600)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e
    cols = [str(c).upper() for c in res["columns"]]   # the gateway may return column names in lower case
    sections, as_of, built = {}, None, None
    for r in res["rows"]:
        row = dict(zip(cols, r))
        sec = row["SECTION"]
        if sec not in LIVE:
            continue
        payload = row["PAYLOAD"]
        if isinstance(payload, str):
            payload = json.loads(payload)
        drop = WIP_COLS if sec == "sales_store" else WIP_OTHER.get(sec, set())
        payload = [{k: v for k, v in p.items() if k not in drop} for p in (payload or [])]
        sections[sec] = {"rows": payload, "error": row["ERROR"]}
        as_of = row["AS_OF"]
        built = max(built or "", str(row["BUILT_AT"] or ""))
    return {"data": {"as_of": as_of, "built_at": built, "sections": sections, "cached_at": res.get("as_of")}}


PERIOD_PROC = "V2RETAIL.PULSE.SP_CXO_CEO_PERIOD"   # sales / margin / PO raised for a range; stock and overdue as of its end
FIRST_DAY = date(2025, 4, 1)                        # sales history starts 1-Apr-2025


@router.get("/ceo/period")
def ceo_period(frm: date = Query(..., alias="from"), to: date = Query(...), ctx: Ctx = Depends(VIEW)):
    """The page's date selector (Latest day, YTD, custom range). MTD stays on the daily snapshot above."""
    if frm > to or (to - frm).days > 400 or frm < FIRST_DAY:
        raise HTTPException(422, "Pick a range of up to 400 days, from 1 Apr 2025, with the start on or before the end.")
    try:
        res = gateway.run_sql("cxo:period", f"call {PERIOD_PROC}(%(f)s::date, %(t)s::date)",
                              {"f": frm.isoformat(), "t": to.isoformat()}, ["period", frm.isoformat(), to.isoformat()],
                              ctx.user_id, cache_seconds=CACHE_SECONDS, max_rows=1, bucket="bi", limit=600)
    except gateway.GatewayError as e:
        raise HTTPException(getattr(e, "status", 502), str(e)) from e
    out = res["rows"][0][0] if res["rows"] else None
    if isinstance(out, str):
        out = json.loads(out)
    if not out or out.get("error"):
        raise HTTPException(422, (out or {}).get("error") or "No data for that range.")
    sections = {}
    for sec, val in (out.get("sections") or {}).items():
        if sec not in LIVE:
            continue
        drop = WIP_COLS if sec == "sales_store" else WIP_OTHER.get(sec, set())
        sections[sec] = {"rows": [{k: v for k, v in p.items() if k not in drop} for p in (val.get("rows") or [])],
                         "error": None}
    return {"data": {"as_of": out.get("to"), "from": out.get("from"), "to": out.get("to"),
                     "stock_date": out.get("stock_date"), "sections": sections, "cached_at": res.get("as_of")}}
