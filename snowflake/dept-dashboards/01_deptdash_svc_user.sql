-- =============================================================================================
-- 01_deptdash_svc_user.sql  (15-Dec-2026)
--
-- Service login for the share-folder copier (sync_dept_dashboards.py), which loads the
-- ADMIN / BD / NSO / PROJECT / PROJECT PLANNING dashboard Excels into BRONZE.DEPT_DASHBOARD_RAW.
-- It used Pratham's personal login; this replaces it.
--
-- DEPTDASH_SVC : TYPE = SERVICE, no password (key-pair only, cannot sign in to the web UI).
--                Private key stays on the machine that runs the copier, never in git.
-- DEPTDASH_LOADER : only what the copier does -
--   * read + add rows in DEPT_DASHBOARD_RAW and DEPT_DASHBOARD_FILES (no update / delete)
--   * create its TEMPORARY staging table DEPT_DASHBOARD_STG (needs CREATE TABLE on BRONZE)
--   * use WH_SAP_LOAD (the script's choice) or COMPUTE_WH (its fallback)
-- =============================================================================================

use role securityadmin;

create role if not exists DEPTDASH_LOADER
  comment = 'Share-folder copier (sync_dept_dashboards.py): append to BRONZE.DEPT_DASHBOARD_RAW / _FILES only.';
grant role DEPTDASH_LOADER to role SYSADMIN;

grant usage on database V2RETAIL to role DEPTDASH_LOADER;
grant usage on schema V2RETAIL.BRONZE to role DEPTDASH_LOADER;
grant create table on schema V2RETAIL.BRONZE to role DEPTDASH_LOADER;   -- temporary staging table
grant select, insert on table V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW to role DEPTDASH_LOADER;
grant select, insert on table V2RETAIL.BRONZE.DEPT_DASHBOARD_FILES to role DEPTDASH_LOADER;
grant usage on warehouse WH_SAP_LOAD to role DEPTDASH_LOADER;
grant usage on warehouse COMPUTE_WH to role DEPTDASH_LOADER;

use role useradmin;

create user if not exists DEPTDASH_SVC
  type = service
  rsa_public_key = '<public key body from deptdash_svc_rsa.pub>'
  default_role = DEPTDASH_LOADER
  default_warehouse = WH_SAP_LOAD
  default_namespace = V2RETAIL.BRONZE
  comment = 'Share-folder copier (sync_dept_dashboards.py). Key-pair only. Replaces PRATHAM personal login (15-Dec-2026).';

use role securityadmin;
grant role DEPTDASH_LOADER to user DEPTDASH_SVC;
