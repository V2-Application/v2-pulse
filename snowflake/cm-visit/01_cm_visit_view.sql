-- =====================================================================================
-- CM VISIT STORE (V2Pulse Retail Ops Dashboard card "CM VISIT STORE" + report /ro-card/cmv), 24-Dec-2026
-- Shared by local, dev and live: takes effect for every app at once. Run as ACCOUNTADMIN; owned by DATA_PLATFORM_ADMIN.
--
-- Flow: retail app (Supabase) Karma checklists "CM VISIT CHECKLIST DAY 1" and "CM VISIT CHECKLIST DAY 2" (designation CM, filled by the
--       cluster manager at the store visited: DAY 1, then DAY 2 at the same store the next day)
--       -> Snowflake V2RETAIL.RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV (the existing daily Karma copy, also read by the HR Dashboard / EYN)
--       -> this PULSE view -> V2Pulse (PULSE_SVC_ROLE reads the PULSE schema only).
--
-- One row per submitted checklist (a visit day). The Karma submission has no store code: the store is the answer to
-- "VISIT LOCATION ST CD" (typed text: the first store code in it, H + letter + 2 digits or U + 3 digits; blank when there is none).
-- Filler = the answers E-CODE / EMP NAME / EMP DESIGNATION. Marks = the "... GIVE MARKS OUT OF n" answers read as numbers and kept
-- between 0 and n ("Done", "NA" -> 0); MAX_MARKS = the sum of the n (DAY 1 = 131, DAY 2 = 175 in Dec-2026).
-- HAS_D2 (DAY 1 rows) = the same e-code filled DAY 2 for the same store on the same day or the next two days.
-- =====================================================================================

create or replace view V2RETAIL.PULSE.V_CM_VISIT
  comment = 'CM VISIT STORE (V2Pulse): one row per submitted retail app Karma checklist CM VISIT CHECKLIST DAY 1 / DAY 2 (RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV). ST_CD = the store code typed in VISIT LOCATION ST CD; ECODE / EMP_NAME / DESIG = the filler; MARKS / MAX_MARKS = the GIVE MARKS OUT OF n answers (0..n each); HAS_D2 = a DAY 1 visit with the DAY 2 checklist for the same store by the same e-code within 2 days. 24-Dec-2026.'
as
with a as (
  select SUBMISSION_ID SID, iff(PROCESS_NAME ilike '%DAY 2', 2, 1) DAY_NO, REPORT_DATE D, SUBMITTED_AT SA,
         upper(trim(regexp_replace(QUESTION_TEXT, '[[:space:]]+', ' '))) Q, trim(ANSWER_VALUE) V
  from V2RETAIL.RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV
  where PROCESS_NAME in ('CM VISIT CHECKLIST DAY 1', 'CM VISIT CHECKLIST DAY 2') and STATUS = 'submitted' and REPORT_DATE is not null
), q as (
  select a.*, try_to_number(regexp_substr(Q, 'OUT ?OF ?([0-9]+)', 1, 1, 'e', 1)) MX from a
), s as (
  select SID, DAY_NO, D, max(SA) SA,
         max(iff(Q = 'E-CODE', upper(V), null)) ECODE,
         max(iff(Q = 'EMP NAME', upper(regexp_replace(V, '[[:space:]]+', ' ')), null)) EMP_NAME,
         max(iff(Q = 'EMP DESIGNATION', upper(V), null)) DESIG,
         max(iff(Q like 'VISIT LOCATION ST CD%', upper(V), null)) ST_RAW,
         max(iff(Q like 'VISIT LOCATION ST NAME%', upper(V), null)) ST_NAME_RAW,
         sum(MX) MAX_MARKS,
         sum(iff(MX is null, null, least(greatest(coalesce(try_to_double(V), 0), 0), MX))) MARKS
  from q group by 1, 2, 3
), v as (
  select s.*, regexp_substr(ST_RAW, '(^|[^A-Z0-9])(H[A-Z][0-9]{2}|U[0-9]{3})([^A-Z0-9]|$)', 1, 1, 'e', 2) ST_CD from s
), p as (   -- DAY 1 visits with their DAY 2
  select v1.SID, count(w.SID) > 0 HAS_D2
  from v v1 left join v w on w.DAY_NO = 2 and w.ECODE = v1.ECODE and w.ST_CD = v1.ST_CD and w.D between v1.D and dateadd(day, 2, v1.D)
  where v1.DAY_NO = 1 group by 1
)
select v.SID SUBMISSION_ID, v.DAY_NO, v.D REPORT_DATE, convert_timezone('Asia/Kolkata', v.SA)::timestamp_ntz SUBMITTED_AT_IST,
       v.ECODE, v.EMP_NAME, v.DESIG, v.ST_CD, v.ST_RAW, v.ST_NAME_RAW, v.MARKS, v.MAX_MARKS, p.HAS_D2
from v left join p on p.SID = v.SID;

grant ownership on view V2RETAIL.PULSE.V_CM_VISIT to role DATA_PLATFORM_ADMIN copy current grants;
grant select on view V2RETAIL.PULSE.V_CM_VISIT to role PULSE_SVC_ROLE;

-- Checks (the retail app, Dec-2026 to 23-Dec: DAY 1 176 submitted, 148 with a store code; DAY 2 120, 99 with a store code;
-- DAY 1 average marks 66.1 % of 131, DAY 2 60.9 % of 175; 111 DAY 1 visits with their DAY 2)
-- select DAY_NO, count(*), count(ST_CD), round(avg(MARKS / nullif(MAX_MARKS, 0)) * 100, 1), min(MAX_MARKS), max(MAX_MARKS), count_if(HAS_D2)
-- from V2RETAIL.PULSE.V_CM_VISIT where REPORT_DATE >= '2026-12-01' group by 1 order by 1;
-- select max(REPORT_DATE), max(SUBMITTED_AT_IST) from V2RETAIL.PULSE.V_CM_VISIT;

-- =====================================================================================
-- ROLLBACK (nothing else reads this view; the V2Pulse card / report then show "could not be read")
-- =====================================================================================
-- drop view if exists V2RETAIL.PULSE.V_CM_VISIT;
