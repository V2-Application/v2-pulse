"""VEHICLE TAT - ONE LINER (28-Dec-2026, user: "date wise vehicle TAT ... i need a dashboard one-liner with cards total trip, in-transit,
delayed, hub/store, dc"): page /vehicle-tat-oneliner (pulse/vtat/index.html), data /api/v1/vehicle-tat/trips.

One row per trip from 01-Nov-2026, the same snapshot the VEHICLE TAT report reads (mst.master scm-vehicle-tat; snowflake/scm-vehicle/
v_scm_fleet_vehicle_tat.sql), so the dashboard and the report always agree. The page gets every trip once and does the filters, cards, charts and
tables itself. Who can open it = who can open the VEHICLE TAT report; the Excel needs that report's export right."""
from datetime import datetime, timedelta, timezone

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


# ---- the VEHICLE TAT report's own KPI cards (29-Dec-2026, user: "need to add filter option in vehicle TAT report"): counted from the trips
# the page's search and filters leave, on the table's own rows. Two windows, as the cards say: d = exits of the last 30 days (in transit, late),
# m = exits from the 1st of the month (on time, trips); once the user picks exit dates or a month, both are that selection. g = m by DC / transporter.
IST = timezone(timedelta(hours=5, minutes=30))
CARDS = (("trips", 'sum("TRIP_CNT")'), ("delivered", 'sum("DELIVERED_CNT")'),
         ("on_time_pct", 'sum("ON_TIME_CNT") / nullif(sum("DELIVERED_WITH_TAT_CNT"), 0)'), ("open", 'sum("OPEN_CNT")'),
         ("open_late", 'sum("OPEN_LATE_CNT")'), ("avg_transit_hrs", 'avg("TRANSIT_HRS")'))
GRP = ("ship_point", "fleet", "tpt")
PERIOD = {"EXIT_DT", "MONTH_NAME", "MONTH_START"}


@router.get("/cards")
def cards(q: str = "", filters: str = "", ctx: Ctx = Depends(require("masters.view"))):
    with db.tx() as cur:
        m = masters._master(cur, MASTER, ctx)
    fl = masters.parse_filters(filters, m)
    where, binds = masters.build_where(m, ctx, q, fl)
    ranged = any(f["col"] in PERIOD for f in fl)
    today = datetime.now(IST).date()
    win = {"d": today - timedelta(days=30), "m": today.replace(day=1)}
    cond = {"d": "1=1", "m": "1=1"}
    if not ranged:
        for k, v in win.items():
            binds["__w" + k] = v.isoformat()
            cond[k] = 'f."EXIT_DT" >= to_date(%%(__w%s)s)' % k
    meas = ", ".join('%s as "%s"' % (e, k.upper()) for k, e in CARDS)
    none = ", ".join('null as "%s"' % k.upper() for k in GRP)
    cols = ", ".join('"%s"' % k.upper() for k in GRP)
    sql = ("with f as (select * from %s where %s) select 'd' as \"K\", %s, %s from f where %s union all select 'm', %s, %s from f where %s"
           " union all select 'g', %s, %s from f where %s group by %s"
           % (masters._src(m), where, none, meas, cond["d"], none, meas, cond["m"], cols, meas, cond["m"], cols))
    try:
        res = gateway.run_sql("vtat:cards", sql, binds, masters._key(m, ctx, "cards1", q.strip().lower(), fl, today.isoformat()), ctx.user_id,
                              cache_seconds=m["cache_seconds"] or 900, max_rows=2000, bucket="mstv",
                              limit=masters.MASTER_RATE_PER_HOUR * 2, executor=EXECUTOR)
    except gateway.GatewayError as e:
        raise HTTPException(e.status, str(e))
    low = [c.lower() for c in res["columns"]]
    rows = [dict(zip(low, r)) for r in res["rows"]]
    keys = [k for k, _ in CARDS]

    def nums(r):
        return [None if r.get(k) is None else float(r[k]) for k in keys]

    def part(k):
        return {"columns": [{"key": x} for x in keys], "rows": [nums(r) for r in rows if r["k"] == k]}
    return {"data": {"ranged": ranged, "d": part("d"), "m": part("m"),
                     "g": {"columns": [{"key": x} for x in list(GRP) + keys],
                           "rows": [[r.get(x) for x in GRP] + nums(r) for r in rows if r["k"] == "g"]}}}
