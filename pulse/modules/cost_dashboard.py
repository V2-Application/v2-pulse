"""Snowflake cost: daily credits per warehouse and per user, so a saving in one place that is quietly eaten by
growth elsewhere shows up in the weekly review (it happened twice in Aug-2026).

One row per IST day x warehouse x user: each user's query credits (SNOWFLAKE.ACCOUNT_USAGE query attribution)
plus one "(idle)" row per warehouse and day for billed compute no query used (60-second resume minimums,
auto-suspend tails). The rows add up to the billed warehouse credits. Built daily 07:20 IST by
PULSE.TASK_COST_DAILY -> PULSE.SP_COST_DAILY into PULSE.COST_DAILY_WH / COST_DAILY_USER (PULSE_SVC cannot read
ACCOUNT_USAGE itself); the SQL is in Projects\\cost-summary\\01_cost_tables_task.sql. -> PULSE.V_BI_COST."""
import json

from .bi_catalog import D, M, V

CATEGORY = "Platform"
AUDIENCE = ["PLATFORM", "EXEC", "PORTAL_ADMIN", "IT_ADMIN"]
VIEW = "V_BI_COST"
IDLE_USER = "(idle: awake, no query)"

SQL = """select u.D, u.WAREHOUSE, u.USER_NAME, 'Query work' KIND, u.ATTRIBUTED CREDITS, u.ATTRIBUTED WORK_CREDITS,
       0 IDLE_CREDITS, u.QUERIES, 0 RESUMES
  from V2RETAIL.PULSE.COST_DAILY_USER u where u.D >= dateadd(day, -120, current_date())
union all
select w.D, w.WAREHOUSE, '""" + IDLE_USER + """', 'Idle', w.IDLE, 0, w.IDLE, 0, w.RESUMES
  from V2RETAIL.PULSE.COST_DAILY_WH w where w.D >= dateadd(day, -120, current_date())"""

DIMS = [
    D("day", "Day", "D", "date", "Time"), D("week", "Week", "D", "date", "Time", "week"),
    D("month", "Month", "D", "date", "Time", "month"),
    D("warehouse", "Warehouse", "WAREHOUSE", group="Where"), D("user", "User / service", "USER_NAME", group="Who"),
    D("kind", "Query work or idle", "KIND", group="Who"),
]
MEASURES = [
    M("credits", "Credits", "CREDITS", fmt="num", time_agg="sum"),
    M("work", "Credits used by queries", "WORK_CREDITS", time_agg="sum"),
    M("idle", "Idle credits (awake, no query)", "IDLE_CREDITS", time_agg="sum"),
    M("idle_share", "Idle share of credits", agg="ratio", num="idle", den="credits", fmt="pct"),
    M("queries", "Queries", "QUERIES", time_agg="sum"),
    M("resumes", "Warehouse wake-ups", "RESUMES", time_agg="sum"),
    M("users", "Users / services", "USER_NAME", agg="count_distinct"),
    M("days", "Days", "D", agg="count_distinct"),
]


def _k(id_, title, m, x, y, w=3):
    return V(id_, "kpi", title, x, y, w, 2, measures=[m])


def _tbl(id_, title, x, y, w, h, dims, measures, by, dir_="desc", limit=500):
    return V(id_, "table", title, x, y, w, h, dims=dims, measures=measures, sort={"by": by, "dir": dir_}, limit=limit)


PAGES = [
    {"id": "p1", "name": "Overview", "slicers": [{"dim": "month"}, {"dim": "warehouse"}],
     "visuals": [
         _k("k1", "Credits", "credits", 0, 0), _k("k2", "Days", "days", 3, 0),
         _k("k3", "Idle share of credits", "idle_share", 6, 0), _k("k4", "Warehouse wake-ups", "resumes", 9, 0),
         V("c1", "column", "Credits per day: used by queries vs idle", 0, 2, 8, 8, dims=["day"], measures=["work", "idle"],
           sort={"by": "day", "dir": "asc"}, limit=130),   # every day the view keeps (120)
         V("c2", "donut", "Query work vs idle", 8, 2, 4, 8, dims=["kind"], measures=["credits"],
           sort={"by": "credits", "dir": "desc"}, limit=5),
         V("c3", "bar", "Credits by warehouse", 0, 10, 6, 8, dims=["warehouse"], measures=["credits"],
           sort={"by": "credits", "dir": "desc"}, limit=15),
         V("c4", "bar", "Top users and services (idle shown as its own line)", 6, 10, 6, 8, dims=["user"],
           measures=["credits"], sort={"by": "credits", "dir": "desc"}, limit=15),
     ]},
    {"id": "p2", "name": "Week over week", "slicers": [{"dim": "warehouse"}, {"dim": "kind"}],
     "visuals": [
         V("m1", "matrix", "Credits per warehouse per week", 0, 0, 12, 8, dims=["warehouse", "week"],
           measures=["credits"], sort={"by": "warehouse", "dir": "asc"}, limit=500),
         V("m2", "matrix", "Credits per user / service per week", 0, 8, 12, 12, dims=["user", "week"],
           measures=["credits"], sort={"by": "user", "dir": "asc"}, limit=2000),
         V("c1", "line", "Weekly credits by warehouse", 0, 20, 12, 8, dims=["week"], measures=["credits"],
           sort={"by": "week", "dir": "asc"}, limit=60),
     ]},
    {"id": "p3", "name": "Who uses it", "slicers": [{"dim": "month"}, {"dim": "warehouse"}, {"dim": "user"}],
     "visuals": [
         _tbl("t1", "Users and services, biggest first (credits, queries)", 0, 0, 12, 12, ["user", "warehouse"],
              ["credits", "queries", "days"], "credits", limit=1000),
         V("c1", "column", "Credits per day for the users picked above", 0, 12, 12, 8, dims=["day"], measures=["credits"],
           sort={"by": "day", "dir": "asc"}, limit=200),
     ]},
    {"id": "p4", "name": "Idle and wake-ups", "slicers": [{"dim": "month"}, {"dim": "warehouse"}],
     "visuals": [
         _tbl("t1", "Per warehouse: idle credits, idle share and wake-ups (each wake bills at least 60 s)",
              0, 0, 12, 8, ["warehouse"], ["credits", "work", "idle", "idle_share", "resumes"], "idle", limit=50),
         V("m1", "matrix", "Idle credits per warehouse per day", 0, 8, 12, 10, dims=["warehouse", "day"],
           measures=["idle"], sort={"by": "warehouse", "dir": "asc"}, limit=2000),
     ]},
]

DATASETS = [dict(code="snowflake_cost", name="Snowflake cost", view=VIEW, sql=SQL, snapshot_dim=None, scope=None, cache=3600,
                 audience=AUDIENCE, dimensions=DIMS, measures=MEASURES,
                 description="Daily Snowflake credits per warehouse and per user or service (IST days), with idle compute "
                             "(warehouse awake, no query) as its own line. Rows add up to the billed warehouse credits.",
                 refresh="Daily 07:20 IST (PULSE.TASK_COST_DAILY); the last 4 days are re-stated because Snowflake's usage "
                         "history lags up to ~3 hours.")]
REPORTS = [dict(name="Snowflake cost", category=CATEGORY, dataset="snowflake_cost", audience=AUDIENCE,
                description="Where the Snowflake credits go: per warehouse, per user or service, per week, and how much is idle "
                            "(a warehouse kept awake by frequent small queries - each wake bills at least 60 seconds). Use the "
                            "week-over-week page in the weekly review: a saving in one place is often eaten by growth elsewhere.",
                definition={"version": 1, "filters": [], "pages": PAGES})]


def snowflake_sql():
    return "\n".join(["-- V2Pulse: dataset view behind 'Snowflake cost'. Generated from pulse/modules/cost_dashboard.py.",
                      "create or replace view V2RETAIL.PULSE.%s\n  comment = 'V2Pulse dataset snowflake_cost: daily credits per"
                      " warehouse and user, idle as its own row'\nas %s;" % (VIEW, SQL),
                      "grant select on view V2RETAIL.PULSE.%s to role PULSE_SVC_ROLE;" % VIEW, ""])


def seed(cur, rid):
    """Keep the dataset and dashboard in step with this module on every deploy (hero_catalog.seed only inserts
    missing rows, so a corrected definition would otherwise never reach the server)."""
    d, r = DATASETS[0], REPORTS[0]
    cur.execute("update bi.dataset set name = %s, description = %s, dimensions = %s, measures = %s, refresh_note = %s,"
                " audience_roles = %s, updated_at = now() where code = %s",
                (d["name"], d["description"], json.dumps(d["dimensions"]), json.dumps(d["measures"]), d["refresh"],
                 d["audience"], d["code"]))
    cur.execute("update bi.report set name = %s, description = %s, definition = %s, audience_roles = %s, updated_at = now()"
                " where id = %s", (r["name"], r["description"], json.dumps(r["definition"]), r["audience"], rid(r)))
