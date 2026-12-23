# HRMS resignation checklist + NOC review tables (16-Dec-2026)

`create_tables.sql`: BRONZE.HRMS_RESIGN_CHECKLIST_MASTER, HRMS_RESIGN_CHECKLIST_RESPONSE,
HRMS_NOC_REVIEW_BATCH, HRMS_NOC_REVIEW_ITEM (select/insert/delete to HRMS_SYNC_ROLE), loaded by
the HRMS -> Snowflake sync (entries added to hrms-sync tables.json). First load 16-Dec 13:25:
6 / 131,538 / 7 / 5,540 rows. Used by 6.1.2 (`../hr-separation-gap/`).
