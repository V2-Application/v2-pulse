# SECOND ATTENDANCE REPORT (RDC)

Format: `SECOND ATTENDANCE REPORT DH24 2026-12-10.xlsx` (DC Ops Portal). Added 10-Dec-2026.

**Source:** `V2RETAIL.GOLD.DC_SECOND_ATTENDANCE_REPORT` (DC Ops `att_summary_report`; one row per date x site x process x role,
BGT / ACT / TD present x V2 / CONT / TTL + S/E). Loaded by `DHYANU_SVC`; on 10-Dec only DH24. DW01 / DK04 show up automatically once loaded.

Run order (role `DATA_PLATFORM_ADMIN`):

| File | Creates |
|---|---|
| `2026-12-10_sheet_views.sql` | `PULSE.V_DC_SECOND_ATT_SUMMARY`, `_PROCESS`, `_DETAIL` (the 3 sheets) |
| `2026-12-10_role_view.sql` | `PULSE.V_DC_SECOND_ATT_ROLE` (process x role, dashboard dataset `dc_second_att`) |
| `2026-12-10_one_report_view.sql` | `PULSE.V_DC_SECOND_ATT_ALL` (one report, `SECTION` A. ROLE-WISE / B. DEPARTMENT-WISE / C. PROCESS-WISE / D. DETAIL) |
| `2026-12-10_ROLLBACK.sql` | drops the views |

Rules: the portal line `NO HOME SECTION` (SORT_NO 999) is left out, as in the format. ABSENT = ACT - TD, ATT % = TD / ACT,
SHORT/EXCESS = BGT - TD (+ short, - excess), FILL % = ACT / BGT, STATUS Short / Excess / On Budget / No Data.

**V2Pulse** (configured through the admin API, no app code): Reports > WAREHOUSE > RDC-OPS > REPORTS > HR > RDC-ATTENDENCE-RPT
- `SECOND ATTENDANCE REPORT - Dashboard` - BI report `ca8021c1-5981-46c3-8b19-3a34df012a8b`, catalog `DC-SECOND-ATT-DASH`, dataset `dc_second_att`
- `SECOND ATTENDANCE REPORT` - master `dc-second-att-report`, catalog `DC-SECOND-ATT-RPT`
