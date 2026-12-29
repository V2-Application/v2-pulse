-- L & D > LMS ASSESSMENT ANSWERS (pulse/modules/lnd.py, page /lms-assessment-answers).
-- Live views in V2RETAIL.PULSE over V2RETAIL.RETAIL_HUB."RPT_LMS_ASSESSMENT_ANSWERS_MV" (one row per attempt per question, loaded by
-- the nightly LMS sync ~04:00 IST). Pulse's login (PULSE_SVC_ROLE) reads the PULSE schema only, so it reads these views; the views
-- run with their owner's rights, so the role needs no grant on RETAIL_HUB. Run once, after the table exists. Safe to run again.
--
-- Read as: an attempt is PASS when RESULT starts with PASS, FAIL when it starts with FAIL; an answer is CORRECT when ANSWER_STATUS
-- is CORRECT, anything else (wrong, skipped, blank) is NOT CORRECT. PASS % and NOT CORRECT % are fractions (1 = 100 %).
use role ACCOUNTADMIN;
use schema V2RETAIL.PULSE;

-- one row per attempt
create or replace view V2RETAIL.PULSE.LMSA_ATT as
select ATTEMPT_ID,
       any_value(EMPLOYEE_ID) EMPLOYEE_ID, any_value(EMPLOYEE_NAME) EMPLOYEE_NAME, any_value(DEPARTMENT) DEPARTMENT,
       any_value(DESIGNATION) DESIGNATION, any_value(STORE_CODE) STORE_CODE,
       any_value(ASSESSMENT_TYPE) ASSESSMENT_TYPE, any_value(ASSESSMENT_ID) ASSESSMENT_ID, any_value(ASSESSMENT_TITLE) ASSESSMENT_TITLE,
       max(ATTEMPTED_AT) ATTEMPTED_AT, max(try_to_double(to_varchar(SCORE_PERCENT))) SCORE_PERCENT,
       iff(upper(trim(to_varchar(any_value(RESULT)))) like 'PASS%', 1, 0) IS_PASS,
       iff(upper(trim(to_varchar(any_value(RESULT)))) like 'FAIL%', 1, 0) IS_FAIL
from V2RETAIL.RETAIL_HUB."RPT_LMS_ASSESSMENT_ANSWERS_MV"
group by ATTEMPT_ID;

-- EMP WISE
create or replace view V2RETAIL.PULSE.LMSA_EMP as
select row_number() over (order by grouping(EMPLOYEE_ID) desc, max(EMPLOYEE_NAME), EMPLOYEE_ID) ROW_NO,
       case when grouping(EMPLOYEE_ID) = 1 then 'TOTAL' else to_varchar(EMPLOYEE_ID) end C001,
       case when grouping(EMPLOYEE_ID) = 0 then max(EMPLOYEE_NAME) end C002,
       case when grouping(EMPLOYEE_ID) = 0 then max(DEPARTMENT) end C003,
       case when grouping(EMPLOYEE_ID) = 0 then max(DESIGNATION) end C004,
       case when grouping(EMPLOYEE_ID) = 0 then max(to_varchar(STORE_CODE)) end C005,
       count(distinct ASSESSMENT_ID) C006, count(*) C007, sum(IS_PASS) C008, sum(IS_FAIL) C009,
       round(div0(sum(IS_PASS), count(*)), 4) C010, round(avg(SCORE_PERCENT), 1) C011,
       to_varchar(max(ATTEMPTED_AT), 'YYYY-MM-DD HH24:MI') C012
from V2RETAIL.PULSE.LMSA_ATT group by grouping sets ((EMPLOYEE_ID), ());

-- ASSESSMENT WISE
create or replace view V2RETAIL.PULSE.LMSA_ASMT as
with q as (select ASSESSMENT_ID, count(distinct QUESTION_ID) N from V2RETAIL.RETAIL_HUB."RPT_LMS_ASSESSMENT_ANSWERS_MV" group by 1),
     a as (select ASSESSMENT_ID, max(ASSESSMENT_TYPE) TYP, max(ASSESSMENT_TITLE) TITLE, count(distinct EMPLOYEE_ID) LEARNERS,
                  count(*) ATT, sum(IS_PASS) P, sum(IS_FAIL) F, round(avg(SCORE_PERCENT), 1) SC, max(ATTEMPTED_AT) LAST_AT
           from V2RETAIL.PULSE.LMSA_ATT group by 1),
     t as (select count(distinct EMPLOYEE_ID) LEARNERS, count(*) ATT, sum(IS_PASS) P, sum(IS_FAIL) F, round(avg(SCORE_PERCENT), 1) SC,
                  max(ATTEMPTED_AT) LAST_AT from V2RETAIL.PULSE.LMSA_ATT)
select 0 ROW_NO, 'TOTAL' C001, null C002, null C003, (select sum(N) from q) C004, LEARNERS C005, ATT C006, P C007, F C008,
       round(div0(P, ATT), 4) C009, SC C010, to_varchar(LAST_AT, 'YYYY-MM-DD HH24:MI') C011
from t
union all
select row_number() over (order by a.TYP, a.TITLE, a.ASSESSMENT_ID), a.TYP, to_varchar(a.ASSESSMENT_ID), a.TITLE, q.N, a.LEARNERS, a.ATT,
       a.P, a.F, round(div0(a.P, a.ATT), 4), a.SC, to_varchar(a.LAST_AT, 'YYYY-MM-DD HH24:MI')
from a left join q on q.ASSESSMENT_ID = a.ASSESSMENT_ID;

-- QUESTION WISE
create or replace view V2RETAIL.PULSE.LMSA_QUES as
with b as (select ASSESSMENT_ID, QUESTION_ID, max(ASSESSMENT_TYPE) TYP, max(ASSESSMENT_TITLE) TITLE, min(QUESTION_NO) QNO,
                  max(QUESTION) Q, max(CORRECT_ANSWER) CA, count(*) ASKED,
                  count_if(upper(trim(to_varchar(ANSWER_STATUS))) = 'CORRECT') OK
           from V2RETAIL.RETAIL_HUB."RPT_LMS_ASSESSMENT_ANSWERS_MV" group by 1, 2)
select 0 ROW_NO, 'TOTAL' C001, null C002, null C003, null C004, null C005, sum(ASKED) C006, sum(OK) C007, sum(ASKED) - sum(OK) C008,
       round(div0(sum(ASKED) - sum(OK), sum(ASKED)), 4) C009
from b
union all
select row_number() over (order by TYP, TITLE, ASSESSMENT_ID, QNO, QUESTION_ID), TYP, TITLE, QNO, Q, to_varchar(CA), ASKED, OK, ASKED - OK,
       round(div0(ASKED - OK, ASKED), 4)
from b;

-- ANSWER DETAIL: every row of the table, every column as text (the page filters and sorts it in Snowflake)
create or replace view V2RETAIL.PULSE.LMSA_ANS as
select row_number() over (order by ATTEMPTED_AT desc, ATTEMPT_ID, QUESTION_NO) ROW_NO,
       to_varchar(EMPLOYEE_ID) C001, to_varchar(EMPLOYEE_NAME) C002, to_varchar(DEPARTMENT) C003, to_varchar(DESIGNATION) C004,
       to_varchar(STORE_CODE) C005, to_varchar(ASSESSMENT_TYPE) C006, to_varchar(ASSESSMENT_ID) C007, to_varchar(ASSESSMENT_TITLE) C008,
       to_varchar(ATTEMPT_ID) C009, to_varchar(ATTEMPT_NO) C010, to_varchar(ATTEMPTED_AT, 'YYYY-MM-DD HH24:MI') C011,
       to_varchar(ATTEMPTED_DATE) C012, to_varchar(SCORE_PERCENT) C013, to_varchar(RESULT) C014, to_varchar(QUESTION_NO) C015,
       to_varchar(QUESTION_ID) C016, to_varchar(QUESTION) C017, to_varchar(ANSWER_GIVEN) C018, to_varchar(CORRECT_ANSWER) C019,
       to_varchar(ANSWER_STATUS) C020, to_varchar(REFRESHED_AT, 'YYYY-MM-DD HH24:MI') C021
from V2RETAIL.RETAIL_HUB."RPT_LMS_ASSESSMENT_ANSWERS_MV";

-- the report date and the load time shown on the page (also the page's cache key: a new load shows at once)
create or replace view V2RETAIL.PULSE.LMSA_META as
select convert_timezone('Asia/Kolkata', current_timestamp())::date AS_OF,
       date_trunc(month, convert_timezone('Asia/Kolkata', current_timestamp())::date) MTD_FROM,
       day(convert_timezone('Asia/Kolkata', current_timestamp())::date) MTD_DAYS,
       max(REFRESHED_AT) BUILT_AT
from V2RETAIL.RETAIL_HUB."RPT_LMS_ASSESSMENT_ANSWERS_MV";

grant select on view V2RETAIL.PULSE.LMSA_ATT to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.LMSA_EMP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.LMSA_ASMT to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.LMSA_QUES to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.LMSA_ANS to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.LMSA_META to role PULSE_SVC_ROLE;

-- check
select (select count(*) from V2RETAIL.PULSE.LMSA_ANS) ANSWERS, (select count(*) - 1 from V2RETAIL.PULSE.LMSA_EMP) EMPLOYEES,
       (select count(*) - 1 from V2RETAIL.PULSE.LMSA_ASMT) ASSESSMENTS, (select count(*) - 1 from V2RETAIL.PULSE.LMSA_QUES) QUESTIONS,
       (select BUILT_AT from V2RETAIL.PULSE.LMSA_META) LOADED_AT;
