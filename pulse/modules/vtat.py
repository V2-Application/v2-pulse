"""VEHICLE TAT - ONE LINER (28-Dec-2026, user: "date wise vehicle TAT ... i need a dashboard one-liner with cards total trip, in-transit,
delayed, hub/store, dc"): page /vehicle-tat-oneliner (pulse/vtat/index.html), data /api/v1/vehicle-tat/trips.

One row per trip from 01-Nov-2026, the same snapshot the VEHICLE TAT report reads (mst.master scm-vehicle-tat; snowflake/scm-vehicle/
v_scm_fleet_vehicle_tat.sql), so the dashboard and the report always agree. The page gets every trip once and does the filters, cards, charts and
tables itself. Who can open it = who can open the VEHICLE TAT report; the Excel needs that report's export right."""
from fastapi import APIRouter, Depends, HTTPException

from .. import db
from ..data import gateway
from ..iam.context import Ctx
from ..web import require
from . import masters

MASTER = "scm-vehicle-tat"
router = APIRouter(prefix="/api/v1/vehicle-tat", tags=["vehicle-tat"])
EXECUTOR = None   # tests inject a fake Snowflake here
MAX_ROWS = 20000
COLS = ("EXIT_DT", "EXIT_TIME", "SHIP_POINT", "VEHICLE_NO", "FLEET", "TPT", "LORRY_SIZE", "TRIP", "DEST_CODES", "EXP_DEL_DT", "DELAY_TRANSIT_DAYS",
        "HUB_STORE_ARRIVAL_AT", "DC_LOADING_ARRIVAL_DATE", "DC_LOADING_ARRIVAL_TIME", "LOC_STATUS", "TAT_STATUS", "CURR_LOCATION", "LOC_BASIS",
        "DRIVER_NAME", "MOB_NO", "DROPS", "DROPS_REACHED", "DELIVERED_CNT", "ON_TIME_CNT", "DELIVERED_WITH_TAT_CNT", "OPEN_CNT", "OPEN_LATE_CNT",
        "TRANSIT_HRS", "ZONE", "LAST_REFRESHED")


def _val(v):
    if v is None or isinstance(v, (str, int)):
        return v
    return v.isoformat() if hasattr(v, "isoformat") else float(v)


@router.get("/trips")
def trips(ctx: Ctx = Depends(require("masters.view"))):
    with db.tx() as cur:
        m = masters._master(cur, MASTER, ctx)   # 404 when the caller may not open the report
    sql = "select %s from %s order by EXIT_DT desc, EXIT_TIME desc, VEHICLE_NO" % (", ".join(COLS), masters._src(m))
    try:
        res = gateway.run_sql("vtat:trips", sql, {}, [m["source_object"], str(m["updated_at"])], ctx.user_id, cache_seconds=m["cache_seconds"] or 900,
                              max_rows=MAX_ROWS, bucket="mst", limit=masters.MASTER_RATE_PER_HOUR, executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    return {"columns": list(COLS), "rows": [[_val(v) for v in r] for r in res["rows"]], "can_export": ctx.can("masters.export")}
