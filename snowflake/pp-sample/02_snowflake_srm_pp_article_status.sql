-- =====================================================================================
-- PP SAMPLE -> Snowflake, step 2 of 3 (run in Snowflake as DATA_PLATFORM_ADMIN)
--
-- Landing table for edge function push-srm-reports-to-snowflake lane `pp`.
-- Snapshot-append like every SRM lane: one SNAPSHOT_DATE (IST) per day, today's rows replaced
-- on each run, history kept. Column order = SNAPSHOT_DATE, the lane's cols in SPEC order,
-- LOADED_AT (the function inserts by name, and its _LOAD twin is created LIKE this table).
--
-- Grants: SRM_PUSH_RW (the push role, user SRM_SVC) gets the same privileges it holds on
-- BRONZE.SRM_PRESENTATIONS. Without them the lane fails with "insufficient privileges".
-- =====================================================================================

create table if not exists V2RETAIL.BRONZE.SRM_PP_ARTICLE_STATUS (
  SNAPSHOT_DATE        DATE,
  PO_NUMBER            VARCHAR,
  ART12                VARCHAR,
  ART10                VARCHAR,
  GEN_ART              VARCHAR,
  VENDOR_CODE          VARCHAR,
  VENDOR_NAME          VARCHAR,
  VENDOR_CITY          VARCHAR,
  COLOR_CODE           VARCHAR,
  COLOR_NAME           VARCHAR,
  VENDOR_DESIGN_NO     VARCHAR,
  ARTICLE_DESC         VARCHAR,
  QTY                  NUMBER(20,3),
  DIVISION             VARCHAR,
  SUB_DIVISION         VARCHAR,
  MAJOR_CATEGORY       VARCHAR,
  GRC_DEL_DT_RAW       VARCHAR,
  DELIVERY_DATE_RAW    VARCHAR,
  ZCURRENT_PROCESS     VARCHAR,
  ARTICLE_STATUS       VARCHAR,
  TAB_STATUS           VARCHAR,
  IS_DRAFT             BOOLEAN,
  STATUS_SOURCE        VARCHAR,
  INSPECTION_DECISION  VARCHAR,
  INSPECTED_AT         TIMESTAMP_TZ,
  INSPECTOR_NAME       VARCHAR,
  INSPECTION_COMMENTS  VARCHAR,
  RECEIVED_AT          TIMESTAMP_TZ,
  RECEIVED_BY          VARCHAR,
  PP_SENT_AT           TIMESTAMP_TZ,
  PP_APPROVED_AT       TIMESTAMP_TZ,
  DAYS_PENDING         NUMBER,
  REJECTION_REMARKS    VARCHAR,
  HOLD_REMARKS         VARCHAR,
  APPROVAL_REMARKS     VARCHAR,
  LATEST_REMARK        VARCHAR,
  LATEST_REMARK_BY     VARCHAR,
  LATEST_REMARK_AT     TIMESTAMP_TZ,
  LOADED_AT            TIMESTAMP_NTZ
)
comment = 'SRM PP Sample (Operations > PP Sample) per PO x article daily snapshot (IST SNAPSHOT_DATE), pushed by Supabase v2srm edge fn push-srm-reports-to-snowflake lane pp from RPC export_pp_article_status_v1. TAB_STATUS = portal tab (NOT_SENT/RECEIVED_BY_V2/APPROVED/REJECTED/ON_HOLD), IS_DRAFT = Drafts tab. Added Dec-2026 for V2Pulse PP SAMPLE reports.';

grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_PP_ARTICLE_STATUS to role SRM_PUSH_RW;

-- V2Pulse reads the latest snapshot through this view.
create or replace view V2RETAIL.PULSE.V_SRM_PP_ARTICLE_STATUS as
select *
from V2RETAIL.BRONZE.SRM_PP_ARTICLE_STATUS
where SNAPSHOT_DATE = (select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_PP_ARTICLE_STATUS);

-- Check after the first push (should equal the portal's PP Sample tab counts that morning):
-- select TAB_STATUS, count(distinct PO_NUMBER) POS, count(*) ARTS,
--        count(iff(IS_DRAFT, 1, null)) DRAFT_ARTS
-- from V2RETAIL.PULSE.V_SRM_PP_ARTICLE_STATUS group by 1 order by 1;
