"""PRD dashboards: serve from 30-minute snapshot tables instead of live views (2026-11-25, user approved).

Why: PULSE.V_WM_RDC_PRD_HU_ART_OD4 and PULSE.V_WM_HUB_PRD_HU_ART_DASH3 join BRONZE.VEKP on ltrim(EXIDV,'0'),
so every dashboard click scanned ~24-26 GB (14-16 s on X-Small, ~160 clicks/day).
What: <view>_LIVE keeps the original logic; PULSE.<snap> holds its output; <view> = select * from <snap>.
A serverless task rebuilds the snapshots at :05 and :35, 05:00-23:59 IST plus 00:05 (aging rolls at midnight).
Undo: run prd-snap/backup_<view>_20261125.sql as DATA_PLATFORM_ADMIN, then suspend PULSE.TSK_PRD_SNAP_REFRESH.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sfconn

HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = [("V_WM_RDC_PRD_HU_ART_OD4", "WM_RDC_PRD_OD4_SNAP"), ("V_WM_HUB_PRD_HU_ART_DASH3", "WM_HUB_PRD_DASH3_SNAP")]

conn = sfconn.connect(warehouse="WH_SAP_ADMIN", database="V2RETAIL")
cur = conn.cursor()


def run(sql, show=True):
    cur.execute(sql)
    if show:
        print("ok:", " ".join(sql.split())[:110])
    return cur.fetchall() if cur.description else None


run("use role DATA_PLATFORM_ADMIN")
run("use secondary roles none")
run("use schema V2RETAIL.PULSE")
run("use warehouse WH_SAP_ADMIN")

for view, snap in VIEWS:
    ddl = open(os.path.join(HERE, "backup_%s_20261125.sql" % view), encoding="utf-8").read()
    head = "create or replace view %s(" % view
    assert ddl.startswith(head), ddl[:80]
    live = ddl.replace(head, "create or replace view V2RETAIL.PULSE.%s_LIVE(" % view, 1)
    run(live)
    run("create or replace table V2RETAIL.PULSE.%s as select * from V2RETAIL.PULSE.%s_LIVE" % (snap, view))
    a = run("select count(*), to_varchar(hash_agg(*)) from V2RETAIL.PULSE.%s" % snap, False)[0]
    b = run("select count(*), to_varchar(hash_agg(*)) from V2RETAIL.PULSE.%s_LIVE" % view, False)[0]
    print("   snapshot rows=%s hash=%s | live rows=%s hash=%s" % (a[0], a[1], b[0], b[1]))
    if a[0] != b[0]:
        raise SystemExit("row count differs for %s; stopping before the view is switched" % view)
    run("create or replace view V2RETAIL.PULSE.%s copy grants comment = 'PRD dashboard served from snapshot "
        "PULSE.%s (rebuilt every 30 min by PULSE.TSK_PRD_SNAP_REFRESH; logic in PULSE.%s_LIVE). 25-Nov-2026: was a "
        "live view scanning ~24 GB (BRONZE.VEKP ltrim join) per click.' as select * from V2RETAIL.PULSE.%s"
        % (view, snap, view, snap))

run("""create or replace procedure V2RETAIL.PULSE.SP_PRD_SNAP_REFRESH()
returns varchar language sql execute as owner as
$$
begin
  create or replace table V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP__NEW as select * from V2RETAIL.PULSE.V_WM_RDC_PRD_HU_ART_OD4_LIVE;
  alter table V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP swap with V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP__NEW;
  drop table V2RETAIL.PULSE.WM_RDC_PRD_OD4_SNAP__NEW;
  create or replace table V2RETAIL.PULSE.WM_HUB_PRD_DASH3_SNAP__NEW as select * from V2RETAIL.PULSE.V_WM_HUB_PRD_HU_ART_DASH3_LIVE;
  alter table V2RETAIL.PULSE.WM_HUB_PRD_DASH3_SNAP swap with V2RETAIL.PULSE.WM_HUB_PRD_DASH3_SNAP__NEW;
  drop table V2RETAIL.PULSE.WM_HUB_PRD_DASH3_SNAP__NEW;
  return 'PRD snapshots rebuilt';
end;
$$""")
run("grant usage on procedure V2RETAIL.PULSE.SP_PRD_SNAP_REFRESH() to role ACCOUNTADMIN")

run("use role ACCOUNTADMIN")
run("""create or replace task V2RETAIL.PULSE.TSK_PRD_SNAP_REFRESH
  user_task_managed_initial_warehouse_size = 'XSMALL'
  schedule = 'USING CRON 5,35 0,5-23 * * * Asia/Kolkata'
  comment = 'Rebuild PRD dashboard snapshots (RDC OD4, HUB DASH3) every 30 min; see snowflake-ops/prd-snap/build.py'
as call V2RETAIL.PULSE.SP_PRD_SNAP_REFRESH()""")
run("alter task V2RETAIL.PULSE.TSK_PRD_SNAP_REFRESH resume")
print(run("call V2RETAIL.PULSE.SP_PRD_SNAP_REFRESH()", False))

for view, _ in VIEWS:
    cur.execute("select * from V2RETAIL.PULSE.%s limit 1000" % view)
    cur.fetchall()
    q = run("select total_elapsed_time, bytes_scanned from table(information_schema.query_history_by_session())"
            " where query_id = '%s'" % cur.sfqid, False)
    print("dashboard view %s now: %s" % (view, q))
    g = run("show grants on view V2RETAIL.PULSE.%s" % view, False)
    print("   grants:", [(r[1], r[5]) for r in g])
conn.close()
