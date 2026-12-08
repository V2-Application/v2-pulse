-- Warehouse budget alerts (prepared 2026-11-02). Run as ACCOUNTADMIN in Snowsight.
-- Every warehouse already has a resource monitor; this only fixes who is told. No quota, threshold or
-- suspend setting is changed, so nothing here can stop a warehouse.
--
-- Traps (from Aug-2026):
--  * NOTIFY_USERS is refused for a user whose email is not VERIFIED (Snowsight > your profile > verify),
--    and the whole statement then fails - so each monitor has its own statement.
--  * Changing NOTIFY_USERS on its own does not touch the monitor's triggers.
use role ACCOUNTADMIN;

-- 1. RM_PULSE (PULSE_WH) currently notifies nobody: give it the same recipients as the other monitors.
alter resource monitor RM_PULSE set notify_users = (AKASHV2KART, SHUBHAM);

-- 2. Optional: add yourself to every monitor - only after NIKHIL_CHHOKRA's email is verified in Snowsight.
-- alter resource monitor RM_PULSE         set notify_users = (AKASHV2KART, SHUBHAM, NIKHIL_CHHOKRA);
-- alter resource monitor AKS_RM           set notify_users = (AKASHV2KART, SHUBHAM, NIKHIL_CHHOKRA);
-- alter resource monitor RM_CRM_INGEST    set notify_users = (AKASHV2KART, SHUBHAM, NIKHIL_CHHOKRA);
-- alter resource monitor RM_SAP_ADMIN     set notify_users = (AKASHV2KART, SHUBHAM, NIKHIL_CHHOKRA);
-- alter resource monitor RM_SAP_LOAD      set notify_users = (AKASHV2KART, SHUBHAM, NIKHIL_CHHOKRA);
-- alter resource monitor V2_MONTHLY_50    set notify_users = (AKASHV2KART, SHUBHAM, NIKHIL_CHHOKRA);
-- alter resource monitor V2_WH_MONITOR    set notify_users = (AKASHV2KART, SHUBHAM, NIKHIL_CHHOKRA);
-- alter resource monitor V2_ACCOUNT_BUDGET set notify_users = (AKASHV2KART, SHUBHAM, NIKHIL_CHHOKRA);

-- check: every monitor should list recipients
show resource monitors;
