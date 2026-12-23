-- =====================================================================================
-- SRM APPOINTMENTS -> Snowflake, part 2: meeting reports (run in Snowflake as DATA_PLATFORM_ADMIN, after 01_)
--
-- 23-Dec-2026, user: "create detailed report taking data https://srm.v2retail.com/appointments?from=operations&tab=summary
-- in vendor meeting" (the portal's APPROVED SUMMARY: approved appointments & meeting reports) plus a DIV > SUB DIV summary
-- (TTL MEETING DONE / PLANNED MEETING / ADHOC MEETING / MEETING TAT > 1 HR / MEETING DONE AND PPT NOT DONE).
--
-- NOTHING is created in the SRM database: the edge function push-srm-reports-to-snowflake reads the existing table
-- public.vendor_meeting_reports (the meeting report filled at HO: station, account manager, vendor / buyer in-out
-- times, PPT no., articles total / approved / rejected, samples left, remarks) in its lane appt_mtg - no contact
-- number / vendor person name - and replaces BRONZE.SRM_APPT_MEETINGS on every run (with the PP lane, 07:30 / 10:30 /
-- 13:30 / 16:30 IST). Column order = SNAPSHOT_DATE, the lane's cols, LOADED_AT.
-- =====================================================================================

create table if not exists V2RETAIL.BRONZE.SRM_APPT_MEETINGS (
  SNAPSHOT_DATE               DATE,
  MEETING_ID                  VARCHAR,
  APPOINTMENT_ID              VARCHAR,
  VENDOR_CODE                 VARCHAR,
  VENDOR_NAME                 VARCHAR,
  CATEGORY                    VARCHAR,
  SUB_DIVISION                VARCHAR,
  SAMPLE_TYPE                 VARCHAR,
  MEETING_TYPE                VARCHAR,
  VENDOR_STATUS               VARCHAR,
  PERSON_TO_MEET              VARCHAR,
  VENDOR_IN_TIME              TIMESTAMP_TZ,
  BUYER_IN_TIME               TIMESTAMP_TZ,
  BUYER_OUT_TIME              TIMESTAMP_TZ,
  VENDOR_OUT_TIME             TIMESTAMP_TZ,
  VENDOR_TAT_MINUTES          NUMBER,
  PPT_NO                      VARCHAR,
  TOTAL_ARTICLES              NUMBER,
  ARTICLES_APPROVED           NUMBER,
  ARTICLES_REJECTED           NUMBER,
  SAMPLES_LEFT_IN_HO          NUMBER,
  APPROVAL_REJECTION_DONE_BY  VARCHAR,
  PPT_NOTING_DONE_BY          VARCHAR,
  BUYER_REMARKS               VARCHAR,
  COSTING_REMARKS             VARCHAR,
  FINAL_REMARKS               VARCHAR,
  STATION_NO                  NUMBER,
  ACCOUNT_MANAGER             VARCHAR,
  CREATED_AT                  TIMESTAMP_TZ,
  UPDATED_AT                  TIMESTAMP_TZ,
  LOADED_AT                   TIMESTAMP_NTZ
)
comment = 'SRM portal vendor meeting reports (public.vendor_meeting_reports, one per appointment: station, account manager, vendor / buyer in-out, PPT no., articles, samples, remarks), latest copy, edge fn push-srm-reports-to-snowflake lane appt_mtg (replaced on every run). CATEGORY = the report''s "department" field (major category). Added Dec-2026 for the V2Pulse VENDOR MEETING DETAILED REPORT.';

grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_APPT_MEETINGS to role SRM_PUSH_RW;

-- One row per appointment (all statuses) with its meeting report when one was filled - the portal's APPROVED SUMMARY
-- lists the confirmed ones by visit date. Times in IST.
--   MEETING_DONE   = a meeting report with a vendor in time
--   BOOKED_DAYS    = visit date - booked date (IST); PLANNED = booked 1+ day before the visit, ADHOC = booked the same day
--                    or a walk-in
--   PPT_DONE       = the meeting report carries a PPT no.
create or replace view V2RETAIL.PULSE.V_SRM_APPT_MEETINGS as
select a.APPOINTMENT_ID, a.APPOINTMENT_NO, a.STATUS, a.VISIT_DATE, a.SLOT, a.SLOT_SORT, a.APPOINTMENT_DATE,
       a.VENDOR_CODE, coalesce(nullif(trim(m.VENDOR_NAME), ''), a.VENDOR_NAME) as VENDOR_NAME, a.VENDOR_CITY, a.WALK_IN,
       a.DIVISION, coalesce(nullif(upper(trim(m.SUB_DIVISION)), ''), a.SUB_DIVISION) as SUB_DIVISION,
       coalesce(nullif(trim(m.CATEGORY), ''), a.MAJOR_CATEGORY) as CATEGORY,
       a.SEASON, a.PRESENTATION_TYPE, a.PURPOSE_OF_VISIT,
       a.PERSON_TO_MEET as PERSON_TO_MEET_SRM, nullif(trim(m.PERSON_TO_MEET), '') as PERSON_MET,
       a.CONFIRMED_BY, a.CONFIRMED_DT,
       m.MEETING_ID, m.STATION_NO, nullif(trim(m.ACCOUNT_MANAGER), '') as ACCOUNT_MANAGER,
       upper(trim(m.MEETING_TYPE)) as MEETING_TYPE, upper(trim(m.SAMPLE_TYPE)) as SAMPLE_TYPE,
       nullif(trim(m.PPT_NO), '') as PPT_NO, m.TOTAL_ARTICLES, m.ARTICLES_APPROVED, m.ARTICLES_REJECTED, m.SAMPLES_LEFT_IN_HO,
       convert_timezone('Asia/Kolkata', m.VENDOR_IN_TIME)::timestamp_ntz as VENDOR_IN,
       convert_timezone('Asia/Kolkata', m.VENDOR_OUT_TIME)::timestamp_ntz as VENDOR_OUT,
       convert_timezone('Asia/Kolkata', m.BUYER_IN_TIME)::timestamp_ntz as BUYER_IN,
       convert_timezone('Asia/Kolkata', m.BUYER_OUT_TIME)::timestamp_ntz as BUYER_OUT,
       m.VENDOR_TAT_MINUTES,
       datediff('minute', m.VENDOR_IN_TIME, m.BUYER_IN_TIME) as WAIT_MINUTES,      -- vendor in -> buyer in
       datediff('minute', m.BUYER_IN_TIME, m.BUYER_OUT_TIME) as MEETING_MINUTES,   -- buyer in -> buyer out
       m.APPROVAL_REJECTION_DONE_BY, m.PPT_NOTING_DONE_BY, m.BUYER_REMARKS, m.COSTING_REMARKS, m.FINAL_REMARKS,
       coalesce(convert_timezone('Asia/Kolkata', m.VENDOR_IN_TIME)::date, a.VISIT_DATE) as MEETING_DATE,
       iff(m.VENDOR_IN_TIME is not null, 1, 0) as MEETING_DONE,
       datediff('day', a.APPOINTMENT_DATE, a.VISIT_DATE) as BOOKED_DAYS,
       iff(a.WALK_IN = 'NO' and datediff('day', a.APPOINTMENT_DATE, a.VISIT_DATE) >= 1, 'PLANNED', 'ADHOC') as BOOKING,
       iff(nullif(trim(m.PPT_NO), '') is not null, 1, 0) as PPT_DONE,
       greatest(a.LOADED_AT, coalesce(m.LOADED_AT, a.LOADED_AT)) as LOADED_AT
from V2RETAIL.PULSE.V_SRM_APPOINTMENTS a
left join V2RETAIL.BRONZE.SRM_APPT_MEETINGS m on m.APPOINTMENT_ID = a.APPOINTMENT_ID;

grant select on view V2RETAIL.PULSE.V_SRM_APPT_MEETINGS to role PULSE_SVC_ROLE;

-- Check after the first push (should equal the portal's APPROVED SUMMARY count for the same dates, 108 for 16-23 Dec):
-- select count(*) from V2RETAIL.PULSE.V_SRM_APPT_MEETINGS where STATUS = 'CONFIRMED' and VISIT_DATE between '2026-12-16' and '2026-12-23';
