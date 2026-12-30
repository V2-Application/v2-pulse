-- =====================================================================================
-- DISCOUNT TABLE IMPLEMENTATION (V2Pulse Retail Operations > HO > REPORT FORMAT > DISCOUNT TABLE), 24-Dec-2026
-- Shared by local, dev and live: takes effect for every app at once. Run as ACCOUNTADMIN; the views end up owned by DATA_PLATFORM_ADMIN.
--
-- Source: the retail app (Supabase "retail HUB") Karma checklist "DISCOUNT TABLE IMPLEMENTATION" (designation PROJECTS, coverage 498 stores,
--         started 22-Dec-2026): EMPLOYEE DETAILS (E-CODE / EMP NAME / EMP DESIGNATION) + two "per floor, per division" questions
--         TEMPORARY DISCOUNT TABLE (GND TABLE) and PERMANENT DISCOUNT TABLE (GND TABLE): options 30% / 50% / 70%, each with Floors and a
--         number per Division (LADIES / MENS / KIDS / GM_W). The numbers sit in karma_submission_answers.option_details (JSON), which the
--         daily Karma copy (RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV) does not carry - hence this own copy.
-- The app's Karma > Reports > Download (Summarized, group-wise) is rebuilt by V2Pulse from these rows: one row per floor of a submission,
-- "Not Filled" rows for the checklist's stores with no submission in the period.
-- Attendance Status = V2 Parivar attendance (public.v2parivar_store_attendance) of the E-CODE on the IST submission date, as the app.
-- Hierarchy names (Territory / Zone / Cluster) = the app's public.get_store_hierarchy(), as its group-wise report.
-- Every 2 hours (as Barcode Issue). Same Supabase connection as KARMA_FEED.SP_KARMA_INCR_SYNC / SP_BARCODE_ISSUE_SYNC. Times IST.
-- =====================================================================================

use role ACCOUNTADMIN;   -- the procedure and task go in KARMA_FEED (EAI_SUPABASE_KARMA is ACCOUNTADMIN-only); the views are handed over below
use warehouse COMPUTE_WH;

-- 1. Target tables -------------------------------------------------------------------------------------------------------------------
create table if not exists V2RETAIL.BRONZE.KARMA_DTI_SUBS (
  SUBMISSION_ID varchar, PROCESS_ID varchar, STORE_CODE varchar, SUBMITTED_AT timestamp_ntz, SUBMIT_DATE date,
  ECODE varchar, EMP_NAME varchar, EMP_DESIG varchar,
  TEMP_ANSWER varchar, TEMP_OPTIONS varchar, PERM_ANSWER varchar, PERM_OPTIONS varchar,
  ANSWERED number, TOTAL_QUESTIONS number, PROOFS number, ATTENDANCE varchar, _LOADED_AT timestamp_ntz
) comment = 'Retail app Karma checklist DISCOUNT TABLE IMPLEMENTATION: one row per submitted checklist (status submitted). *_OPTIONS = option_details JSON of the TEMPORARY / PERMANENT DISCOUNT TABLE answers (option -> items: value = division, parent = floor, text = number; photos left out). ANSWERED = questions answered of TOTAL_QUESTIONS. PROOFS = photos. ATTENDANCE = V2 Parivar status of the E-CODE on the IST date. Times IST. Full copy every 2 hours by KARMA_FEED.SP_DISCOUNT_TABLE_SYNC. 24-Dec-2026.';

create table if not exists V2RETAIL.BRONZE.KARMA_DTI_STORES (
  STORE_CODE varchar, STORE_NAME varchar, TERRITORY varchar, ZONE varchar, REGION varchar, CLUSTER varchar, _LOADED_AT timestamp_ntz
) comment = 'Retail app Karma checklist DISCOUNT TABLE IMPLEMENTATION: the stores it is assigned to (karma_processes.selected_stores, open, not hubs) with the app''s hierarchy names (get_store_hierarchy). The "Not Filled" rows of the report. Full copy every 2 hours by KARMA_FEED.SP_DISCOUNT_TABLE_SYNC. 24-Dec-2026.';

-- 2. Copy procedure --------------------------------------------------------------------------------------------------------------------
create or replace procedure V2RETAIL.KARMA_FEED.SP_DISCOUNT_TABLE_SYNC()
returns varchar
language python
runtime_version = '3.11'
packages = ('snowflake-snowpark-python', 'pg8000')
handler = 'run'
external_access_integrations = (EAI_SUPABASE_KARMA)
secrets = ('sb' = V2RETAIL.KARMA_FEED.SB_KARMA_SYNC)
comment = 'Copies the retail app Karma checklist DISCOUNT TABLE IMPLEMENTATION (submissions with their per floor / division numbers, attendance, proofs; the assigned stores with hierarchy) into BRONZE.KARMA_DTI_SUBS / KARMA_DTI_STORES, replacing all rows in one transaction. Logs to BRONZE.SYNC_LOG. 24-Dec-2026.'
execute as owner
as $$
import time, uuid
import _snowflake, pg8000.native

HOST, PORT, DB = 'aws-1-ap-south-1.pooler.supabase.com', 5432, 'postgres'
SUBS = """
with p as (select id from public.karma_processes where process_name = 'DISCOUNT TABLE IMPLEMENTATION'),
s as (
  select s.id, s.process_id, upper(btrim(s.submitted_by)) store_code, (s.submitted_at at time zone 'Asia/Kolkata') sa
  from public.karma_submissions s where s.process_id in (select id from p) and s.status = 'submitted'
), a as (
  select a.submission_id sid,
         case when a.question_id = 'q_emp_ecode' or upper(btrim(a.question_text)) = 'E-CODE' then 'ECODE'
              when a.question_id = 'q_emp_name' or upper(btrim(a.question_text)) = 'EMP NAME' then 'NAME'
              when a.question_id = 'q_emp_desig' or upper(btrim(a.question_text)) = 'EMP DESIGNATION' then 'DESIG'
              when upper(btrim(a.question_text)) like 'TEMPORARY DISCOUNT TABLE%' then 'TEMP'
              when upper(btrim(a.question_text)) like 'PERMANENT DISCOUNT TABLE%' then 'PERM' end k,
         coalesce(nullif(btrim(a.answer_english), ''), btrim(a.answer_value)) v,
         case when jsonb_typeof(a.option_details) = 'array' then a.option_details else '[]'::jsonb end od,
         coalesce(array_length(a.evidence_urls, 1), 0) ev
  from s cross join lateral (select * from public.karma_submission_answers x where x.submission_id = s.id offset 0) a   -- index per submission
), o as (   -- option_details without the photo links (counted), the numbers only
  select a.sid, a.k, a.v, a.ev,
         (select coalesce(jsonb_agg(jsonb_build_object('option', d->>'option', 'items',
                   (select coalesce(jsonb_agg(jsonb_build_object('value', i->>'value', 'parent', i->>'parent', 'text', i->>'text')), '[]'::jsonb)
                    from jsonb_array_elements(coalesce(d->'items', '[]'::jsonb)) i))), '[]'::jsonb)
          from jsonb_array_elements(a.od) d) od,
         (select coalesce(sum(jsonb_array_length(coalesce(i->'photos', '[]'::jsonb))), 0)
          from jsonb_array_elements(a.od) d, jsonb_array_elements(coalesce(d->'items', '[]'::jsonb)) i) ph
  from a
), w as (
  select s.id, s.process_id, s.store_code, s.sa,
         max(o.v) filter (where o.k = 'ECODE') ecode, max(o.v) filter (where o.k = 'NAME') emp_name, max(o.v) filter (where o.k = 'DESIG') desig,
         max(o.v) filter (where o.k = 'TEMP') temp_v, max(o.od::text) filter (where o.k = 'TEMP') temp_od,
         max(o.v) filter (where o.k = 'PERM') perm_v, max(o.od::text) filter (where o.k = 'PERM') perm_od,
         count(*) filter (where o.k is not null and coalesce(o.v, '') <> '') answered,
         coalesce(sum(o.ev + o.ph), 0)::int proofs
  from s left join o on o.sid = s.id group by 1, 2, 3, 4
)
select w.id::text, w.process_id::text, w.store_code, w.sa, w.sa::date, upper(btrim(w.ecode)), w.emp_name, w.desig,
       w.temp_v, w.temp_od, w.perm_v, w.perm_od, w.answered, 5, w.proofs,
       case when coalesce(btrim(w.ecode), '') = '' then 'No E-CODE' else coalesce(nullif(att.status, ''), 'No record') end
from w left join lateral (select x.status from public.v2parivar_store_attendance x
                          where x.e_code = upper(btrim(w.ecode)) and x.attendance_date = w.sa::date limit 1) att on true
order by w.sa, w.id
"""
STORES = """
with p as (select selected_stores ss from public.karma_processes where process_name = 'DISCOUNT TABLE IMPLEMENTATION' order by created_at desc limit 1)
select upper(s.code), s.name, h.territory_name, h.zone_name, h.region_name, h.cluster_name
from public.stores s join p on upper(s.code) in (select upper(x) from unnest(p.ss) x)
left join public.get_store_hierarchy() h on upper(h.store_code) = upper(s.code)
where s.store_type is distinct from 'hub' and s.status is distinct from 'closed'
order by 1
"""
COPIES = [('V2RETAIL.BRONZE.KARMA_DTI_SUBS', 'V2RETAIL.KARMA_FEED.STG_KARMA_DTI_SUBS', SUBS),
          ('V2RETAIL.BRONZE.KARMA_DTI_STORES', 'V2RETAIL.KARMA_FEED.STG_KARMA_DTI_STORES', STORES)]


def run(session):
    t0 = time.time()
    run_id = str(uuid.uuid4())
    started = session.sql("select convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz T").collect()[0]['T']
    cred = _snowflake.get_username_password('sb')
    con = pg8000.native.Connection(user=cred.username, password=cred.password, host=HOST, port=PORT, database=DB, ssl_context=True, timeout=600)
    con.run("SET statement_timeout = 600000")
    counts, err = [], None
    try:
        for target, stg, sql in COPIES:
            rows = con.run(sql)
            if not rows:
                raise Exception('the app returned no rows for %s (left the last copy in place)' % target)
            schema = session.table(target).schema
            session.sql("create or replace transient table %s like %s" % (stg, target)).collect()
            for i in range(0, len(rows), 20000):
                session.create_dataframe([list(r) + [None] for r in rows[i:i + 20000]], schema=schema).write.save_as_table(stg, mode='append')
            counts.append(len(rows))
        session.sql("begin").collect()
        for target, stg, _ in COPIES:
            session.sql("delete from %s" % target).collect()
            session.sql("insert into %s select * exclude (_LOADED_AT), convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz from %s" % (target, stg)).collect()
        session.sql("commit").collect()
        for _, stg, _ in COPIES:
            session.sql("drop table if exists %s" % stg).collect()
    except Exception as e:
        err = str(e)[:1500]
        try:
            session.sql("rollback").collect()
        except Exception:
            pass
    finally:
        con.close()
    n = counts[0] if counts else 0
    status = 'FAILED' if err else 'SUCCESS'
    session.sql("insert into V2RETAIL.BRONZE.SYNC_LOG (TRIGGERED_BY, TABLE_NAME, MODE, STATUS, STARTED_AT, ENDED_AT, DURATION_S, ROWS_PULLED, ROWS_INSERTED, ERROR, RUN_ID) "
                "select 'sf-task', 'KARMA_DTI_SUBS', 'full-replace', ?, ?, convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz, ?, ?, ?, ?, ?",
                params=[status, started, round(time.time() - t0, 1), n, 0 if err else n, err, run_id]).collect()
    if err:
        raise Exception('Discount Table sync failed: ' + err)
    return '%d submissions, %d stores copied in %.1f s' % (counts[0], counts[1], time.time() - t0)
$$;

-- 3. Every 2 hours (IST, even hours) ----------------------------------------------------------------------------------------------------
create or replace task V2RETAIL.KARMA_FEED.TASK_DISCOUNT_TABLE_SYNC
  warehouse = WH_SAP_LOAD
  schedule = 'USING CRON 0 */2 * * * Asia/Kolkata'
  comment = 'Every 2 hours (IST): copy the retail app Karma checklist DISCOUNT TABLE IMPLEMENTATION into BRONZE.KARMA_DTI_SUBS / KARMA_DTI_STORES (V2Pulse DISCOUNT TABLE report). 24-Dec-2026.'
  as call V2RETAIL.KARMA_FEED.SP_DISCOUNT_TABLE_SYNC();

-- 4. PULSE views read by V2Pulse (PULSE_SVC_ROLE reads the PULSE schema only) -----------------------------------------------------------
create or replace view V2RETAIL.PULSE.V_DISCOUNT_TABLE_SUBS
  comment = 'V2Pulse DISCOUNT TABLE IMPLEMENTATION (Retail Ops > HO > REPORT FORMAT): one row per submitted retail app Karma checklist (BRONZE.KARMA_DTI_SUBS, copied every 2 hours) with the store name and the app''s Territory / Zone / Cluster names. SUBMIT_DATE = IST date (the app''s Start / End Date). TEMP_OPTIONS / PERM_OPTIONS = per floor / division numbers (JSON). 24-Dec-2026.'
as
select b.SUBMISSION_ID, 'PE_' || left(b.SUBMISSION_ID, 8) REF_NO, b.SUBMIT_DATE, b.SUBMITTED_AT, b.STORE_CODE,
       st.STORE_NAME, st.TERRITORY, st.ZONE, st.CLUSTER,
       b.ECODE, b.EMP_NAME, b.EMP_DESIG, b.ATTENDANCE, b.ANSWERED, b.TOTAL_QUESTIONS, b.PROOFS,
       b.TEMP_ANSWER, b.TEMP_OPTIONS, b.PERM_ANSWER, b.PERM_OPTIONS,
       iff(b.ECODE is null or b.ECODE = '', b.STORE_CODE, b.ECODE || ' - ' || regexp_replace(trim(coalesce(b.EMP_NAME, '')), '\\s+', ' ')) SUBMITTED_BY,
       b._LOADED_AT
from V2RETAIL.BRONZE.KARMA_DTI_SUBS b
left join V2RETAIL.BRONZE.KARMA_DTI_STORES st on st.STORE_CODE = b.STORE_CODE;

create or replace view V2RETAIL.PULSE.V_DISCOUNT_TABLE_STORES
  comment = 'V2Pulse DISCOUNT TABLE IMPLEMENTATION: the stores the retail app checklist is assigned to (BRONZE.KARMA_DTI_STORES) with the app''s Territory / Zone / Region / Cluster names - the "Not Filled" rows. 24-Dec-2026.'
as
select STORE_CODE, STORE_NAME, TERRITORY, ZONE, REGION, CLUSTER, _LOADED_AT from V2RETAIL.BRONZE.KARMA_DTI_STORES;

-- 5. Ownership, grants, first run, start the task ---------------------------------------------------------------------------------------
-- the tables stay with ACCOUNTADMIN, the owner the copy procedure runs as; DATA_PLATFORM_ADMIN reads them (it owns the views)
grant ownership on table V2RETAIL.BRONZE.KARMA_DTI_SUBS to role ACCOUNTADMIN copy current grants;
grant ownership on table V2RETAIL.BRONZE.KARMA_DTI_STORES to role ACCOUNTADMIN copy current grants;
grant select on table V2RETAIL.BRONZE.KARMA_DTI_SUBS to role DATA_PLATFORM_ADMIN;
grant select on table V2RETAIL.BRONZE.KARMA_DTI_STORES to role DATA_PLATFORM_ADMIN;
call V2RETAIL.KARMA_FEED.SP_DISCOUNT_TABLE_SYNC();
alter task V2RETAIL.KARMA_FEED.TASK_DISCOUNT_TABLE_SYNC resume;
grant ownership on view V2RETAIL.PULSE.V_DISCOUNT_TABLE_SUBS to role DATA_PLATFORM_ADMIN copy current grants;
grant ownership on view V2RETAIL.PULSE.V_DISCOUNT_TABLE_STORES to role DATA_PLATFORM_ADMIN copy current grants;
grant select on view V2RETAIL.PULSE.V_DISCOUNT_TABLE_SUBS to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_DISCOUNT_TABLE_STORES to role PULSE_SVC_ROLE;

-- Check (retail app, 24-Dec-2026 ~11:00 IST: submitted 22-Dec 304, 23-Dec 68, 24-Dec 4; 498 stores; the app's download 23-24 Dec =
-- 72 submissions in 100 floor rows + 431 Not Filled):
select SUBMIT_DATE, count(*) SUBS, count(distinct STORE_CODE) STORES, (select count(*) from V2RETAIL.PULSE.V_DISCOUNT_TABLE_STORES) ASSIGNED_STORES
from V2RETAIL.PULSE.V_DISCOUNT_TABLE_SUBS group by 1 order by 1;

-- =====================================================================================
-- ROLLBACK
-- =====================================================================================
-- alter task V2RETAIL.KARMA_FEED.TASK_DISCOUNT_TABLE_SYNC suspend;
-- drop task if exists V2RETAIL.KARMA_FEED.TASK_DISCOUNT_TABLE_SYNC;
-- drop procedure if exists V2RETAIL.KARMA_FEED.SP_DISCOUNT_TABLE_SYNC();
-- drop view if exists V2RETAIL.PULSE.V_DISCOUNT_TABLE_SUBS;
-- drop view if exists V2RETAIL.PULSE.V_DISCOUNT_TABLE_STORES;
-- drop table if exists V2RETAIL.BRONZE.KARMA_DTI_SUBS;
-- drop table if exists V2RETAIL.BRONZE.KARMA_DTI_STORES;
