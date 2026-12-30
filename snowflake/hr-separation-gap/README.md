# HR separation gap reports 6.1.x (16-Dec-2026)

Views on `PULSE.V_HR_SEPARATION_FULL` for the HR "6.1.x" separation gap formats. Output is an
Excel on the user's Desktop (format copied from the given 6.1.x file); **not added to V2Pulse**.

Common rules (agreed with the user): separations in FY 2026-27 (SEPARATION_DATE >= 2026-04-01,
SEPARATION_DATE = DOL else inactivated on), all separation types (shown in a SEPARATION TYPE
column), V-codes only. LOC_TYPE from `PULSE.HR_ONE_LINER_LOC_MAP` (else HRMS), SUB_DEPT from the
latest HRMS employee master row. STATS OLD/NEW, ATR and HR REMARKS are blank.

| Report | View | Rule | Rows 16-Dec |
|---|---|---|---|
| 6.1.8 SEPERATED BUT RESIGNATION MISSING | V_HR_SEP_RESIGNATION_MISSING | no resignation date | 10,786 |
| 6.1.7 SEPERATED BUT LAST PUNCH DT MISSING | V_HR_SEP_LAST_PUNCH_MISSING | no valid punch ever | 1,795 |
| 6.1.6 SEPERATED BUT FF PENDING | V_HR_SEP_FNF_PENDING_616 | FNF status not COMPLETED; ageing = today - separation | 2,269 |
| 6.1.4 LAST PUNCHING SHOWS AFTER SEPERATION | V_HR_SEP_PUNCH_AFTER_SEPARATION | last punch > separation date | 2,542 |
| 6.1.3 LAST PUNCH VS. SEPERATION HIGH AGEING GAP | V_HR_SEP_LPUNCH_VS_SEP_GAP | separation > last punch (even 1 day) | 857 |
| 6.1.2 SEPERATION DONE BUT NOC PENDING | V_HR_SEP_NOC_PENDING | checklist item 5 "No Dues form submitted" not Yes, or no checklist | 358 |
| 6.1.1 SEPERATION DONE AFTER 10 DAYS | V_HR_SEP_DONE_AFTER_10_DAYS | 6.1.3 rows with gap > 10 days | 309 |

6.1.2 needs the HRMS checklist / NOC tables in `../hrms-noc/` (added to the HRMS sync).
