-- =====================================================================================
-- SRM APPOINTMENTS -> Snowflake (run in Snowflake as DATA_PLATFORM_ADMIN)
--
-- 23-Dec-2026, user: "create a report on v2pulse taking reference srm portal for next 7 days meeting
-- division wise" (https://srm.v2retail.com/appointments) and "taking a data in srm portal and create a new
-- table in snowflake does not change srm live portal databases".
--
-- NOTHING is created in the SRM (Supabase v2srm) database. The SRM edge function
-- push-srm-reports-to-snowflake reads three existing SRM tables directly (service_role, read only) and
-- lands them here, in its lanes appt / appt_vendors / appt_people (see 02_edge_function_lanes_appt.ts):
--   public.appointments (+ appointment_slots, seasons by their foreign keys) -> BRONZE.SRM_APPOINTMENTS
--   public.vendors  (id, code, name, city)                                   -> BRONZE.SRM_APPT_VENDORS
--   public.profiles (id, first / last name only, no contact data)            -> BRONZE.SRM_APPT_PEOPLE
-- The three lanes run with the PP lane (cron push-srm-pp-to-snowflake, 07:30 / 10:30 / 13:30 / 16:30 IST)
-- and REPLACE their table on every run (only the latest copy is kept: no history is needed).
--
-- Column order = SNAPSHOT_DATE, the lane's cols in SPEC order, LOADED_AT (the function's _LOAD twin is
-- created LIKE these tables). Grants: SRM_PUSH_RW (the push role) writes the tables; PULSE_SVC_ROLE reads
-- the view.
-- =====================================================================================

create table if not exists V2RETAIL.BRONZE.SRM_APPOINTMENTS (
  SNAPSHOT_DATE          DATE,
  APPOINTMENT_ID         VARCHAR,
  APPOINTMENT_NO         VARCHAR,
  STATUS                 VARCHAR,
  VISIT_DATE             DATE,
  PREFERRED_VISIT_DATE   DATE,
  SLOT                   VARCHAR,
  SLOT_TIME              VARCHAR,
  SLOT_SORT              NUMBER,
  VENDOR_ID              VARCHAR,
  VENDOR_NAME_OVERRIDE   VARCHAR,
  WALK_IN_VENDOR_NAME    VARCHAR,
  IS_WALK_IN             BOOLEAN,
  DIVISION               VARCHAR,
  SUB_DIVISION           VARCHAR,
  MAJOR_CATEGORY         VARCHAR,
  SEASON                 VARCHAR,
  PRESENTATION_TYPE      VARCHAR,
  SAMPLE_TYPE            VARCHAR,
  SAMPLE_COUNT           NUMBER,
  PURPOSE_OF_VISIT       VARCHAR,
  NOTES                  VARCHAR,
  BUYER_NOTES            VARCHAR,
  MEETING_WITH_ID        VARCHAR,
  CONFIRMED_BY_ID        VARCHAR,
  CONFIRMED_AT           TIMESTAMP_TZ,
  ACTIONED_BY_GROUP      VARCHAR,
  REJECTION_REASON       VARCHAR,
  SENT_BACK_REASON       VARCHAR,
  OUTCOME_REMARKS        VARCHAR,
  BUYING_MONTH           VARCHAR,
  CREATED_AT             TIMESTAMP_TZ,
  UPDATED_AT             TIMESTAMP_TZ,
  LOADED_AT              TIMESTAMP_NTZ
)
comment = 'SRM portal appointments (vendor meetings, https://srm.v2retail.com/appointments): latest copy of public.appointments with slot and season names, pushed by Supabase v2srm edge fn push-srm-reports-to-snowflake lane appt (replaced on every run). MAJOR_CATEGORY = JSON array text. Added Dec-2026 for the V2Pulse NEXT 7 DAYS MEETING report.';

create table if not exists V2RETAIL.BRONZE.SRM_APPT_VENDORS (
  SNAPSHOT_DATE  DATE,
  VENDOR_ID      VARCHAR,
  VENDOR_CODE    VARCHAR,
  VENDOR_NAME    VARCHAR,
  COMPANY_NAME   VARCHAR,
  VENDOR_CITY    VARCHAR,
  LOADED_AT      TIMESTAMP_NTZ
)
comment = 'SRM portal public.vendors (id -> code / name / city only), latest copy, edge fn lane appt_vendors. Resolves SRM_APPOINTMENTS.VENDOR_ID.';

create table if not exists V2RETAIL.BRONZE.SRM_APPT_PEOPLE (
  SNAPSHOT_DATE  DATE,
  USER_ID        VARCHAR,
  FIRST_NAME     VARCHAR,
  LAST_NAME      VARCHAR,
  LOADED_AT      TIMESTAMP_NTZ
)
comment = 'SRM portal public.profiles (id -> first / last name only), latest copy, edge fn lane appt_people. Resolves SRM_APPOINTMENTS.MEETING_WITH_ID / CONFIRMED_BY_ID.';

grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_APPOINTMENTS to role SRM_PUSH_RW;
grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_APPT_VENDORS to role SRM_PUSH_RW;
grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_APPT_PEOPLE to role SRM_PUSH_RW;

-- One row per appointment, names resolved the way the portal shows them:
--   vendor   = override name, else the vendor master name, else the walk-in / unregistered vendor name
--   division = the appointment's division (the portal's DIVISION field)
create or replace view V2RETAIL.PULSE.V_SRM_APPOINTMENTS as
select a.APPOINTMENT_ID, a.APPOINTMENT_NO, upper(replace(a.STATUS, '_', ' ')) as STATUS,
       a.VISIT_DATE, a.PREFERRED_VISIT_DATE, a.SLOT, a.SLOT_TIME, a.SLOT_SORT,
       convert_timezone('Asia/Kolkata', a.CREATED_AT)::date as APPOINTMENT_DATE,   -- the portal's APPOINTMENT DATE (booked on, IST)
       coalesce(nullif(ltrim(v.VENDOR_CODE, '0'), ''), 'NOT REGISTERED') as VENDOR_CODE,
       coalesce(a.VENDOR_NAME_OVERRIDE, v.VENDOR_NAME, v.COMPANY_NAME, a.WALK_IN_VENDOR_NAME, 'NOT GIVEN') as VENDOR_NAME,
       coalesce(v.VENDOR_CITY, 'NOT GIVEN') as VENDOR_CITY,
       iff(a.IS_WALK_IN, 'YES', 'NO') as WALK_IN,
       coalesce(nullif(upper(trim(a.DIVISION)), ''), 'NOT GIVEN') as DIVISION,
       coalesce(nullif(upper(trim(a.SUB_DIVISION)), ''), 'NOT GIVEN') as SUB_DIVISION,
       (select listagg(f.value::varchar, ', ') within group (order by f.index)
        from table(flatten(input => try_parse_json(a.MAJOR_CATEGORY))) f) as MAJOR_CATEGORY,
       a.SEASON, upper(replace(a.PRESENTATION_TYPE, '_', ' ')) as PRESENTATION_TYPE,
       a.SAMPLE_TYPE, a.SAMPLE_COUNT, a.PURPOSE_OF_VISIT, a.NOTES, a.BUYER_NOTES,
       coalesce(nullif(trim(coalesce(pm.FIRST_NAME, '') || ' ' || coalesce(pm.LAST_NAME, '')), ''), 'NOT GIVEN') as PERSON_TO_MEET,
       nullif(trim(coalesce(pc.FIRST_NAME, '') || ' ' || coalesce(pc.LAST_NAME, '')), '') as CONFIRMED_BY,
       convert_timezone('Asia/Kolkata', a.CONFIRMED_AT)::date as CONFIRMED_DT,
       a.ACTIONED_BY_GROUP, a.REJECTION_REASON, a.SENT_BACK_REASON, a.OUTCOME_REMARKS, a.BUYING_MONTH,
       convert_timezone('Asia/Kolkata', a.CREATED_AT) as CREATED_AT_IST,
       convert_timezone('Asia/Kolkata', a.UPDATED_AT) as UPDATED_AT_IST,
       a.LOADED_AT
from V2RETAIL.BRONZE.SRM_APPOINTMENTS a
left join V2RETAIL.BRONZE.SRM_APPT_VENDORS v on v.VENDOR_ID = a.VENDOR_ID
left join V2RETAIL.BRONZE.SRM_APPT_PEOPLE pm on pm.USER_ID = a.MEETING_WITH_ID
left join V2RETAIL.BRONZE.SRM_APPT_PEOPLE pc on pc.USER_ID = a.CONFIRMED_BY_ID;

grant select on view V2RETAIL.PULSE.V_SRM_APPOINTMENTS to role PULSE_SVC_ROLE;

-- Check after the first push (next 7 days, should equal the portal's Confirmed / Pending lists by date):
-- select VISIT_DATE, STATUS, count(*) from V2RETAIL.PULSE.V_SRM_APPOINTMENTS
-- where VISIT_DATE between convert_timezone('Asia/Kolkata', current_timestamp())::date
--                      and convert_timezone('Asia/Kolkata', current_timestamp())::date + 6
-- group by 1, 2 order by 1, 2;
