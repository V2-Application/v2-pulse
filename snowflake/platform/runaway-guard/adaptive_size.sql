-- Adaptive warehouse size (30-Nov-2026, user approved: "keep adaptive warehouse setting, reports should be fast, cost
-- managed by making it sleep"). A warehouse may be made bigger at any time (by a person or an app). Every 5 minutes,
-- any warehouse above its NORMAL size is set back to it once nothing heavy (a query running > 60 s) has run on it for
-- IDLE_MINUTES. Running queries are never touched. Only ever shrinks: AKS_WH_L's night X-Small switch is unaffected.
-- 28-Nov example: SHARED_XS_WH was set to LARGE 10:15-17:18 for ~1 h of heavy work; this returns it ~10 min after.
-- Change:  update V2RETAIL.WH_GUARD.SIZE_POLICY set BASE_SIZE = 'SMALL', IDLE_MINUTES = 20 where WAREHOUSE_NAME = '...';
-- Off:     alter task V2RETAIL.WH_GUARD.TSK_ADAPTIVE_SIZE suspend;
use role ACCOUNTADMIN;

create table if not exists V2RETAIL.WH_GUARD.SIZE_POLICY (
  WAREHOUSE_NAME varchar, BASE_SIZE varchar, IDLE_MINUTES number default 10, ENABLED boolean default true, NOTE varchar);
merge into V2RETAIL.WH_GUARD.SIZE_POLICY t using (select column1 w, column2 s, column3 n from values
    ('SHARED_XS_WH',  'XSMALL', 'V2Pulse'),
    ('AKS_WH_XS',     'XSMALL', 'DFS reads, AKS screens'),
    ('V2_WH',         'XSMALL', 'SAP .NET sync, MCP, mPOS'),
    ('COMPUTE_WH',    'XSMALL', 'ad-hoc users, SRM, tasks'),
    ('AKS_WH_L',      'SMALL',  'DFS app, AKS planning; X-Small 22:00-05:00 by TSK_AKS_L_NIGHT'),
    ('WH_SAP_LOAD',   'XSMALL', 'SAP sync, Retail Hub, loaders'),
    ('CRM_INGEST_WH', 'XSMALL', 'CRM ingest'),
    ('WH_SAP_ADMIN',  'XSMALL', 'monitoring'),
    ('PULSE_WH',      'XSMALL', 'unused')) s
on t.WAREHOUSE_NAME = s.w
when matched then update set BASE_SIZE = s.s, NOTE = s.n
when not matched then insert (WAREHOUSE_NAME, BASE_SIZE, IDLE_MINUTES, ENABLED, NOTE) values (s.w, s.s, 10, true, s.n);

create table if not exists V2RETAIL.WH_GUARD.SIZE_LOG (
  AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz,
  WAREHOUSE_NAME varchar, FOUND_SIZE varchar, SET_SIZE varchar, CHANGED_BY varchar, CHANGED_AT timestamp_ntz,
  CHANGE_SQL varchar, RESULT varchar);

create or replace procedure V2RETAIL.WH_GUARD.SP_ADAPTIVE_SIZE(DRY_RUN BOOLEAN)
  returns varchar language python runtime_version = '3.11' packages = ('snowflake-snowpark-python')
  handler = 'run' execute as caller
as $$
RANK = {"X-SMALL": 1, "XSMALL": 1, "SMALL": 2, "MEDIUM": 3, "LARGE": 4, "X-LARGE": 5, "XLARGE": 5, "2X-LARGE": 6,
        "XXLARGE": 6, "X2LARGE": 6, "3X-LARGE": 7, "XXXLARGE": 7, "X3LARGE": 7, "4X-LARGE": 8, "X4LARGE": 8,
        "5X-LARGE": 9, "X5LARGE": 9, "6X-LARGE": 10, "X6LARGE": 10}
LEADS = ["nikhil.chhokra@v2kart.com", "akash@v2kart.com", "shubham.kushvanshi@v2kart.com"]

def esc(s):
    return (s or "").replace("'", "''")

def run(session, dry_run):
    pol = {r["WAREHOUSE_NAME"]: r for r in session.sql(
        "select WAREHOUSE_NAME, BASE_SIZE, IDLE_MINUTES from V2RETAIL.WH_GUARD.SIZE_POLICY where ENABLED").collect()}
    session.sql("show warehouses").collect()
    whs = session.sql('select "name", "size" from table(result_scan(last_query_id()))').collect()
    done, waiting = [], []
    for w in whs:
        name, size = w[0], (w[1] or "").upper()
        p = pol.get(name)
        if not p or RANK.get(size, 0) <= RANK.get(p["BASE_SIZE"].upper(), 99):
            continue
        idle = int(p["IDLE_MINUTES"] or 10)
        busy = session.sql("""select count(*) from table(V2RETAIL.information_schema.query_history_by_warehouse(
                                  warehouse_name => '%s', end_time_range_start => dateadd('minute', -%d, current_timestamp()),
                                  result_limit => 10000))
                              where (execution_status = 'RUNNING' and start_time < dateadd('second', -60, current_timestamp()))
                                 or (execution_status <> 'RUNNING' and execution_time > 60000
                                     and end_time > dateadd('minute', -%d, current_timestamp()))""" % (name, idle + 5, idle)).collect()[0][0]
        if busy:
            waiting.append(name)
            continue
        who = session.sql("""select user_name, convert_timezone('Asia/Kolkata', start_time)::timestamp_ntz, left(query_text, 300)
                               from table(V2RETAIL.information_schema.query_history(
                                    end_time_range_start => dateadd('hour', -12, current_timestamp()), result_limit => 10000))
                              where query_text ilike 'alter warehouse%%%s%%size%%' and execution_status = 'SUCCESS'
                                and query_text not ilike '%%%s''%%'
                              order by start_time desc limit 1""" % (name, p["BASE_SIZE"])).collect()
        by, at, txt = (who[0][0], who[0][1], who[0][2]) if who else (None, None, None)
        result = "DRY_RUN"
        if not dry_run:
            try:
                session.sql("alter warehouse %s set warehouse_size = '%s'" % (name, p["BASE_SIZE"])).collect()
                result = "returned to normal size"
            except Exception as e:
                result = "FAILED: " + str(e)[:200]
        session.sql("""insert into V2RETAIL.WH_GUARD.SIZE_LOG (WAREHOUSE_NAME, FOUND_SIZE, SET_SIZE, CHANGED_BY, CHANGED_AT,
                         CHANGE_SQL, RESULT) select '%s', '%s', '%s', %s, %s, '%s', '%s'"""
                    % (name, size, p["BASE_SIZE"], ("'%s'" % esc(by)) if by else "null",
                       ("'%s'::timestamp_ntz" % at) if at else "null", esc(txt), esc(result))).collect()
        done.append((name, size, p["BASE_SIZE"], by, at, result))
    if done and not dry_run:
        ok = {e.strip().lower() for e in (next((r[2] for r in session.sql("describe integration COST_BUDGET_ALERT").collect()
                                                if r[0] == "ALLOWED_RECIPIENTS"), "") or "").strip("[]").replace("'", "").split(",") if e.strip()}
        to = [e for e in LEADS if e.lower() in ok]
        if to:
            lines = "\n".join("  %s: was %s, back to %s (made bigger by %s at %s) - %s" % (n, s, b, u or "unknown", a or "?", r)
                              for n, s, b, u, a, r in done)
            session.call("SYSTEM$SEND_EMAIL", "COST_BUDGET_ALERT", ",".join(to),
                         "Snowflake: %d warehouse(s) returned to normal size" % len(done),
                         "These warehouses had been made bigger and had no heavy query for 10 minutes, so they were "
                         "returned to their normal size:\n\n" + lines + "\n\nNormal sizes: V2RETAIL.WH_GUARD.SIZE_POLICY. "
                         "History: V2RETAIL.WH_GUARD.SIZE_LOG.")
    return "returned: %s | still busy, kept big: %s" % ([d[:3] for d in done], waiting)
$$;

create or replace task V2RETAIL.WH_GUARD.TSK_ADAPTIVE_SIZE
  user_task_managed_initial_warehouse_size = 'XSMALL'
  schedule = '5 minute'
  comment = 'Adaptive size: a warehouse made bigger goes back to WH_GUARD.SIZE_POLICY.BASE_SIZE after IDLE_MINUTES without a heavy (>60 s) query'
as call V2RETAIL.WH_GUARD.SP_ADAPTIVE_SIZE(FALSE);
alter task V2RETAIL.WH_GUARD.TSK_ADAPTIVE_SIZE resume;

-- Query acceleration: extra serverless compute only for the odd huge scan, billed only for that query; capped at 4x.
alter warehouse SHARED_XS_WH set enable_query_acceleration = true query_acceleration_max_scale_factor = 4;
alter warehouse AKS_WH_L     set enable_query_acceleration = true query_acceleration_max_scale_factor = 4;
