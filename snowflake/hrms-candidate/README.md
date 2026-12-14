# HRMS candidate + geo-attendance approval -> Snowflake (14-Dec-2026)

Loaded by the daily HRMS sync (06:00 IST, `\DataCenter.v2rd.com\Python\hrms-sync`, not in this repo) as
masters (full refresh). Entries added to its `tables.json` (backup `tables.json.bak-20261214`):

| HRMS source | Snowflake target |
|---|---|
| dbo.Candidate | V2RETAIL.BRONZE.HRMS_CANDIDATE |
| dbo.tblNewCandidateApproval | V2RETAIL.BRONZE.HRMS_CANDIDATE_APPROVAL |
| dbo.GeoAttendanceApproval | V2RETAIL.BRONZE.HRMS_GEO_ATTENDANCE_APPROVAL |

The sync reads every source column but loads only the columns the target table has. HRMS_CANDIDATE is created
WITHOUT the sensitive columns (Aadhaar, PAN, UAN, bank name / account / IFSC, present + permanent address, father /
mother / husband name, family members, previous-company reference contacts), so they never reach Snowflake. The run
log shows a SCHEMA_DRIFT warning for them every day - expected.

The target tables must exist before the sync runs, with `select, insert, delete` granted to HRMS_SYNC_ROLE
(the SQL here does both). First load 14-Dec-2026: 66,214 / 66,192 / 99,440 rows.
