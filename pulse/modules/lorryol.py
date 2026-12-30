"""LORRY RUNNING KM - ONE LINER (30-Dec-2026, V64150: "i need a one-liner of this report and the dashboard and report will be connected through
tabs"): page /lorry-running-km-oneliner (pulse/lorryol/index.html), data /api/v1/lorry-running-km/days?route=dc-hub | hub-store.

One row per lorry per day from 14-Nov-2026, the same view the report's tab reads (mst.master scm-lorry-running-km-dc-hub / -hub-store), so the
dashboard and the report always agree. The page gets every row once and does the dates, filters, cards, charts and tables itself. Who can open it
= who can open the report; the Excel needs the report's export right."""
from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from . import masters
from .vtat import _val

ROUTES = {"dc-hub": "scm-lorry-running-km-dc-hub", "hub-store": "scm-lorry-running-km-hub-store"}
router = APIRouter(prefix="/api/v1/lorry-running-km", tags=["lorry-running-km"])
EXECUTOR = None   # tests inject a fake Snowflake here
MAX_ROWS = 60000
COLS = ("RUN_DATE", "LORRY_NO", "VEHICLE_SIZE", "USE_TYPE", "TPT", "DAY_STATUS", "BGT_KM", "ACT_KM", "RUNNING_CNT", "HOLD_CNT",
        "HALTING_HRS", "RUNNING_HRS", "HALTING_LOCATION", "HOLD_REASON", "LAST_REFRESHED")


@router.get("/days")
def days(route: str = "dc-hub", ctx: Ctx = Depends(require("masters.view"))):
    if route not in ROUTES:
        raise HTTPException(404, "No such route.")
    with db.tx() as cur:
        m = masters._master(cur, ROUTES[route], ctx)   # 404 when the caller may not open the report
    where, binds = masters.build_where(m, ctx, "", [])   # the report's own row scope
    sql = "select %s from %s where %s order by RUN_DATE desc, LORRY_NO" % (", ".join(COLS), masters._src(m), where)
    try:
        res = gateway.run_sql("lorryol:" + route, sql, binds, masters._key(m, ctx, "lorryol1"), ctx.user_id,
                              cache_seconds=m["cache_seconds"] or 900, max_rows=MAX_ROWS, bucket="mst", limit=masters.MASTER_RATE_PER_HOUR,
                              executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    return {"columns": list(COLS), "rows": [[_val(v) for v in r] for r in res["rows"]], "can_export": ctx.can("masters.export")}
