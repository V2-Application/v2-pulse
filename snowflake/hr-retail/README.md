# HR RETAIL store one-liner

The **HR RETAIL** sheet of the Retail HR file `HR DASHBOARD ONE LINER <dd-mm-yyyy>.xlsb` (one row per store), rebuilt from the
V2 Parivar HRMS data that is synced daily into `V2RETAIL.BRONZE.HRMS_*`.

V2Pulse location: **Reports > Retail Support > 03-RETAIL HR > Dashboard > HR DASHBOARD ONE LINER - HR RETAIL (Detailed)**
(report `hr-retail-detailed`, a link to the Excel grid **/mis/hr-retail**, audience HR / EXEC / PLATFORM).

The grid (`pulse/modules/mis_hr_retail_explorer.py`, page entry `hr-retail` in `pulse/mis_ui/pages/stmj-explorer.js`) has the
Excel's sections and 3-row headings (BLOCK / SUB-BLOCK / column), one row per store in Detail, and the ZONE SUMMARY /
TERRITORY SUMMARY as the Tree's Zone and Territory rows. It reads `PULSE.HR_RETAIL_EXP`, a copy of the view reloaded by task
`TSK_HR_RETAIL_DAILY` at 07:45 and 13:45 IST (`02_hr_retail_exp_table_task.sql`). Its API is limited to HR / EXEC / PLATFORM
(`hr_only` in `pulse/modules/mis.py`).

The first version, a flat table report `hr-retail-one-liner` (`deploy/add_hr_retail_report.sql`), is kept but no longer filed in
the folder (`deploy/add_hr_retail_detailed.sql` takes it out).

| File | What it does |
|---|---|
| `build_view.py` | Generates `01_v_hr_retail_one_liner.sql`. Column definitions are in its docstring. |
| `01_v_hr_retail_one_liner.sql` | Creates `V2RETAIL.PULSE.V_HR_RETAIL_ONE_LINER` (run as `DATA_PLATFORM_ADMIN`). |
| `build_report.py` | Generates `deploy/add_hr_retail_report.sql`. |
| `deploy/add_hr_retail_report.sql` / `.bat` | Adds the Dashboard folder, the query and the report in V2Pulse. Run after the view exists. |
| `02_hr_retail_exp_table_task.sql` | Table `PULSE.HR_RETAIL_EXP` + task `TSK_HR_RETAIL_DAILY` for the grid. |
| `deploy/add_hr_retail_detailed.sql` | Files the grid link (`/mis/hr-retail`) in the Dashboard folder; run once the code is deployed. |

Edit the generators and re-run them, never the generated `.sql`.

## Sources

| Columns | Source |
|---|---|
| Stores, status, open date, old/new | `GOLD.V_MIS_NAV_STORE_STATUS` (`ST_TYPE = 'STORE'`) |
| Territory / zone / region / cluster and heads | `RETAIL_HUB.STORE_HIERARCHY` |
| Location type | `GOLD.HR_LOCATION_TYPE_MAP` |
| Seat budget | `BRONZE.HRMS_BGTSEATS_MASTER` |
| Employees, KYC fields, joining | `BRONZE.HRMS_EMP_MASTER` (+ location, designation, department masters) |
| Attendance | `BRONZE.HRMS_ATTENDANCE` |
| Separation | `BRONZE.HRMS_EMP_ACTIVE_INACTIVE_HIST`, `BRONZE.HRMS_EMP_SEPARATION`, `DateOfLeft` |

## Blank columns (no source in Snowflake yet)

- **BGV TD / MTD** - the V2 Parivar candidate list (LP status = BGV) is not in the HRMS sync. Add the candidate table to the
  HRMS -> Snowflake job, then fill these from the LP approval status and date.
- RETAIL HR name, store area, handover ageing, store opening-date revision count, gap remark - kept by hand in the Excel.
- Other-location punching - punch devices (`HRMS_ATTENDANCE_PUNCH_LOCATION`) do not map to store codes reliably.

## First check against the Excel of 09-Dec-2026 (Active stores)

| | Excel | View |
|---|---|---|
| Active stores | 445 | 444 |
| Seat budget | 12,217 | 11,499 |
| Employees actual | 11,935 | 11,345 |
| Present TD (07-Dec) | 8,865 | 8,236 |
| Present MTD | 60,902 | 58,958 |
| Zone Z3 active stores | 33 | 33 |

The remaining gap is the employee base (which designations / departments the Excel counts); reconcile with Retail HR.
