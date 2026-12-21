-- =====================================================================================
-- SRM -> Snowflake push: restore write access for 4 broken lanes          (02-Dec-2026)
-- =====================================================================================
-- WHY
--   Edge function push-srm-reports-to-snowflake (Supabase project v2srm) lands SRM report
--   snapshots into V2RETAIL.BRONZE as user SRM_SVC / role SRM_PUSH_RW. On 11-Nov and 23-Nov
--   it moved to key-pair login, but SRM_PUSH_RW was never given access to these targets:
--     routing -> BRONZE.SRM_ROUTING_CURRENT_STATUS
--     fabric  -> BRONZE.SRM_FABRIC_ROUTING_PENDING
--     asn     -> BRONZE.SRM_ASN_READY  (+ BRONZE.SRM_ASN_PO_ENRICH, which reads SILVER.VW_PO_PENDING_NEW)
--     plant   -> BRONZE.SRM_PO_CHILD_SAP_PLANT
--   Every run since then fails with 002003 "does not exist or not authorized" for SRM_PUSH_RW.
--   Last good snapshot on all four: 2026-11-10.
--
-- WHAT THIS DOES
--   Only GRANTs. Same privilege set SRM_PUSH_RW already holds on its working targets
--   (SRM_TNA_REPORT, SRM_PPT_ROUTING_PENDING, ...). No table, row or view is changed or deleted.
--
-- WHO RUNS IT  (approved by Shubham, 02-Dec-2026 11:02)
--   PART A: the 5 BRONZE tables are owned by DATA_PLATFORM_ADMIN -> the table owner can run it.
--   PART B: schema SILVER is owned by ACCOUNTADMIN -> only ACCOUNTADMIN (Shubham) can run it.
--   Without PART B, routing/fabric/plant and the ASN rows still land; only the ASN
--   enrichment step (5 SAP columns in BRONZE.SRM_ASN_PO_ENRICH) keeps failing.
-- =====================================================================================

-- ===================== PART A: run as DATA_PLATFORM_ADMIN =====================
use role DATA_PLATFORM_ADMIN;

-- 0) Before: these should show no rows for SRM_PUSH_RW on the 5 tables
show grants on table V2RETAIL.BRONZE.SRM_ROUTING_CURRENT_STATUS;

-- 1) Write access on the 5 push targets (same set as the working lanes)
grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_ROUTING_CURRENT_STATUS to role SRM_PUSH_RW;
grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_FABRIC_ROUTING_PENDING to role SRM_PUSH_RW;
grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_ASN_READY              to role SRM_PUSH_RW;
grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_ASN_PO_ENRICH          to role SRM_PUSH_RW;
grant select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_PO_CHILD_SAP_PLANT     to role SRM_PUSH_RW;

-- ===================== PART B: run as ACCOUNTADMIN (Shubham) =====================
use role ACCOUNTADMIN;

-- 2) Read access the ASN lane's enrichment step needs (it joins SAP pending POs)
grant usage  on schema V2RETAIL.SILVER                  to role SRM_PUSH_RW;
grant select on view   V2RETAIL.SILVER.VW_PO_PENDING_NEW to role SRM_PUSH_RW;

-- 3) After: confirm the grants
show grants to role SRM_PUSH_RW;

-- 4) Next day (after the 07:00 IST push), each of these should show today's IST date:
-- select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_ROUTING_CURRENT_STATUS;
-- select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_FABRIC_ROUTING_PENDING;
-- select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_ASN_READY;
-- select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_ASN_PO_ENRICH;
-- select max(SNAPSHOT_DATE) from V2RETAIL.BRONZE.SRM_PO_CHILD_SAP_PLANT;
-- select REPORT, STATUS, MESSAGE from V2RETAIL.SRM_OPS.LOAD_LOG where SNAPSHOT_DATE = current_date() order by REPORT;

-- ROLLBACK (only if needed): revoke the same privileges
-- revoke select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_ROUTING_CURRENT_STATUS from role SRM_PUSH_RW;
-- revoke select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_FABRIC_ROUTING_PENDING from role SRM_PUSH_RW;
-- revoke select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_ASN_READY              from role SRM_PUSH_RW;
-- revoke select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_ASN_PO_ENRICH          from role SRM_PUSH_RW;
-- revoke select, insert, update, delete, truncate on table V2RETAIL.BRONZE.SRM_PO_CHILD_SAP_PLANT     from role SRM_PUSH_RW;
-- revoke select on view V2RETAIL.SILVER.VW_PO_PENDING_NEW from role SRM_PUSH_RW;
-- revoke usage  on schema V2RETAIL.SILVER from role SRM_PUSH_RW;
