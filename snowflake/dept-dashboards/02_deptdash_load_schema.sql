-- Staging schema for the dept-dashboard copier (DEPTDASH_SVC / DEPTDASH_LOADER).
-- Why: BRONZE has a future grant that hands OWNERSHIP of every new table to DATA_PLATFORM_ADMIN.
-- The copier's session temp table DEPT_DASHBOARD_STG was therefore taken away from DEPTDASH_LOADER the
-- moment it was created ("does not exist or not authorized"). Pratham ran as DATA_PLATFORM_ADMIN, so he never hit it.
-- Fix: the temp table lives in this schema, which has no ownership rule; the data still lands in BRONZE.

use role accountadmin;
use secondary roles none;

create schema if not exists V2RETAIL.DEPTDASH_LOAD
  comment = 'Session temp staging for the dept-dashboard share copier (DEPTDASH_SVC). Holds no permanent data.';
grant ownership on schema V2RETAIL.DEPTDASH_LOAD to role DATA_PLATFORM_ADMIN copy current grants;

use role securityadmin;
grant usage on schema V2RETAIL.DEPTDASH_LOAD to role DEPTDASH_LOADER;
grant create temporary table on schema V2RETAIL.DEPTDASH_LOAD to role DEPTDASH_LOADER;

-- BRONZE create-table right was only there for the staging table; no longer needed.
revoke create table on schema V2RETAIL.BRONZE from role DEPTDASH_LOADER;
