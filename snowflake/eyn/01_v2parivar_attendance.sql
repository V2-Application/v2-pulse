-- =====================================================================================
-- EMP WISE YES/NO (V2Pulse /emp-wise-yn) - YD STATUS from the retail app attendance
-- Applied in Snowflake on 11-Dec-2026 (shared by local, dev and live - takes effect at once).
--
-- Problem: GOLD.TASK_V2PULSE_EYN builds the report at 06:30 IST, but BRONZE.HRMS_ATTENDANCE
--          only loads at ~07:00 IST, so yesterday's attendance was stale and many people
--          showed ABSENT in YD STATUS (e.g. V12578 ABSENT, actually Present).
-- Fix:     copy the retail app table public.v2parivar_store_attendance (Supabase; filled from
--          HRMS at ~01:00 IST) into Snowflake at 02:30 IST, and use it ONLY for days HRMS has
--          not loaded yet (in practice: yesterday at the 06:30 build). Older days stay on HRMS,
--          which carries later corrections (the retail table is a one-time 01:00 snapshot -
--          e.g. 5-Dec has 16,818 "Weekly Off", 3-Dec has 7,928 "MIS").
--          The checklist TODAY STATUS answer still has priority, as before.
-- =====================================================================================

-- 1. Target table --------------------------------------------------------------------
create table if not exists V2RETAIL.BRONZE.V2PARIVAR_STORE_ATTENDANCE (
  ST_CODE varchar, E_CODE varchar, ATTENDANCE_DATE date, EMPLOYEE_ID number, EMPLOYEE_NAME varchar,
  DESIGNATION_NAME varchar, DEPARTMENT_NAME varchar, LOCATION_NAME varchar, SHIFT_NAME varchar,
  SHIFT_START_TIME varchar, SHIFT_END_TIME varchar, IS_HOLIDAY number, HOLIDAY_NAME varchar,
  PUNCH_IN varchar, PUNCH_OUT varchar, VALID_PUNCH_COUNT number, IS_REGULARIZE boolean, IS_ON_LEAVE number,
  TOTAL_WORKING_MINUTES varchar, LATE_MINUTES number, EARLY_MINUTES number, STATUS varchar,
  PUNCH_SOURCE varchar, SYNCED_AT timestamp_tz, _LOADED_AT timestamp_ntz
) comment = 'Copy of the retail app (Supabase) table public.v2parivar_store_attendance - store employee attendance per day. The retail app fills it from HRMS daily at ~01:00 IST; KARMA_FEED.SP_V2PARIVAR_ATT_SYNC copies it here at 02:30 IST (TASK_V2PARIVAR_ATT_SYNC). Read by PULSE.V_EYN_ATTENDANCE (Emp Wise Yes/No YD STATUS). _LOADED_AT is IST. 11-Dec-2026.';

-- 2. Copy procedure (same Supabase connection as KARMA_FEED.SP_KARMA_INCR_SYNC) -------
create or replace procedure V2RETAIL.KARMA_FEED.SP_V2PARIVAR_ATT_SYNC(FROM_DATE date, TO_DATE date)
returns varchar
language python
runtime_version = '3.11'
packages = ('snowflake-snowpark-python', 'pg8000')
handler = 'run'
external_access_integrations = (EAI_SUPABASE_KARMA)
secrets = ('sb' = V2RETAIL.KARMA_FEED.SB_KARMA_SYNC)
comment = 'Copies the retail app (Supabase) table public.v2parivar_store_attendance into BRONZE.V2PARIVAR_STORE_ATTENDANCE for FROM_DATE..TO_DATE (null = auto: from the earlier of the 1st of the month of T-2 and T-9 IST, to today IST), day by day, replacing those dates. Same Supabase connection as SP_KARMA_INCR_SYNC. Logs to BRONZE.SYNC_LOG (TRIGGERED_BY sf-task, IST). 11-Dec-2026.'
execute as owner
as $$
import datetime, time, uuid
import _snowflake, pg8000.native

HOST, PORT, DB = 'aws-1-ap-south-1.pooler.supabase.com', 5432, 'postgres'
TARGET = 'V2RETAIL.BRONZE.V2PARIVAR_STORE_ATTENDANCE'
STG = 'V2RETAIL.KARMA_FEED.STG_V2PARIVAR_ATT'
SRC_COLS = ['st_code', 'e_code', 'attendance_date', 'employee_id', 'employee_name', 'designation_name', 'department_name', 'location_name',
            'shift_name', 'shift_start_time', 'shift_end_time', 'is_holiday', 'holiday_name', 'punch_in', 'punch_out', 'valid_punch_count',
            'is_regularize', 'is_on_leave', 'total_working_minutes', 'late_minutes', 'early_minutes', 'status', 'punch_source', 'synced_at']
AS_TEXT = {'shift_start_time', 'shift_end_time', 'punch_in', 'punch_out', 'total_working_minutes'}


def run(session, from_date, to_date):
    t0 = time.time()
    run_id = str(uuid.uuid4())
    today = session.sql("select convert_timezone('Asia/Kolkata', current_timestamp())::date D").collect()[0]['D']
    if to_date is None:
        to_date = today
    if from_date is None:
        t2 = today - datetime.timedelta(days=2)
        from_date = min(t2.replace(day=1), today - datetime.timedelta(days=9))
    started = session.sql("select convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz T").collect()[0]['T']
    cred = _snowflake.get_username_password('sb')
    con = pg8000.native.Connection(user=cred.username, password=cred.password, host=HOST, port=PORT, database=DB, ssl_context=True, timeout=600)
    con.run("SET statement_timeout = 600000")
    total, days, err = 0, 0, None
    try:
        schema = session.table(TARGET).schema
        session.sql("create or replace transient table %s like %s" % (STG, TARGET)).collect()
        sel = ', '.join(('%s::text' % c) if c in AS_TEXT else c for c in SRC_COLS)
        d = from_date
        while d <= to_date:
            rows = con.run("select %s from public.v2parivar_store_attendance where attendance_date = :d" % sel, d=d)
            if rows:
                data = [list(r) + [None] for r in rows]
                df = session.create_dataframe(data, schema=schema)
                df.write.save_as_table(STG, mode='append')
            total += len(rows)
            days += 1
            d += datetime.timedelta(days=1)
        session.sql("begin").collect()
        session.sql("delete from %s where ATTENDANCE_DATE between '%s' and '%s'" % (TARGET, from_date, to_date)).collect()
        session.sql("insert into %s select * exclude (_LOADED_AT), convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz from %s" % (TARGET, STG)).collect()
        session.sql("commit").collect()
        session.sql("drop table if exists %s" % STG).collect()
    except Exception as e:
        err = str(e)[:1500]
        try:
            session.sql("rollback").collect()
        except Exception:
            pass
    finally:
        con.close()
    status = 'FAILED' if err else 'SUCCESS'
    session.sql("insert into V2RETAIL.BRONZE.SYNC_LOG (TRIGGERED_BY, TABLE_NAME, MODE, STATUS, STARTED_AT, ENDED_AT, DURATION_S, ROWS_PULLED, ROWS_INSERTED, ERROR, RUN_ID) "
                "select 'sf-task', 'V2PARIVAR_STORE_ATTENDANCE', 'replace-days', ?, ?, convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz, ?, ?, ?, ?, ?",
                params=[status, started, round(time.time() - t0, 1), total, 0 if err else total, err, run_id]).collect()
    if err:
        raise Exception('V2PARIVAR attendance sync failed: ' + err)
    return '%s..%s: %d days, %d rows copied in %.1f min' % (from_date, to_date, days, total, (time.time() - t0) / 60)
$$;

-- One-off backfill run on 11-Dec-2026: 785,170 rows, 1-Oct..10-Dec, same count as Supabase.
-- call V2RETAIL.KARMA_FEED.SP_V2PARIVAR_ATT_SYNC('2026-10-01'::date, '2026-12-11'::date);

-- 3. Daily task, 02:30 IST (before the 06:30 / 12:30 EYN builds) -------------------------
create or replace task V2RETAIL.KARMA_FEED.TASK_V2PARIVAR_ATT_SYNC
  warehouse = WH_SAP_LOAD
  schedule = 'USING CRON 30 2 * * * Asia/Kolkata'
  comment = 'Daily 02:30 IST: copy the retail app table v2parivar_store_attendance (filled from HRMS at ~01:00 IST) into BRONZE.V2PARIVAR_STORE_ATTENDANCE for the 1st of the month (of T-2) / T-9 to today, before the 06:30 EMP WISE YN build (YD STATUS). 11-Dec-2026.'
  as call V2RETAIL.KARMA_FEED.SP_V2PARIVAR_ATT_SYNC(null, null);
alter task V2RETAIL.KARMA_FEED.TASK_V2PARIVAR_ATT_SYNC resume;

-- 4. Attendance view read by the EYN build -------------------------------------------------
--    Retail table for any day HRMS has not loaded after that day ended (last successful
--    HRMS_ATTENDANCE load ended before 04:00 IST next day); HRMS for everything else.
create or replace view V2RETAIL.PULSE.V_EYN_ATTENDANCE
comment = 'Attendance for EMP WISE YN (YD STATUS), in the HRMS_ATTENDANCE column names the EYN build reads ("ECode", "AttendanceDate", "Status") + SRC. 11-Dec-2026 (user: retail table for yesterday only): a day HRMS has not loaded complete yet (last successful BRONZE.HRMS_ATTENDANCE load ended before 04:00 IST on the next day - in practice yesterday at the 06:30 build, as HRMS loads ~07:00) comes from the retail app table v2parivar_store_attendance (BRONZE.V2PARIVAR_STORE_ATTENDANCE, copied 02:30 IST); every other day, and anyone the retail table lacks, from BRONZE.HRMS_ATTENDANCE (which carries later corrections).'
as
with hl as (
  select convert_timezone('UTC', 'Asia/Kolkata', max(ENDED_AT)::timestamp_ntz) E
  from V2RETAIL.BRONZE.SYNC_LOG where TABLE_NAME = 'HRMS_ATTENDANCE' and STATUS = 'SUCCESS'   -- ENDED_AT is UTC wall clock
), rd as (   -- days to take from the retail table: HRMS not yet loaded after that day ended
  select distinct ATTENDANCE_DATE D from V2RETAIL.BRONZE.V2PARIVAR_STORE_ATTENDANCE, hl
  where hl.E is null or hl.E < dateadd(hour, 28, ATTENDANCE_DATE::timestamp_ntz)
), r as (
  select upper(trim(a.E_CODE)) EC, a.ATTENDANCE_DATE D, a.STATUS S
  from V2RETAIL.BRONZE.V2PARIVAR_STORE_ATTENDANCE a join rd on rd.D = a.ATTENDANCE_DATE
  where nullif(trim(a.E_CODE), '') is not null
)
select EC "ECode", D "AttendanceDate", S "Status", 'V2PARIVAR' SRC from r
union all
select upper(trim(h."ECode")), h."AttendanceDate"::date, h."Status", 'HRMS'
from V2RETAIL.BRONZE.HRMS_ATTENDANCE h
where h."AttendanceDate"::date >= '2026-07-01'
  and not exists (select 1 from r where r.EC = upper(trim(h."ECode")) and r.D = h."AttendanceDate"::date);
grant ownership on view V2RETAIL.PULSE.V_EYN_ATTENDANCE to role DATA_PLATFORM_ADMIN copy current grants;

-- 5. Point the EYN build at the view ---------------------------------------------------------
--    SP_V2PULSE_EYN_REFRESH (generated by build_eyn_sql.py, not in this repo) read
--    V2RETAIL.BRONZE.HRMS_ATTENDANCE exactly once (step EYN_TMP_ATT). Backup kept as
--    PULSE.SP_V2PULSE_EYN_REFRESH_BAK_20261211. NOTE: if build_eyn_sql.py regenerates the
--    procedure, make it read V2RETAIL.PULSE.V_EYN_ATTENDANCE there too.
execute immediate $$
declare s varchar;
begin
  s := (select replace(replace(get_ddl('procedure', 'V2RETAIL.PULSE.SP_V2PULSE_EYN_REFRESH(DATE, BOOLEAN)'),
                       'PROCEDURE "SP_V2PULSE_EYN_REFRESH"(', 'PROCEDURE V2RETAIL.PULSE.SP_V2PULSE_EYN_REFRESH('),
                       'V2RETAIL.BRONZE.HRMS_ATTENDANCE', 'V2RETAIL.PULSE.V_EYN_ATTENDANCE'));
  if (regexp_count(s, 'V_EYN_ATTENDANCE') <> 1 or regexp_count(s, 'HRMS_ATTENDANCE') <> 0) then
    return 'abort: unexpected DDL';
  end if;
  execute immediate :s;
  grant ownership on procedure V2RETAIL.PULSE.SP_V2PULSE_EYN_REFRESH(DATE, BOOLEAN) to role DATA_PLATFORM_ADMIN copy current grants;
  return 'switched';
end;
$$;

-- =====================================================================================
-- ROLLBACK (back to HRMS only)
-- =====================================================================================
-- execute immediate $$
-- declare s varchar;
-- begin
--   s := (select replace(get_ddl('procedure', 'V2RETAIL.PULSE.SP_V2PULSE_EYN_REFRESH_BAK_20261211(DATE, BOOLEAN)'),
--                        'PROCEDURE "SP_V2PULSE_EYN_REFRESH_BAK_20261211"(', 'PROCEDURE V2RETAIL.PULSE.SP_V2PULSE_EYN_REFRESH('));
--   execute immediate :s;
--   grant ownership on procedure V2RETAIL.PULSE.SP_V2PULSE_EYN_REFRESH(DATE, BOOLEAN) to role DATA_PLATFORM_ADMIN copy current grants;
--   return 'rolled back';
-- end;
-- $$;
-- alter task V2RETAIL.KARMA_FEED.TASK_V2PARIVAR_ATT_SYNC suspend;
-- call V2RETAIL.PULSE.SP_V2PULSE_EYN_RUN();
