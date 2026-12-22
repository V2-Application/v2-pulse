-- =====================================================================================
-- BARCODE ISSUE (V2Pulse Retail Operations > HO > REPORT FORMAT > BARCODE ISSUE: NBC / WBC / BILLING), 22-Dec-2026
-- Shared by local, dev and live: takes effect for every app at once. Run as ACCOUNTADMIN; the view ends up owned by DATA_PLATFORM_ADMIN.
--
-- Source: the retail app (Supabase "retail HUB") Barcode Issue module (/facility/barcode-issue), the step workflow started 30-Oct-2026:
--   public.barcode_cases        one row per request; every step's who / when / remark is a column set on the row
--                               (raise -> SM/ASM -> LP -> audit -> barcode pasting -> inventory -> closed; or rejected / sent back)
--   public.barcode_case_events  the step history (action, stage_from, stage_to, actor, remark, time) - gives the pasting time
--   public.barcode_issue_types  code -> label: missing = NON BARCODE (NBC), wrong = WRONG BARCODE (WBC),
--                               unregistered = POS NOT SCAN ARTICLE (BILLING) (broken / damaged inactive)
-- The app's Reports page ("Status of every request, by step") counts barcode_cases by stage over the IST date the request was raised.
-- Old reports (public.barcode_issue_reports, 24-Jul..18-Nov, before the workflow) are left out (user, 22-Dec-2026).
-- User (22-Dec-2026): every 2 hours. Same Supabase connection as KARMA_FEED.SP_KARMA_INCR_SYNC / SP_STAFF_DRESS_SYNC.
-- Times are copied as IST wall clock (TIMESTAMP_NTZ).
-- =====================================================================================

use role ACCOUNTADMIN;   -- the procedure and task go in KARMA_FEED (EAI_SUPABASE_KARMA is ACCOUNTADMIN-only); the view is handed over below
use warehouse COMPUTE_WH;

-- 1. Target tables -------------------------------------------------------------------------------------------------------------------
create table if not exists V2RETAIL.BRONZE.BARCODE_CASES (
  ID varchar, CASE_NO number, STORE_CODE varchar, ISSUE_TYPE varchar, ISSUE_LABEL varchar, QTY_LABEL varchar, STAGE varchar, SSN varchar,
  SCANNED_BARCODE varchar, DIV_NM varchar, SUB_DIV varchar, MAJ_CAT varchar, MRP number(14,2), BROKEN_QTY number, ANT_TTL_QTY number,
  SCANNED_ARTICLE_NUMBER varchar, SCANNED_MAJ_CAT varchar, SCANNED_DIV_NM varchar, SCANNED_SUB_DIV varchar, SCANNED_MRP number(14,2),
  PRODUCT_PHOTO_URL varchar, REMARKS varchar,
  CREATED_BY varchar, CREATED_BY_NAME varchar, CREATED_AT timestamp_ntz,
  SM_BY varchar, SM_BY_NAME varchar, SM_AT timestamp_ntz, SM_REMARK varchar,
  LP_BY varchar, LP_BY_NAME varchar, LP_AT timestamp_ntz, LP_REMARK varchar,
  AUDIT_BY varchar, AUDIT_BY_NAME varchar, AUDIT_AT timestamp_ntz, AUDIT_STATUS varchar, AUDIT_REMARK varchar,
  ARTICLE_NUMBER varchar, CORRECT_BARCODE varchar, PASTED_QTY number, PASTE_STATUS varchar, PASTED_AT timestamp_ntz, PROOF_URLS varchar,
  INVENTORY_BY varchar, INVENTORY_BY_NAME varchar, INVENTORY_AT timestamp_ntz, ACTUAL_QTY number, DIFFERENCE_QTY number,
  CLOSURE_STATUS varchar, INVENTORY_REMARK varchar, CLOSED_AT timestamp_ntz, UPDATED_AT timestamp_ntz,
  PHOTO_MATCH_ARTICLE varchar, PHOTO_MATCH_COLOR varchar, PHOTO_MATCH_SCORE float, _LOADED_AT timestamp_ntz
) comment = 'Retail app (Supabase) Barcode Issue module: public.barcode_cases (one row per request, every step as columns) + the issue type label (barcode_issue_types) + PASTED_AT (last paste step in barcode_case_events). PROOF_URLS = JSON array (After photos). Times IST. Full copy every 2 hours by KARMA_FEED.SP_BARCODE_ISSUE_SYNC (TASK_BARCODE_ISSUE_SYNC). 22-Dec-2026.';

create table if not exists V2RETAIL.BRONZE.BARCODE_CASE_EVENTS (
  ID varchar, CASE_ID varchar, ACTION varchar, STAGE_FROM varchar, STAGE_TO varchar, ACTOR_ID varchar, ACTOR_NAME varchar, ACTOR_ROLE varchar,
  REMARK varchar, DATA varchar, CREATED_AT timestamp_ntz, _LOADED_AT timestamp_ntz
) comment = 'Retail app (Supabase) Barcode Issue module: public.barcode_case_events, the step history of every request (DATA = JSON). Times IST. Full copy every 2 hours by KARMA_FEED.SP_BARCODE_ISSUE_SYNC. 22-Dec-2026.';

-- 2. Copy procedure --------------------------------------------------------------------------------------------------------------------
create or replace procedure V2RETAIL.KARMA_FEED.SP_BARCODE_ISSUE_SYNC()
returns varchar
language python
runtime_version = '3.11'
packages = ('snowflake-snowpark-python', 'pg8000')
handler = 'run'
external_access_integrations = (EAI_SUPABASE_KARMA)
secrets = ('sb' = V2RETAIL.KARMA_FEED.SB_KARMA_SYNC)
comment = 'Copies the retail app (Supabase) Barcode Issue module (public.barcode_cases + issue type label + paste time, public.barcode_case_events) into BRONZE.BARCODE_CASES / BARCODE_CASE_EVENTS, replacing all rows in one transaction. Same Supabase connection as SP_KARMA_INCR_SYNC. Logs to BRONZE.SYNC_LOG. 22-Dec-2026.'
execute as owner
as $$
import time, uuid
import _snowflake, pg8000.native

HOST, PORT, DB = 'aws-1-ap-south-1.pooler.supabase.com', 5432, 'postgres'
IST = lambda c: "(%s at time zone 'Asia/Kolkata')" % c   # timestamptz -> IST wall clock (naive)
CASES = """
select c.id::text, c.case_no, upper(btrim(c.store_code)), c.issue_type, t.label, t.qty_label, c.stage, c.ssn,
       c.scanned_barcode, c.div_nm, c.sub_div, c.maj_cat, c.mrp, c.broken_qty, c.ant_ttl_qty,
       c.scanned_article_number, c.scanned_maj_cat, c.scanned_div_nm, c.scanned_sub_div, c.scanned_mrp,
       nullif(c.product_photo_url, ''), c.remarks,
       c.created_by, c.created_by_name, {created},
       c.sm_by, c.sm_by_name, {sm}, c.sm_remark,
       c.lp_by, c.lp_by_name, {lp}, c.lp_remark,
       c.audit_by, c.audit_by_name, {audit}, c.audit_status, c.audit_remark,
       c.article_number, c.correct_barcode, c.pasted_qty, c.paste_status, {pasted}, array_to_json(c.proof_urls)::text,
       c.inventory_by, c.inventory_by_name, {inv}, c.actual_qty, c.difference_qty,
       c.closure_status, c.inventory_remark, {closed}, {updated},
       c.photo_match_article, c.photo_match_color, c.photo_match_score::float8
from public.barcode_cases c
left join public.barcode_issue_types t on t.code = c.issue_type
left join lateral (select max(e.created_at) p from public.barcode_case_events e where e.case_id = c.id and e.action = 'paste') pe on true
order by c.case_no
""".format(created=IST('c.created_at'), sm=IST('c.sm_at'), lp=IST('c.lp_at'), audit=IST('c.audit_at'), pasted=IST('pe.p'),
           inv=IST('c.inventory_at'), closed=IST('c.closed_at'), updated=IST('c.updated_at'))
EVENTS = """
select e.id::text, e.case_id::text, e.action, e.stage_from, e.stage_to, e.actor_id, e.actor_name, e.actor_role, e.remark, e.data::text, {at}
from public.barcode_case_events e order by e.created_at
""".format(at=IST('e.created_at'))
COPIES = [('V2RETAIL.BRONZE.BARCODE_CASES', 'V2RETAIL.KARMA_FEED.STG_BARCODE_CASES', CASES),
          ('V2RETAIL.BRONZE.BARCODE_CASE_EVENTS', 'V2RETAIL.KARMA_FEED.STG_BARCODE_CASE_EVENTS', EVENTS)]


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
                "select 'sf-task', 'BARCODE_CASES', 'full-replace', ?, ?, convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz, ?, ?, ?, ?, ?",
                params=[status, started, round(time.time() - t0, 1), n, 0 if err else n, err, run_id]).collect()
    if err:
        raise Exception('Barcode Issue sync failed: ' + err)
    return '%d requests, %d step events copied in %.1f s' % (counts[0], counts[1], time.time() - t0)
$$;

-- 3. Every 2 hours (IST, even hours) ----------------------------------------------------------------------------------------------------
create or replace task V2RETAIL.KARMA_FEED.TASK_BARCODE_ISSUE_SYNC
  warehouse = WH_SAP_LOAD
  schedule = 'USING CRON 0 */2 * * * Asia/Kolkata'
  comment = 'Every 2 hours (IST): copy the retail app Barcode Issue module (barcode_cases, barcode_case_events) into BRONZE.BARCODE_CASES / BARCODE_CASE_EVENTS (V2Pulse BARCODE ISSUE report). 22-Dec-2026 (user: every 2 hours).'
  as call V2RETAIL.KARMA_FEED.SP_BARCODE_ISSUE_SYNC();

-- 4. PULSE view read by V2Pulse (PULSE_SVC_ROLE reads the PULSE schema only) -----------------------------------------------------------
--    One row per request with the app's Reports page Excel columns, the hours each step took, photo links on the app's own address
--    (retailapi.v2kart.in, as the Staff Dress links) and the store hierarchy of the latest V_BI_MRST_ONE_LINER (left join: a request
--    of a store not in it is kept, so totals equal the app's).
create or replace view V2RETAIL.PULSE.V_BARCODE_ISSUE
  comment = 'V2Pulse BARCODE ISSUE (Retail Ops > HO > REPORT FORMAT): the retail app Barcode Issue requests (BRONZE.BARCODE_CASES, copied every 2 hours), one row per request. RAISED_DATE = IST date raised (the app''s Reports page From / To). STAGE_LABEL as the app''s tiles. HRS_* = hours each step took (RAISE -> SM/ASM, SM/ASM -> LP, -> AUDIT, AUDIT -> PASTING, PASTING -> INVENTORY, RAISE -> CLOSED). Photos on retailapi.v2kart.in. Hierarchy from the latest PULSE.V_BI_MRST_ONE_LINER (left join; IN_MRST = in it). 22-Dec-2026.'
as
with m as (
  select upper(trim(ST_CD)) ST, max(ST_NM) ST_NM, max(STATE) STATE, max(ZONE_CODE) ZONE, max(CLUSTER_CODE) CLUSTER
  from V2RETAIL.PULSE.V_BI_MRST_ONE_LINER
  where AS_OF = (select max(AS_OF) from V2RETAIL.PULSE.V_BI_MRST_ONE_LINER)
  group by 1
), c as (
  select b.*, replace(b.PRODUCT_PHOTO_URL, 'https://gtpvekjghfpcommvkapt.supabase.co/', 'https://retailapi.v2kart.in/') BEFORE_PHOTO,
         try_parse_json(replace(b.PROOF_URLS, 'https://gtpvekjghfpcommvkapt.supabase.co/', 'https://retailapi.v2kart.in/')) AFTER_PHOTOS
  from V2RETAIL.BRONZE.BARCODE_CASES b
)
select c.ID, c.CASE_NO, c.STORE_CODE, m.ST_NM STORE_NAME, m.STATE,
       iff(regexp_like(m.ZONE, '^T[0-9]+-.*'), split_part(m.ZONE, '-', 1), null) TERRITORY, m.ZONE, m.CLUSTER, m.ST is not null IN_MRST,
       c.ISSUE_TYPE, coalesce(c.ISSUE_LABEL, c.ISSUE_TYPE) ISSUE_LABEL, c.QTY_LABEL,
       case c.ISSUE_TYPE when 'missing' then 'NBC' when 'wrong' then 'WBC' when 'unregistered' then 'BILLING' else upper(c.ISSUE_TYPE) end TAB,
       c.STAGE,
       decode(c.STAGE, 'SM_PENDING', 'Waiting SM/ASM', 'LP_PENDING', 'Waiting LP', 'AUDIT_PENDING', 'Waiting Audit', 'PASTING', 'Barcode pasting',
              'INVENTORY_PENDING', 'Waiting Inventory', 'CLOSED', 'Closed', 'REJECTED', 'Rejected', 'RETURNED', 'Sent back to store', c.STAGE) STAGE_LABEL,
       c.SSN, c.DIV_NM, c.SUB_DIV, c.MAJ_CAT, c.MRP, c.BROKEN_QTY ISSUE_QTY, c.SCANNED_BARCODE,
       c.SCANNED_ARTICLE_NUMBER, c.SCANNED_MAJ_CAT, c.SCANNED_DIV_NM, c.SCANNED_SUB_DIV, c.SCANNED_MRP, c.REMARKS,
       coalesce(nullif(c.CREATED_BY_NAME, ''), c.CREATED_BY) RAISED_BY, c.CREATED_AT RAISED_AT, c.CREATED_AT::date RAISED_DATE,
       coalesce(nullif(c.SM_BY_NAME, ''), c.SM_BY) SM_BY, c.SM_AT, c.SM_REMARK,
       coalesce(nullif(c.LP_BY_NAME, ''), c.LP_BY) LP_BY, c.LP_AT, c.LP_REMARK,
       c.AUDIT_STATUS, coalesce(nullif(c.AUDIT_BY_NAME, ''), c.AUDIT_BY) AUDIT_BY, c.AUDIT_AT, c.AUDIT_REMARK,
       c.ARTICLE_NUMBER, c.CORRECT_BARCODE, c.PASTED_QTY, c.PASTE_STATUS, c.PASTED_AT,
       coalesce(nullif(c.INVENTORY_BY_NAME, ''), c.INVENTORY_BY) INVENTORY_BY, c.INVENTORY_AT, c.INVENTORY_REMARK,
       c.ACTUAL_QTY, c.DIFFERENCE_QTY, c.CLOSURE_STATUS, c.CLOSED_AT,
       round(datediff(second, c.CREATED_AT, c.SM_AT) / 3600, 1) HRS_TO_SM,
       round(datediff(second, c.SM_AT, c.LP_AT) / 3600, 1) HRS_SM_TO_LP,
       round(datediff(second, coalesce(c.LP_AT, c.SM_AT, c.CREATED_AT), c.AUDIT_AT) / 3600, 1) HRS_TO_AUDIT,
       round(datediff(second, c.AUDIT_AT, c.PASTED_AT) / 3600, 1) HRS_AUDIT_TO_PASTING,
       round(datediff(second, c.PASTED_AT, c.INVENTORY_AT) / 3600, 1) HRS_PASTING_TO_INVENTORY,
       round(datediff(second, c.CREATED_AT, c.CLOSED_AT) / 3600, 1) HRS_TO_CLOSE,
       c.BEFORE_PHOTO, c.AFTER_PHOTOS, c._LOADED_AT
from c left join m on m.ST = c.STORE_CODE;

-- 5. Ownership, grants, first run, start the task ---------------------------------------------------------------------------------------
-- the tables stay with ACCOUNTADMIN, the owner the copy procedure runs as (it deletes and inserts every 2 hours); DATA_PLATFORM_ADMIN reads them
grant ownership on table V2RETAIL.BRONZE.BARCODE_CASES to role ACCOUNTADMIN copy current grants;
grant ownership on table V2RETAIL.BRONZE.BARCODE_CASE_EVENTS to role ACCOUNTADMIN copy current grants;
grant select on table V2RETAIL.BRONZE.BARCODE_CASES to role DATA_PLATFORM_ADMIN;
grant select on table V2RETAIL.BRONZE.BARCODE_CASE_EVENTS to role DATA_PLATFORM_ADMIN;
grant ownership on view V2RETAIL.PULSE.V_BARCODE_ISSUE to role DATA_PLATFORM_ADMIN copy current grants;
grant select on view V2RETAIL.PULSE.V_BARCODE_ISSUE to role PULSE_SVC_ROLE;
call V2RETAIL.KARMA_FEED.SP_BARCODE_ISSUE_SYNC();
alter task V2RETAIL.KARMA_FEED.TASK_BARCODE_ISSUE_SYNC resume;

-- Check (22-Dec-2026 app Reports page, 22-11 to 22-12, all stores: Total 4,059 = SM 1,112 / LP 0 / Audit 2,653 / Pasting 193 /
-- Inventory 15 / Closed 3 / Sent back 0 / Rejected 83):
-- select STAGE_LABEL, count(*) from V2RETAIL.PULSE.V_BARCODE_ISSUE where RAISED_DATE between '2026-11-22' and '2026-12-22' group by rollup(1) order by 1;
-- select * from V2RETAIL.BRONZE.SYNC_LOG where TABLE_NAME = 'BARCODE_CASES' order by STARTED_AT desc limit 5;

-- =====================================================================================
-- ROLLBACK
-- =====================================================================================
-- alter task V2RETAIL.KARMA_FEED.TASK_BARCODE_ISSUE_SYNC suspend;
-- drop task if exists V2RETAIL.KARMA_FEED.TASK_BARCODE_ISSUE_SYNC;
-- drop procedure if exists V2RETAIL.KARMA_FEED.SP_BARCODE_ISSUE_SYNC();
-- drop view if exists V2RETAIL.PULSE.V_BARCODE_ISSUE;
-- drop table if exists V2RETAIL.BRONZE.BARCODE_CASE_EVENTS;
-- drop table if exists V2RETAIL.BRONZE.BARCODE_CASES;
