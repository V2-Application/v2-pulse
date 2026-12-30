-- =====================================================================================
-- SRM VENDOR KYC -> Snowflake (run in Snowflake as DATA_PLATFORM_ADMIN). 30-Dec-2026.
--
-- For the V2Pulse report VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE (B&M > T&A > VENDOR MANAGEMENT):
-- vendor code / name and the MAJ CATs each vendor is assigned in SRM, and their monthly V2 capacity.
--
-- NOTHING is created in the SRM (Supabase v2srm) database. The SRM edge function push-srm-reports-to-snowflake
-- (v52, copy at snowflake/sampling-productivity/push-srm-reports-to-snowflake/) reads two existing tables
-- read-only with its service_role client and lands them here, lanes vkyc / vkyc_line, companions of `pp`
-- (cron push-srm-pp-to-snowflake, 07:30 / 10:30 / 13:30 / 16:30 IST). Both REPLACE their table on every run.
--   public.vendor_kyc       (code, name, status, capacities, machines - no contact / licence / video) -> SRM_VENDOR_KYC
--   public.vendor_kyc_line  (vendor x MAJ CAT, 12 monthly qty / machines for Jan-Dec 2027)            -> SRM_VENDOR_KYC_LINE
-- Column order = SNAPSHOT_DATE, the lane's cols in SPEC order, LOADED_AT (the function's _LOAD twin is created LIKE these).
-- =====================================================================================

create table if not exists V2RETAIL.BRONZE.SRM_VENDOR_KYC (
  SNAPSHOT_DATE    DATE,
  KYC_ID           VARCHAR,
  VENDOR_CODE      VARCHAR,
  VENDOR_NAME      VARCHAR,
  STATUS           VARCHAR,
  TOTAL_CAPACITY   NUMBER,
  V2_CAPACITY      NUMBER,
  TOTAL_MACHINES   NUMBER,
  V2_MACHINES      NUMBER,
  V2_MACHINES_12M  NUMBER,
  QC_DONE          BOOLEAN,
  SUBMITTED_AT     TIMESTAMP_TZ,
  CREATED_AT       TIMESTAMP_TZ,
  UPDATED_AT       TIMESTAMP_TZ,
  LOADED_AT        TIMESTAMP_NTZ
)
comment = 'SRM portal vendor KYC (public.vendor_kyc): one row per vendor, V2_CAPACITY = the vendor''s monthly capacity for V2 (pcs). Latest copy, edge fn push-srm-reports-to-snowflake lane vkyc (replaced on every run). Dec-2026, V2Pulse VENDOR MANAGEMENT report.';

create table if not exists V2RETAIL.BRONZE.SRM_VENDOR_KYC_LINE (
  SNAPSHOT_DATE         DATE,
  LINE_ID               VARCHAR,
  KYC_ID                VARCHAR,
  VENDOR_CODE           VARCHAR,
  SORT                  NUMBER,
  MAJOR_CATEGORY        VARCHAR,
  VENDOR_COMMIT_QTY     NUMBER,
  MACHINES_ALLOTTED_V2  NUMBER,
  PLAN_QTY              VARCHAR,
  PLAN_MACH             VARCHAR,
  SUBDIV_APPROVED_AT    TIMESTAMP_TZ,
  UPDATED_AT            TIMESTAMP_TZ,
  LOADED_AT             TIMESTAMP_NTZ
)
comment = 'SRM portal vendor KYC lines (public.vendor_kyc_line): one row per vendor x assigned MAJ CAT; PLAN_QTY / PLAN_MACH = JSON array text of 12 monthly values, Jan..Dec 2027 (index 0 = Jan-27). Latest copy, edge fn lane vkyc_line.';

grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_VENDOR_KYC to role SRM_PUSH_RW;
grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_VENDOR_KYC_LINE to role SRM_PUSH_RW;
