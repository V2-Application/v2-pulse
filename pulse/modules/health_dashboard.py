"""V2Pulse health: how long people wait for dashboards, where each click was answered (Postgres copy or Snowflake),
how much background pre-warm work runs, and which datasets are slow or failing.

Built 20-Nov-2026 after the morning freeze (dashboard queries took every database connection) and the finding that
pre-warm sent ~5x more Snowflake queries than people did. Use it to see whether those fixes hold.

Source: the Postgres view health.v_pulse_usage (db/migrations/0023_pulse_health.sql) over data.query_log and
mart.dataset, last 30 days, one row per IST day x hour x dataset x engine x who. It is read straight from V2Pulse's
own Postgres (source_object PULSE_LOCAL.HEALTH.V_PULSE_USAGE, see bi.local_target), so it uses no Snowflake
credits and is at most LOCAL_CACHE_MIN (5) minutes old."""
import json

from .bi_catalog import D, M, V

CATEGORY = "Platform"
AUDIENCE = ["PLATFORM", "PORTAL_ADMIN", "IT_ADMIN"]
VIEW = "V_PULSE_USAGE"
SOURCE = "PULSE_LOCAL.HEALTH." + VIEW

DIMS = [
    D("day", "Day", "D", "date", "Time"), D("week", "Week", "D", "date", "Time", "week"),
    D("hour", "Hour (IST)", "HOUR_IST", group="Time"),
    D("dataset", "Dataset", "DATASET_NAME", group="What"), D("dataset_code", "Dataset code", "DATASET", group="What"),
    D("copy_status", "Postgres copy status (now)", "COPY_STATUS", group="What"),
    D("engine", "Answered by", "ENGINE", group="Where"), D("who", "Who asked", "WHO", group="Who"),
]
MEASURES = [
    M("clicks", "Queries", "CLICKS", time_agg="sum"),
    M("runs", "Queries run (not from cache)", "RUNS", time_agg="sum"),
    M("cache_hits", "Answered from cache", "CACHE_HITS", time_agg="sum"),
    M("cache_rate", "Cache hit rate", agg="ratio", num="cache_hits", den="clicks", fmt="pct"),
    M("wait_min", "Waiting time, all (minutes)", "WAIT_MIN", time_agg="sum"),
    M("slow_10s", "Queries over 10 s", "SLOW_10S", time_agg="sum"),
    M("slow_30s", "Queries over 30 s", "SLOW_30S", time_agg="sum"),
    M("errors", "Errors", "ERRORS", time_agg="sum"),
    M("error_rate", "Error rate", agg="ratio", num="errors", den="clicks", fmt="pct"),
    M("people_clicks", "People's clicks", "PEOPLE_CLICKS", time_agg="sum"),
    M("people_runs", "People's clicks run (not from cache)", "PEOPLE_RUNS", time_agg="sum"),
    M("people_wait_min", "People's waiting time (minutes)", "PEOPLE_WAIT_MIN", time_agg="sum"),
    M("people_wait_s", "People's waiting time (seconds)", "PEOPLE_WAIT_S", time_agg="sum"),
    M("avg_wait_s", "Average wait per click run (seconds)", agg="ratio", num="people_wait_s", den="people_runs"),
    M("people_copy_clicks", "People's clicks answered by a Postgres copy", "PEOPLE_COPY_CLICKS", time_agg="sum"),
    M("copy_share", "Share of people's clicks from a Postgres copy", agg="ratio", num="people_copy_clicks",
      den="people_clicks", fmt="pct"),
    M("people_slow_10s", "People's clicks over 10 s", "PEOPLE_SLOW_10S", time_agg="sum"),
    M("slow_share", "Share of people's clicks over 10 s", agg="ratio", num="people_slow_10s", den="people_runs", fmt="pct"),
    M("bg_clicks", "Background (pre-warm) queries", "BG_CLICKS", time_agg="sum"),
    M("bg_wait_min", "Background query time (minutes)", "BG_WAIT_MIN", time_agg="sum"),
    M("datasets", "Datasets", "DATASET", agg="count_distinct"),
]


def _k(id_, title, m, x, y, w=3):
    return V(id_, "kpi", title, x, y, w, 2, measures=[m])


def _tbl(id_, title, x, y, w, h, dims, measures, by, dir_="desc", limit=500):
    return V(id_, "table", title, x, y, w, h, dims=dims, measures=measures, sort={"by": by, "dir": dir_}, limit=limit)


PAGES = [
    {"id": "p1", "name": "Overview", "slicers": [{"dim": "day"}, {"dim": "dataset"}],
     "visuals": [
         _k("k1", "People's waiting time (minutes)", "people_wait_min", 0, 0),
         _k("k2", "Average wait per click (seconds)", "avg_wait_s", 3, 0),
         _k("k3", "Clicks answered by a Postgres copy", "copy_share", 6, 0),
         _k("k4", "Clicks over 10 seconds", "slow_share", 9, 0),
         V("c1", "column", "People's waiting time per day (minutes)", 0, 2, 8, 8, dims=["day"],
           measures=["people_wait_min"], sort={"by": "day", "dir": "asc"}, limit=40),
         V("c2", "donut", "Where people's clicks were answered", 8, 2, 4, 8, dims=["engine"],
           measures=["people_clicks"], sort={"by": "people_clicks", "dir": "desc"}, limit=5),
         V("c3", "column", "Queries per day: people vs background pre-warm", 0, 10, 8, 8, dims=["day"],
           measures=["people_clicks", "bg_clicks"], sort={"by": "day", "dir": "asc"}, limit=40),
         V("c4", "column", "When people wait: waiting minutes by hour of day (IST)", 8, 10, 4, 8, dims=["hour"],
           measures=["people_wait_min"], sort={"by": "hour", "dir": "asc"}, limit=24),
     ]},
    {"id": "p2", "name": "Slowest datasets", "slicers": [{"dim": "day"}, {"dim": "copy_status"}, {"dim": "engine"}],
     "visuals": [
         V("c1", "bar", "Where people waited longest (minutes)", 0, 0, 12, 8, dims=["dataset"],
           measures=["people_wait_min"], sort={"by": "people_wait_min", "dir": "desc"}, limit=15),
         _tbl("t1", "Every dataset people opened, longest total wait first", 0, 8, 12, 14,
              ["dataset", "copy_status"],
              ["people_clicks", "people_wait_min", "avg_wait_s", "copy_share", "people_slow_10s", "errors"],
              "people_wait_min", limit=1000),
     ]},
    {"id": "p3", "name": "Postgres copies", "slicers": [{"dim": "day"}, {"dim": "copy_status"}],
     "visuals": [
         _tbl("t1", "People's clicks by copy status: a serving copy should answer most of them", 0, 0, 12, 6,
              ["copy_status"], ["people_clicks", "copy_share", "people_wait_min", "avg_wait_s", "datasets"],
              "people_clicks", limit=10),
         V("c1", "line", "Share of people's clicks answered by a Postgres copy, per day", 0, 6, 12, 7, dims=["day"],
           measures=["copy_share"], sort={"by": "day", "dir": "asc"}, limit=40),
         _tbl("t2", "Datasets with a serving copy, but clicks still going to Snowflake (lowest copy share first)",
              0, 13, 12, 12, ["dataset", "copy_status"], ["copy_share", "people_clicks", "people_wait_min", "avg_wait_s"],
              "copy_share", dir_="asc", limit=1000),
     ]},
    {"id": "p4", "name": "Background load", "slicers": [{"dim": "day"}],
     "visuals": [
         _k("k1", "Background (pre-warm) queries", "bg_clicks", 0, 0),
         _k("k2", "Background query time (minutes)", "bg_wait_min", 3, 0),
         _k("k3", "People's clicks", "people_clicks", 6, 0),
         _k("k4", "People's waiting time (minutes)", "people_wait_min", 9, 0),
         V("c1", "column", "Background query time per day (minutes)", 0, 2, 12, 8, dims=["day"],
           measures=["bg_wait_min"], sort={"by": "day", "dir": "asc"}, limit=40),
         _tbl("t1", "Datasets pre-warm runs most: background time vs people's clicks", 0, 10, 12, 12,
              ["dataset", "copy_status"], ["bg_clicks", "bg_wait_min", "people_clicks"], "bg_wait_min", limit=1000),
     ]},
    {"id": "p5", "name": "Errors", "slicers": [{"dim": "day"}, {"dim": "who"}],
     "visuals": [
         V("c1", "column", "Errors per day", 0, 0, 12, 7, dims=["day"], measures=["errors"],
           sort={"by": "day", "dir": "asc"}, limit=40),
         _tbl("t1", "Datasets with errors, most first", 0, 7, 12, 12, ["dataset", "engine", "who"],
              ["errors", "clicks", "error_rate"], "errors", limit=500),
     ]},
]

DATASETS = [dict(code="pulse_health", name="V2Pulse health", view=VIEW, snapshot_dim=None, scope=None, cache=300,
                 audience=AUDIENCE, dimensions=DIMS, measures=MEASURES,
                 description="Every dashboard query in V2Pulse over the last 30 days, per IST day, hour, dataset, engine "
                             "(Postgres copy or Snowflake) and who asked (people or background pre-warm): counts, waiting "
                             "time, slow queries, cache hits and errors, with each dataset's Postgres copy status now.",
                 refresh="Live from V2Pulse's own database (no Snowflake); results are cached for up to 5 minutes.")]
REPORTS = [dict(name="V2Pulse health", category=CATEGORY, dataset="pulse_health", audience=AUDIENCE,
                description="Is V2Pulse fast? How long people wait for dashboards, how many clicks the Postgres copies "
                            "answer, which datasets are slowest, how much background pre-warm work runs, and where errors "
                            "come from. Last 30 days, updated every 5 minutes.",
                definition={"version": 1, "filters": [], "pages": PAGES})]


_refresh_thread: dict = {"t": None, "last": None}


def refresh_tick() -> dict:
    """Worker job health_refresh (every 15 min): refresh the 30-day summary in a background thread, so the
    worker's main loop (the Dump Scheduler included) is never held up. CONCURRENTLY: readers are not blocked."""
    import threading
    import time
    from .. import db
    t = _refresh_thread["t"]
    if t is not None and t.is_alive():
        return {"running": True}

    def run():
        t0 = time.monotonic()
        try:
            with db.tx() as cur:
                cur.execute("set local statement_timeout = '600s'")
                cur.execute("select health.refresh_usage()")
            _refresh_thread["last"] = {"ok": True, "seconds": round(time.monotonic() - t0, 1)}
        except Exception as e:  # noqa: BLE001
            _refresh_thread["last"] = {"ok": False, "error": str(e)[:300]}
        print("health_refresh %s" % json.dumps(_refresh_thread["last"]), flush=True)

    t = threading.Thread(target=run, name="health-refresh", daemon=True)
    _refresh_thread["t"] = t
    t.start()
    return {"started": True, "previous": _refresh_thread["last"]}


def seed(cur, rid):
    """Keep the dataset and dashboard in step with this module on every start, and point the dataset at its local
    Postgres view (hero_catalog.seed inserts every dataset with a V2RETAIL.PULSE source)."""
    d, r = DATASETS[0], REPORTS[0]
    cur.execute("savepoint pulse_health")    # own savepoint: a failure here must never stop V2Pulse starting
    try:
        cur.execute("update bi.dataset set name = %s, description = %s, source_object = %s, dimensions = %s, measures = %s,"
                    " refresh_note = %s, audience_roles = %s, cache_seconds = %s, updated_at = now() where code = %s",
                    (d["name"], d["description"], SOURCE, json.dumps(d["dimensions"]), json.dumps(d["measures"]),
                     d["refresh"], d["audience"], d["cache"], d["code"]))
        cur.execute("update bi.report set name = %s, description = %s, definition = %s, audience_roles = %s,"
                    " updated_at = now() where id = %s",
                    (r["name"], r["description"], json.dumps(r["definition"]), r["audience"], rid(r)))
        cur.execute("release savepoint pulse_health")
    except Exception as e:  # noqa: BLE001
        cur.execute("rollback to savepoint pulse_health")
        import logging
        logging.getLogger("pulse").warning("health_dashboard seed failed: %s", e)
