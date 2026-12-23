"""GET /api/v1/focus-one-liner/{stage}: the counts behind the REF ART / BM / SF / FINAL 1_LINERs (22-Dec-2026, user, MDM).
Rules and SQL: focus_menu.py. Who may read: anyone who can open the stage's report master."""
from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from . import focus_menu, masters

router = APIRouter(prefix="/api/v1/focus-one-liner", tags=["bm"])


@router.get("/{stage}")
def counts(stage: str, ctx: Ctx = Depends(require("masters.view"))):
    code = focus_menu.STAGES.get(stage)
    if not code:
        raise HTTPException(404, "Unknown dashboard.")
    with db.tx() as cur:
        m = masters._master(cur, code, ctx)
    where, binds = masters.build_where(m, ctx, "", [])
    sql = focus_menu.counts_sql(stage, "(select * from %s where %s)" % (masters._src(m), where))
    try:
        res = gateway.run_sql("focus-one-liner:" + stage, sql, binds, masters._key(m, ctx, "one-liner"), ctx.user_id,
                              cache_seconds=m["cache_seconds"], max_rows=20000, bucket="mst",
                              limit=masters.MASTER_RATE_PER_HOUR, executor=masters.EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    cols = [c.lower() for c in res["columns"]]
    return {"data": [dict(zip(cols, r)) for r in res["rows"]], "groups": list(focus_menu.GROUPS), "as_of": res["as_of"]}
