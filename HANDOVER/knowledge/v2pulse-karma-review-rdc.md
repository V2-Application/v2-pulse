# SCM: NEW-KARMA REVIEW-RPT as it is (krvw)

14-Dec-2026. Page `/karma-review-report`, library SCM (dept:WAREHOUSE) > RDC-OPS > 10 COMMANDMENTS > YES/NO, one link per sheet
(One liner = HO-DEPT-SUMMARY, Detailed = Employee Report, Detailed Report).

User's ask (Rohit Singh, V55619): the `NEW-KARMA REVIEW-RPT-<date>.xlsb` workbook "as it is" in that folder, "same format and colour
combination", data "daily sync with snowflake at 8 am ist", and "only build yes-no report, don't change any report".

## How it works
- Layout: `pulse/modules/krvw_spec.json`, made by `tools/krvw/build_krvw_spec.py <workbook saved as .xlsx>`. The same column map
  writes `deploy/krvw_build.sql`, so the spec's C-columns and the SQL's always match. Header fills, grouped headings and the
  columns Excel hides come from the workbook. The narrow yellow spacer columns of Employee Report are left out.
- Data (Snowflake, `deploy/krvw_build.sql`, run as DATA_PLATFORM_ADMIN):
  - `PULSE.KRVW_EMP`: `PULSE.V_BI_KARMA_REVIEW` (SP_BUILD_KARMA_REVIEW_EMP, the workbook's own employee list) at its latest REPORT_DATE.
  - `PULSE.KRVW_SUMMARY`: the workbook's COUNTIFS rebuilt in SQL over the LOC = 'RH01' employees, TOTAL row first.
  - `PULSE.KRVW_DETAIL`: `PULSE.KYND_DETAIL` lines of those employees from the 1st of the month to the report date.
  - `KRVW_META` (AS_OF, MTD_FROM, MTD_DAYS, BUILT_AT) and dated copies `*_H` (62 days) for the date picker.
  - `PULSE.SP_KRVW_BUILD()`, task `PULSE.TASK_KRVW_DAILY` at 07:15 IST.
- Code: `pulse/modules/krvw.py` (its own Pack; places its links itself because the folder name "YES/NO" holds a "/", which
  `sopchk.Pack.seed` treats as a path separator), `pulse/krvw/index.html`, router + page route in `app.py`, seed call after
  `sopchk.seed` in `hero_catalog.py`. No existing pack or report was changed.

## Open / traps
- Not in Snowflake: TASK-TYPE (Detailed Report, not in KYND_DETAIL), Projects count, RPT-MANAGER-ECODE and YES/NO TD (Employee
  Report; hidden in the workbook anyway). Left out of the page.
- The page's TOTAL row uses the theme's total colour; the workbook's #ADB9CA is used in the .xlsx export only (spec "xlsx.tot").
- Schedule: asked for 08:00 IST, moved to 07:15 IST by the user (V2Pulse rule: every report rebuilt before 07:30 IST).
- The SQL was written without Snowflake access (no v2 MCP on this PC): run each SELECT with LIMIT first. Column names of
  V_BI_KARMA_REVIEW come from the live karma_review dataset definition; KYND_DETAIL C-columns from kynd_spec.json.
