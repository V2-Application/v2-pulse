"""Serve heavy V2Pulse dashboard views from 30-minute snapshot tables (2026-11-26, user asked to optimise Pulse).

Same pattern as the PRD fix (build.py, 25-Nov), generalised:
  <view>_LIVE        the original logic, same owner as before
  PULSE.<snap>       TRANSIENT table, retention 0 (no time-travel / fail-safe copies of each rebuild)
  <view>             = select * from <snap>, copy grants, same owner
  PULSE.SNAP_CONFIG  one row per view (ORD = rebuild order: a view that reads another in the set comes after it)
  PULSE.SNAP_LOG     one row per rebuild (rows, seconds, error)
  PULSE.SP_SNAP_REFRESH_ALL()   rebuilds every enabled row; one failure does not stop the others
  PULSE.TSK_PRD_SNAP_REFRESH    (existing serverless task, :05 and :35, 05:00-23:59 + 00:05 IST) now calls it
Switch-over guard: a view is only repointed when its snapshot row count equals the live view's.
Undo one view: run prd-snap/backup_<view>_20261126.sql as its owner and set ENABLED = FALSE in SNAP_CONFIG.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sfconn

HERE = os.path.dirname(os.path.abspath(__file__))
NEW = [("V_WM_HUB_PRD_HU_ART_OD", "WM_HUB_PRD_OD_SNAP"),
       ("V_WM_HUB_INTRANSIT_HU_ART_DIR", "WM_HUB_INTRANSIT_DIR_SNAP"),
       ("V_WM_GRT_PUTWAY_BI2", "WM_GRT_PUTWAY_BI2_SNAP"),
       ("V_WM_GRT_PUTWAY_BI3", "WM_GRT_PUTWAY_BI3_SNAP"),
       ("V_CO_C_ARTICLE_BI", "CO_C_ARTICLE_BI_SNAP"),
       ("V_WM_GRC_VS_PUTAWAY_LINES", "WM_GRC_VS_PUTAWAY_LINES_SNAP"),
       ("V_BI_RXL_DAILY", "BI_RXL_DAILY_SNAP"),
       ("V_WM_VND_GRT", "WM_VND_GRT_SNAP")]
DONE = [("V_WM_RDC_PRD_HU_ART_OD4", "WM_RDC_PRD_OD4_SNAP"), ("V_WM_HUB_PRD_HU_ART_DASH3", "WM_HUB_PRD_DASH3_SNAP")]
REFRESHER = "DATA_PLATFORM_ADMIN"

conn = sfconn.connect(warehouse="SHARED_XS_WH", database="V2RETAIL")
cur = conn.cursor()


def run(sql, role=None, show=True):
    if role:
        cur.execute("use role %s" % role)
        cur.execute("use secondary roles none")
        try:
            cur.execute("use warehouse SHARED_XS_WH")
        except Exception:  # noqa: BLE001 - creating a view needs no warehouse
            pass
        cur.execute("use schema V2RETAIL.PULSE")
    cur.execute(sql)
    if show:
        print("  ok:", " ".join(sql.split())[:100])
    return cur.fetchall() if cur.description else None


run("use role ACCOUNTADMIN")
run("show views in schema V2RETAIL.PULSE", show=False)
owner = dict(run('select "name", "owner" from table(result_scan(last_query_id()))', show=False))

# 1) shared config / log / proc (owned by the refresher role)
run("""create table if not exists V2RETAIL.PULSE.SNAP_CONFIG (ORD number, VIEW_NAME varchar, SNAP_TABLE varchar,
       ENABLED boolean default true, ADDED_AT timestamp_ntz default current_timestamp())""", REFRESHER)
run("""create table if not exists V2RETAIL.PULSE.SNAP_LOG (AT timestamp_ntz default convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz,
       VIEW_NAME varchar, ROWS_ number, SECONDS number, ERROR varchar)""", REFRESHER)
run("""create or replace procedure V2RETAIL.PULSE.SP_SNAP_REFRESH_ALL()
returns varchar language sql execute as owner as
$$
declare
  c cursor for select VIEW_NAME, SNAP_TABLE from V2RETAIL.PULSE.SNAP_CONFIG where ENABLED order by ORD;
  ok number default 0; bad number default 0; t0 timestamp_ltz; n number;
begin
  for r in c do
    let v varchar := r.VIEW_NAME;
    let s varchar := r.SNAP_TABLE;
    t0 := current_timestamp();
    begin
      execute immediate 'create or replace transient table V2RETAIL.PULSE.' || s ||
        ' data_retention_time_in_days = 0 copy grants as select * from V2RETAIL.PULSE.' || v || '_LIVE';
      let fq varchar := 'V2RETAIL.PULSE.' || s;
      n := (select count(*) from identifier(:fq));
      insert into V2RETAIL.PULSE.SNAP_LOG (VIEW_NAME, ROWS_, SECONDS) values (:v, :n, datediff('second', :t0, current_timestamp()));
      ok := ok + 1;
    exception when other then
      insert into V2RETAIL.PULSE.SNAP_LOG (VIEW_NAME, SECONDS, ERROR) values (:v, datediff('second', :t0, current_timestamp()), left(:sqlerrm, 1000));
      bad := bad + 1;
    end;
  end for;
  return ok || ' snapshots rebuilt, ' || bad || ' failed';
end;
$$""", REFRESHER)
run("grant usage on procedure V2RETAIL.PULSE.SP_SNAP_REFRESH_ALL() to role ACCOUNTADMIN", REFRESHER)

# 2) each new view: backup DDL, <view>_LIVE (same owner), snapshot, check, repoint
switched = []
for view, snap in NEW:
    own = owner[view]
    print("==", view, "owner", own)
    ddl = run("select get_ddl('view', 'V2RETAIL.PULSE.%s')" % view, "ACCOUNTADMIN", show=False)[0][0]
    open(os.path.join(HERE, "backup_%s_20261126.sql" % view), "w", encoding="utf-8").write(ddl)
    m = re.match(r"(?is)\s*create\s+or\s+replace\s+(?:secure\s+)?view\s+([\w.\"]+)", ddl)
    if not m:
        print("  SKIP: cannot parse DDL head:", ddl[:80])
        continue
    live = ddl[:m.start(1)] + "V2RETAIL.PULSE.%s_LIVE" % view + ddl[m.end(1):]
    try:
        run(live, own)
        if own != REFRESHER:
            run("grant select on view V2RETAIL.PULSE.%s_LIVE to role %s" % (view, REFRESHER), own)
        run("create or replace transient table V2RETAIL.PULSE.%s data_retention_time_in_days = 0 as select * from V2RETAIL.PULSE.%s_LIVE"
            % (snap, view), REFRESHER)
        if own != REFRESHER:
            run("grant select on table V2RETAIL.PULSE.%s to role %s" % (snap, own), REFRESHER)
        a = run("select count(*) from V2RETAIL.PULSE.%s" % snap, REFRESHER, show=False)[0][0]
        b = run("select count(*) from V2RETAIL.PULSE.%s_LIVE" % view, REFRESHER, show=False)[0][0]
        print("  rows snapshot=%s live=%s" % (a, b))
        if a != b:
            print("  SKIP switch: row counts differ")
            continue
        run("create or replace view V2RETAIL.PULSE.%s copy grants comment = 'V2Pulse dashboard view served from snapshot PULSE.%s "
            "(rebuilt every 30 min by PULSE.SP_SNAP_REFRESH_ALL / TSK_PRD_SNAP_REFRESH; logic in PULSE.%s_LIVE). 26-Nov-2026: was "
            "a live view read on every click.' as select * from V2RETAIL.PULSE.%s" % (view, snap, view, snap), own)
        switched.append((view, snap))
    except Exception as e:  # noqa: BLE001
        print("  FAILED:", str(e)[:300])

# 3) config rows (order: OD before DASH3, which reads it) and point the task at the shared proc
order = ["V_WM_HUB_PRD_HU_ART_OD", "V_WM_HUB_PRD_HU_ART_DASH3", "V_WM_RDC_PRD_HU_ART_OD4", "V_WM_HUB_INTRANSIT_HU_ART_DIR",
         "V_WM_GRT_PUTWAY_BI2", "V_WM_GRT_PUTWAY_BI3", "V_CO_C_ARTICLE_BI", "V_WM_GRC_VS_PUTAWAY_LINES", "V_BI_RXL_DAILY", "V_WM_VND_GRT"]
rows = [(v, s) for v, s in DONE + switched]
run("delete from V2RETAIL.PULSE.SNAP_CONFIG", REFRESHER)
for v, s in sorted(rows, key=lambda x: order.index(x[0])):
    run("insert into V2RETAIL.PULSE.SNAP_CONFIG (ORD, VIEW_NAME, SNAP_TABLE) values (%d, '%s', '%s')" % (order.index(v) * 10, v, s),
        REFRESHER, show=False)
run("alter task V2RETAIL.PULSE.TSK_PRD_SNAP_REFRESH suspend", "ACCOUNTADMIN")
run("alter task V2RETAIL.PULSE.TSK_PRD_SNAP_REFRESH modify as call V2RETAIL.PULSE.SP_SNAP_REFRESH_ALL()", "ACCOUNTADMIN")
run("alter task V2RETAIL.PULSE.TSK_PRD_SNAP_REFRESH set comment = 'Rebuild V2Pulse dashboard snapshots (PULSE.SNAP_CONFIG) every 30 min; "
    "see snowflake-ops/prd-snap/snap_all.py'", "ACCOUNTADMIN")
run("alter task V2RETAIL.PULSE.TSK_PRD_SNAP_REFRESH resume", "ACCOUNTADMIN")
print("switched:", [v for v, _ in switched])
print("refresh:", run("call V2RETAIL.PULSE.SP_SNAP_REFRESH_ALL()", "ACCOUNTADMIN", show=False))
for r in run("select VIEW_NAME, ROWS_, SECONDS, ERROR from V2RETAIL.PULSE.SNAP_LOG order by AT desc limit 10", REFRESHER, show=False):
    print("  log:", r)
conn.close()
