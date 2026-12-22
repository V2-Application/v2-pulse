-- =====================================================================================
-- STAFF DRESS DETAILS (V2Pulse /ro-card/sdress: STAFF WISE DETAILS + STORE SUMMARY), 22-Dec-2026
-- Shared by local, dev and live: takes effect for every app at once. Run as ACCOUNTADMIN; objects end up owned by DATA_PLATFORM_ADMIN.
--
-- Source: the retail app (Supabase "retail HUB") Staff Dress module, started 18-Dec-2026 - sd_allocations (budget), sd_transactions
-- (receipts + proof photos), sd_designation_groups (SM / ASM / FM / LP = management: blazer; others summer + winter), the active
-- store employees (v2parivar_stores_emp) and the store names (public.stores.name = ST.N).
-- The copy runs the app's OWN report function public.sd_report_lines(stores[]) - the rows of the app's STAFF DRESS DETAILS Excel -
-- so the budgets (2 per staff when none is set), sizes, proof link and last receipt are worked out exactly as the app does.
-- User (22-Dec-2026): every 2 hours. Same Supabase connection as KARMA_FEED.SP_KARMA_INCR_SYNC / SP_V2PARIVAR_ATT_SYNC.
-- =====================================================================================

use role ACCOUNTADMIN;   -- the procedure and task go in KARMA_FEED (DATA_PLATFORM_ADMIN cannot create procedures there); ownership of the table and view is handed over below
use warehouse COMPUTE_WH;

-- 1. Target table: one row per store x employee x size (size blank = nothing received yet) ----------------------------------------
create table if not exists V2RETAIL.BRONZE.SD_REPORT_LINES (
  ROW_NO number, STORE_CODE varchar, STORE_NAME varchar, E_CODE varchar, EMP_NAME varchar, DESG varchar, IS_MGMT boolean, SIZE varchar,
  SUMMER_BGT number, SUMMER_ACT number, WINTER_BGT number, WINTER_ACT number, BLAZER_BGT number, BLAZER_ACT number,
  PROOF_URL varchar, LAST_REC_DATE date, LAST_REC_QTY number, _LOADED_AT timestamp_ntz
) comment = 'Retail app (Supabase) Staff Dress module: public.sd_report_lines() for every store with active employees - the rows of the app''s STAFF DRESS DETAILS Excel (STAFF WISE DETAILS), in its order (ROW_NO). Full copy every 2 hours by KARMA_FEED.SP_STAFF_DRESS_SYNC (TASK_STAFF_DRESS_SYNC). _LOADED_AT is IST. 22-Dec-2026.';

-- 2. Copy procedure --------------------------------------------------------------------------------------------------------------
create or replace procedure V2RETAIL.KARMA_FEED.SP_STAFF_DRESS_SYNC()
returns varchar
language python
runtime_version = '3.11'
packages = ('snowflake-snowpark-python', 'pg8000')
handler = 'run'
external_access_integrations = (EAI_SUPABASE_KARMA)
secrets = ('sb' = V2RETAIL.KARMA_FEED.SB_KARMA_SYNC)
comment = 'Copies the retail app (Supabase) Staff Dress module report lines (public.sd_report_lines for every store with active employees, + store name) into BRONZE.SD_REPORT_LINES, replacing all rows in one transaction. Same Supabase connection as SP_KARMA_INCR_SYNC. Logs to BRONZE.SYNC_LOG. 22-Dec-2026.'
execute as owner
as $$
import time, uuid
import _snowflake, pg8000.native

HOST, PORT, DB = 'aws-1-ap-south-1.pooler.supabase.com', 5432, 'postgres'
TARGET = 'V2RETAIL.BRONZE.SD_REPORT_LINES'
STG = 'V2RETAIL.KARMA_FEED.STG_SD_REPORT_LINES'
SQL = """
with st as (select array_agg(distinct upper(btrim(store_code))) a from public.v2parivar_stores_emp
            where status = 'Active' and coalesce(btrim(store_code), '') <> ''),
r as (select e, n from jsonb_array_elements(public.sd_report_lines((select a from st))) with ordinality x(e, n))
select r.n::int, r.e->>0, s.name, r.e->>1, r.e->>2, r.e->>3, (r.e->>4)::boolean, r.e->>5,
       (r.e->>6)::int, (r.e->>7)::int, (r.e->>8)::int, (r.e->>9)::int, (r.e->>10)::int, (r.e->>11)::int,
       r.e->>12, (r.e->>13)::date, (r.e->>14)::int
from r left join lateral (select max(name) name from public.stores where upper(btrim(code)) = r.e->>0) s on true
order by r.n
"""


def run(session):
    t0 = time.time()
    run_id = str(uuid.uuid4())
    started = session.sql("select convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz T").collect()[0]['T']
    cred = _snowflake.get_username_password('sb')
    con = pg8000.native.Connection(user=cred.username, password=cred.password, host=HOST, port=PORT, database=DB, ssl_context=True, timeout=600)
    con.run("SET statement_timeout = 600000")
    n, err = 0, None
    try:
        rows = con.run(SQL)
        n = len(rows)
        if n == 0:
            raise Exception('the app returned no Staff Dress rows (left the last copy in place)')
        schema = session.table(TARGET).schema
        session.sql("create or replace transient table %s like %s" % (STG, TARGET)).collect()
        for i in range(0, n, 20000):
            session.create_dataframe([list(r) + [None] for r in rows[i:i + 20000]], schema=schema).write.save_as_table(STG, mode='append')
        session.sql("begin").collect()
        session.sql("delete from %s" % TARGET).collect()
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
                "select 'sf-task', 'SD_REPORT_LINES', 'full-replace', ?, ?, convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz, ?, ?, ?, ?, ?",
                params=[status, started, round(time.time() - t0, 1), n, 0 if err else n, err, run_id]).collect()
    if err:
        raise Exception('Staff Dress sync failed: ' + err)
    return '%d Staff Dress rows copied in %.1f s' % (n, time.time() - t0)
$$;

-- 3. Every 2 hours (IST, even hours) ----------------------------------------------------------------------------------------------
create or replace task V2RETAIL.KARMA_FEED.TASK_STAFF_DRESS_SYNC
  warehouse = WH_SAP_LOAD
  schedule = 'USING CRON 0 */2 * * * Asia/Kolkata'
  comment = 'Every 2 hours (IST): copy the retail app Staff Dress module report lines into BRONZE.SD_REPORT_LINES (V2Pulse STAFF DRESS DETAILS). 22-Dec-2026 (user: every 2 hours).'
  as call V2RETAIL.KARMA_FEED.SP_STAFF_DRESS_SYNC();

-- 4. PULSE view read by V2Pulse (PULSE_SVC_ROLE reads the PULSE schema only) ---------------------------------------------------------
create or replace view V2RETAIL.PULSE.V_STAFF_DRESS_LINES
  comment = 'V2Pulse STAFF DRESS DETAILS (/ro-card/sdress): the retail app Staff Dress module report lines (BRONZE.SD_REPORT_LINES, copied every 2 hours), one row per store x employee x size, in the app''s order (ROW_NO). DIFF = BGT - ACT; PROOF_URL on the app''s own address (retailapi.v2kart.in), as in its Excel. V2Pulse keeps the active Retail Ops stores and builds STORE SUMMARY from these rows. 22-Dec-2026.'
as select ROW_NO, STORE_CODE, STORE_NAME, E_CODE, EMP_NAME, DESG, IS_MGMT, SIZE,
          SUMMER_BGT, SUMMER_ACT, SUMMER_BGT - SUMMER_ACT SUMMER_DIFF, WINTER_BGT, WINTER_ACT, WINTER_BGT - WINTER_ACT WINTER_DIFF,
          BLAZER_BGT, BLAZER_ACT, BLAZER_BGT - BLAZER_ACT BLAZER_DIFF,
          replace(PROOF_URL, 'https://gtpvekjghfpcommvkapt.supabase.co/', 'https://retailapi.v2kart.in/') PROOF_URL, LAST_REC_DATE, LAST_REC_QTY, _LOADED_AT
   from V2RETAIL.BRONZE.SD_REPORT_LINES;

-- 5. Ownership, grants, first run, start the task ---------------------------------------------------------------------------------
-- the table stays with ACCOUNTADMIN, the owner the copy procedure runs as (it deletes and inserts every 2 hours); DATA_PLATFORM_ADMIN reads it
grant ownership on table V2RETAIL.BRONZE.SD_REPORT_LINES to role ACCOUNTADMIN copy current grants;
grant select on table V2RETAIL.BRONZE.SD_REPORT_LINES to role DATA_PLATFORM_ADMIN;
grant ownership on view V2RETAIL.PULSE.V_STAFF_DRESS_LINES to role DATA_PLATFORM_ADMIN copy current grants;
grant select on view V2RETAIL.PULSE.V_STAFF_DRESS_LINES to role PULSE_SVC_ROLE;
call V2RETAIL.KARMA_FEED.SP_STAFF_DRESS_SYNC();
alter task V2RETAIL.KARMA_FEED.TASK_STAFF_DRESS_SYNC resume;

-- Check (about 16,300 rows for ~500 stores; the app's Excel lists the 450 active stores):
-- select count(*), count(distinct STORE_CODE), sum(SUMMER_ACT), sum(WINTER_ACT), sum(BLAZER_ACT), max(_LOADED_AT) from V2RETAIL.PULSE.V_STAFF_DRESS_LINES;
-- select * from V2RETAIL.BRONZE.SYNC_LOG where TABLE_NAME = 'SD_REPORT_LINES' order by STARTED_AT desc limit 5;

-- =====================================================================================
-- ROLLBACK
-- =====================================================================================
-- alter task V2RETAIL.KARMA_FEED.TASK_STAFF_DRESS_SYNC suspend;
-- drop task if exists V2RETAIL.KARMA_FEED.TASK_STAFF_DRESS_SYNC;
-- drop procedure if exists V2RETAIL.KARMA_FEED.SP_STAFF_DRESS_SYNC();
-- drop view if exists V2RETAIL.PULSE.V_STAFF_DRESS_LINES;
-- drop table if exists V2RETAIL.BRONZE.SD_REPORT_LINES;
