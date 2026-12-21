-- =====================================================================================
-- STAFF DRESS (V2Pulse report /ro-card/sdress + Retail Ops Dashboard card "STAFF DRESS"), 21-Dec-2026
-- Shared by local, dev and live: takes effect for every app at once. Run as ACCOUNTADMIN; owned by DATA_PLATFORM_ADMIN.
--
-- Flow: retail app (Supabase) Karma checklist "DAILY ATTENDANCE SUMMURY" (one submission per store per day, filled by the store)
--       -> Snowflake V2RETAIL.RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV (the existing daily Karma copy, also read by the HR Dashboard)
--       -> these PULSE views -> V2Pulse (PULSE_SVC_ROLE reads the PULSE schema only).
-- User (21-Dec-2026): a view on the existing Karma copy, no second copy procedure.
--
-- The staff dress questions were added to the checklist on 23-Nov-2026 (nothing before). Answers are typed text: a number is read
-- with try_to_number ("No", "NA", "." -> blank). When a store sent more than one submission for a day, the last one counts.
-- =====================================================================================

-- 1. One row per store x day: the dress figures of that day's submission + who filled it ---------------------------------------
create or replace view V2RETAIL.PULSE.V_STAFF_DRESS_DAY
  comment = 'Staff Dress (V2Pulse): per store x day the staff dress answers of the retail app Karma checklist DAILY ATTENDANCE SUMMURY (RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV, submitted, from 23-Nov-2026 when the questions were added); the last submission of the day counts. UNIF_BGT = AS PER HIERARCHY TTL UNIFORM BGT (2 FOR EACH STAFF), DRESS_AVL = TTL DRESS AVAILABLE, PRES = TD ACT (TODAY PRESENT STAFF), IN_UNIF / WO_UNIF = TD STAFF IN / WITHOUT UNIFORM, MG_* = management uniform BGT / ACT / in uniform today. 21-Dec-2026.'
as
with a as (
  select upper(trim(STORE_CODE)) ST, REPORT_DATE D, SUBMISSION_ID SID, SUBMITTED_AT SA, upper(trim(QUESTION_TEXT)) Q, trim(ANSWER_VALUE) V
  from V2RETAIL.RETAIL_HUB.RPT_KARMA_SUBMISSIONS_MV
  where PROCESS_NAME ilike 'DAILY ATTENDANCE SUMM%' and STATUS = 'submitted' and REPORT_DATE >= '2026-11-23'
    and nullif(trim(STORE_CODE), '') is not null
), s as (   -- the last submission of each store x day
  select ST, D, SID, max(SA) SA from a group by 1, 2, 3
  qualify row_number() over (partition by ST, D order by max(SA) desc, SID desc) = 1
)
select s.ST ST_CD, s.D REPORT_DATE, convert_timezone('Asia/Kolkata', s.SA)::timestamp_ntz SUBMITTED_AT_IST,
       max(iff(a.Q = 'FILLED EMP E-CODE', upper(a.V), null)) FILLED_ECODE,
       max(iff(a.Q = 'EMPLOYEE NAME', upper(a.V), null)) FILLED_NAME,
       max(iff(a.Q = 'EMPLOYEE DESIG', upper(a.V), null)) FILLED_DESIG,
       max(iff(a.Q = 'TD BGT (AS PER DUTY ROSTER)', try_to_number(a.V), null)) TD_BGT,
       max(iff(a.Q = 'TD ACT (TODAY PRESENT STAFF)', try_to_number(a.V), null)) PRES,
       max(iff(a.Q = 'AS PER HIERARCHY TTL UNIFORM BGT (2 FOR EACH STAFF)', try_to_number(a.V), null)) UNIF_BGT,
       max(iff(a.Q = 'TTL DRESS AVAILABLE', try_to_number(a.V), null)) DRESS_AVL,
       max(iff(a.Q = 'TD STAFF IN UNIFORM', try_to_number(a.V), null)) IN_UNIF,
       max(iff(a.Q = 'TD STAFF WITHOUT UNIFORM', try_to_number(a.V), null)) WO_UNIF,
       max(iff(a.Q = 'TTL MANAGEMENT UNIFORM BGT', try_to_number(a.V), null)) MG_UNIF_BGT,
       max(iff(a.Q = 'TTL MANAGEMENT UNIFORM ACT', try_to_number(a.V), null)) MG_UNIF_ACT,
       max(iff(a.Q = 'TD TTL MANAGEMENT IN UNIFORM', try_to_number(a.V), null)) MG_IN_UNIF
from s join a on a.ST = s.ST and a.D = s.D and a.SID = s.SID
group by 1, 2, 3;

-- 2. The same with the store hierarchy: active stores of the MRST one liner's latest day ----------------------------------------
create or replace view V2RETAIL.PULSE.V_STAFF_DRESS
  comment = 'Staff Dress (V2Pulse): PULSE.V_STAFF_DRESS_DAY with the store hierarchy of PULSE.V_BI_MRST_ONE_LINER (latest AS_OF; territory = zone code prefix T1 / T2), active stores only (PULSE.V_HR_RETAIL_ONE_LINER ST_STATUS ACTIVE, as the Retail Ops Dashboard). 21-Dec-2026.'
as
with m as (
  select upper(trim(ST_CD)) ST_CD, max(ST_NM) ST_NM, max(STATE) STATE, max(upper(trim(ZONE_CODE))) ZONE_CODE, max(upper(trim(CLUSTER_CODE))) CLUSTER_CODE
  from V2RETAIL.PULSE.V_BI_MRST_ONE_LINER
  where AS_OF = (select max(AS_OF) from V2RETAIL.PULSE.V_BI_MRST_ONE_LINER)
  group by 1
), act as (
  select upper(trim(ST_CD)) ST_CD from V2RETAIL.PULSE.V_HR_RETAIL_ONE_LINER group by 1 having max(upper(trim(ST_STATUS))) = 'ACTIVE'
)
select iff(regexp_like(m.ZONE_CODE, '^T[0-9]+-.*'), split_part(m.ZONE_CODE, '-', 1), null) TERRITORY, m.ZONE_CODE ZONE, m.CLUSTER_CODE CLUSTER,
       m.STATE, m.ST_NM, d.*
from V2RETAIL.PULSE.V_STAFF_DRESS_DAY d
join m on m.ST_CD = d.ST_CD
join act on act.ST_CD = d.ST_CD;

grant ownership on view V2RETAIL.PULSE.V_STAFF_DRESS_DAY to role DATA_PLATFORM_ADMIN copy current grants;
grant ownership on view V2RETAIL.PULSE.V_STAFF_DRESS to role DATA_PLATFORM_ADMIN copy current grants;
grant select on view V2RETAIL.PULSE.V_STAFF_DRESS_DAY to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_STAFF_DRESS to role PULSE_SVC_ROLE;

-- 3. Checks ---------------------------------------------------------------------------------------------------------------------
-- Same as the retail app on 20-Dec-2026 (376 submitted): UNIF_BGT 11,345 / DRESS_AVL 8,229 / PRES 9,086 / IN_UNIF 6,690 / WO_UNIF 1,496 /
-- MG_UNIF_BGT 2,011 / MG_UNIF_ACT 708 / MG_IN_UNIF 622 (small differences where a store sent two submissions that day).
-- select count(*), sum(UNIF_BGT), sum(DRESS_AVL), sum(PRES), sum(IN_UNIF), sum(WO_UNIF), sum(MG_UNIF_BGT), sum(MG_UNIF_ACT), sum(MG_IN_UNIF)
-- from V2RETAIL.PULSE.V_STAFF_DRESS_DAY where REPORT_DATE = '2026-12-20';

-- =====================================================================================
-- ROLLBACK (nothing else reads these views; the V2Pulse card / report then show "could not be read")
-- =====================================================================================
-- drop view if exists V2RETAIL.PULSE.V_STAFF_DRESS;
-- drop view if exists V2RETAIL.PULSE.V_STAFF_DRESS_DAY;
