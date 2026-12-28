# Admin file list for the copier (for review)

Prepared 28-Dec-2026. The 17 files in group 1 were added to the repo copy of `MASTER.xlsx` on 28-Dec-2026. **Not live:** the list on the copier PC and the V2Pulse reports have not been changed.

- V2Pulse has 33 Admin uploads. 29 have a newer file on the share; 4 masters have not been saved since they were uploaded.
- 7 files V2Pulse does not have were also found, so this list has 40 files.
- Not included: other Admin files on the share, such as rent, vendor, hub and solar.
- Copying alone does not update a V2Pulse report. Each report must also be switched to read the copied file.

| Group | Files | What is needed |
|---|---|---|
| 1. Ready now | 17 | Add the paths to the copier list |
| 2. New folder every month | 15 | Small copier change to find the newest month |
| 3. File name or week folder changes | 6 | Admin team keeps one fixed file, or a bigger copier change |
| 4. Old .xls format | 2 | Admin team saves as .xlsx, or a copier change |

All paths are inside this folder:

```
\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)
```

## 1. Ready now

| File | In V2Pulse | Saved on share | Path | Note |
|---|---|---|---|---|
| Servo master | 18-Nov | 24-Dec | `09-MASTER\1.10 SERVO MASTER\SERVO MASTER.xlsx` | 452 rows now, 262 in V2Pulse. Headings still swapped, so keep the V2Pulse correction |
| Store-wise AC details | 18-Nov | 22-Dec | `09-MASTER\1.1 AC MASTER\STORE WISE AC DETAILS.xlsx` |  |
| Light tracker | 10-Dec | 24-Dec | `09-MASTER\1.4 LIGHT MASTER\LIGHT TRACKER.xlsx` | Uploaded as LIGHT MASTER.xlsx |
| Panel master | missing | 24-Dec | `09-MASTER\1.8 PANEL MASTER\PANEL MASTER.xlsx` | New |
| Sensomatic master | missing | 29-Sep | `09-MASTER\1.12 SENSOMATIC-MASTER\SENSOMATIC MASTER.xlsx` | New |
| Lift (elevator) master | missing | 17-Nov | `09-MASTER\ELEVATOR MASTER RPT\ELEVATOR MASTER RPT.xlsx` | New |
| Air curtain master | 18-Nov | 13-Oct | `09-MASTER\1.13 AIR CURTAIN MASTER\AIR CURTAIN MASTER.xlsx` | Not saved since the upload |
| UPS master | 18-Nov | 01-Oct | `09-MASTER\1.15 UPS MASTER\UPS MASTER.xlsx` | Not saved since the upload |
| Electricity load master | 18-Nov | 01-Oct | `09-MASTER\1.11 ELECTRICITY MASTER\ELECTRICTY LOAD MASTER.xlsx` | Not saved since the upload |
| CCTV master | 18-Nov | 17-Nov | `09-MASTER\1.3 CCTV MASTER\PAN INDIA CCTV MASTER.xlsx` | Not saved since the upload |
| CCTV camera, NVR and DVR master | missing | 24-Dec | `09-MASTER\1.3 CCTV MASTER\PAN INDIA CCTV CAMERA,NVR  & DVR MASTER.xlsx` | New. Ask Admin if this replaces the CCTV master |
| DG issue gap | 18-Nov | 24-Dec | `03-GAP-REPORTS\1.02 DG GAP REPORT\04-DG ISSUE GAP REPORT\DG ISSUE GAP REPORT.xlsx` |  |
| Servo NW gap | missing | 24-Dec | `03-GAP-REPORTS\1.05- SERVO NW GAP REPORT\SERVO NW GAP REPORT\SERVO NW GAP REPORT.xlsx` | New |
| Panel NW gap | missing | 22-Dec | `03-GAP-REPORTS\1.09- PANEL NW GAP REPORT\PANEL NW GAP REPORT\PANEL NW GAP REPORT.xlsx` | New |
| Rental DG gap | missing | 28-Dec | `03-GAP-REPORTS\1.02 DG GAP REPORT\02-RENTAL DG RUNNING GAP REPORT\RENTAL DG GAP REPORT.xlsx` | New |
| Wet servicing tracker | 18-Nov | 26-Dec | `04-REPORTS\06 - AC TECH-REPORT\WET SERVICING TRACKER PAN INDIA '''.xlsx` |  |
| Payment dashboard | 18-Nov | 28-Dec | `04-REPORTS\04 - PO & PAYMENT\PAYMENT DASHBOARD.xlsb` | 2 sheets V2Pulse uses are gone: ADVANCE GIVEN TO AC, PENDING BILL |

Lines added to `MASTER.xlsx` (columns DEPARTMENT and DASHBOARD PATH):

```
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.10 SERVO MASTER\SERVO MASTER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.1 AC MASTER\STORE WISE AC DETAILS.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.4 LIGHT MASTER\LIGHT TRACKER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.8 PANEL MASTER\PANEL MASTER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.12 SENSOMATIC-MASTER\SENSOMATIC MASTER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\ELEVATOR MASTER RPT\ELEVATOR MASTER RPT.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.13 AIR CURTAIN MASTER\AIR CURTAIN MASTER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.15 UPS MASTER\UPS MASTER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.11 ELECTRICITY MASTER\ELECTRICTY LOAD MASTER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.3 CCTV MASTER\PAN INDIA CCTV MASTER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\09-MASTER\1.3 CCTV MASTER\PAN INDIA CCTV CAMERA,NVR  & DVR MASTER.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\03-GAP-REPORTS\1.02 DG GAP REPORT\04-DG ISSUE GAP REPORT\DG ISSUE GAP REPORT.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\03-GAP-REPORTS\1.05- SERVO NW GAP REPORT\SERVO NW GAP REPORT\SERVO NW GAP REPORT.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\03-GAP-REPORTS\1.09- PANEL NW GAP REPORT\PANEL NW GAP REPORT\PANEL NW GAP REPORT.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\03-GAP-REPORTS\1.02 DG GAP REPORT\02-RENTAL DG RUNNING GAP REPORT\RENTAL DG GAP REPORT.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\04-REPORTS\06 - AC TECH-REPORT\WET SERVICING TRACKER PAN INDIA '''.xlsx
ADMIN	\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)\04-REPORTS\04 - PO & PAYMENT\PAYMENT DASHBOARD.xlsb
```

## 2. New folder every month

`{month}` is a folder like `2026-12`. The copier cannot read `{month}` today. It needs a small change to use the newest month folder that has the file. All 15 uploads in V2Pulse are from 18-Nov.

The file name must also stay the same each month. It did not always: November's CCTV file was `CCTV GAP REPORT-nov.xlsx`.

| Report | Saved on share | Path |
|---|---|---|
| Air PMS checklist | 28-Dec | `03-GAP-REPORTS\1.03- CHECKLIST GAP REPORT\{month}\AIR PMS CHECKLIST GAP REPORT\AIR PMS CHECKLIST GAP REPORT.xlsx` |
| CCTV checklist | 28-Dec | `03-GAP-REPORTS\1.03- CHECKLIST GAP REPORT\{month}\CCTV CHECKLIST GAP REPORT\CCTV CHECKLIST GAP REPORT.xlsx` |
| Panel checklist | 28-Dec | `03-GAP-REPORTS\1.03- CHECKLIST GAP REPORT\{month}\ELECTRIC PANNEL CHECK LIST GAP REPORT\PANNEL CHECKLIST GAP REPORT.xlsx` |
| Genset checklist | 28-Dec | `03-GAP-REPORTS\1.03- CHECKLIST GAP REPORT\{month}\GENSET CHECKLIST GAP REPORT\GENSET CHECKLIST GAP REPORT.xlsx` |
| Inverter checklist | 28-Dec | `03-GAP-REPORTS\1.03- CHECKLIST GAP REPORT\{month}\INVERTER CHECK LIST GAP REPORT\INVERTER CHECKLIST GAP REPORT.xlsx` |
| UPS checklist | 28-Dec | `03-GAP-REPORTS\1.03- CHECKLIST GAP REPORT\{month}\UPS CHECKLIST GAP REPORT\UPS CHECKLIST GAP REPORT.xlsx` |
| HK checklist | 28-Dec | `03-GAP-REPORTS\1.07-HK CHECK LIST GAP REPORT-\{month}\HK CHECKLIST GAP REPORT.xlsx` |
| Daily DG running | 24-Dec | `03-GAP-REPORTS\1.02 DG GAP REPORT\01-DAILY DG RUNNING-GAP REPORT\{month}\DAILY DG RUNNING GAP REPORT.xlsx` |
| Fire training | 04-Dec | `03-GAP-REPORTS\1.06-FIRE TRAINING GAP REPORT\{month}\FIRE TRAINING GAP REPORT.xlsx` |
| AC NW | 28-Dec | `03-GAP-REPORTS\1.1 AC GAP REPORT\1.01-AC NOT WORKING GAP REPORT\{month}\AC NW GAP REPORT.xlsx` |
| Air curtain NW | 28-Dec | `03-GAP-REPORTS\1.12-PAN INDIA EQIPMENT NW DETAILS\{month}\AIR CURTAIN NW GAP REPORT\AIR CURTAIN NW GAP REPORT..xlsx` |
| CCTV NW | 28-Dec | `03-GAP-REPORTS\1.12-PAN INDIA EQIPMENT NW DETAILS\{month}\CCTV GAP REPORT\CCTV GAP REPORT.xlsx` |
| Lift NW | 28-Dec | `03-GAP-REPORTS\1.12-PAN INDIA EQIPMENT NW DETAILS\{month}\LIFT NW GAP REPORT\LIFT NW GAP REPORT.xlsx` |
| Online UPS NW | 28-Dec | `03-GAP-REPORTS\1.12-PAN INDIA EQIPMENT NW DETAILS\{month}\ONLINE UPS GAP REPORT\ONLINE UPS NW GAP REPORT.xlsx` |
| RO NW | 28-Dec | `03-GAP-REPORTS\1.12-PAN INDIA EQIPMENT NW DETAILS\{month}\RO GAP REPORT\RO NW GAP REPORT..xlsx` |

## 3. File name or week folder changes

The simplest fix is for the Admin team to also save the latest copy under one fixed name in one fixed folder. All 6 uploads in V2Pulse are from 18-Nov.

| Report | Saved on share | Newest file | Problem |
|---|---|---|---|
| PMS report | 28-Dec | `04-REPORTS\17 - PMS REPORT\2026-12\PMS  REPORT-(DEC-26).xlsx` | Month is in the file name |
| Power and fuel gap | 10-Dec | `03-GAP-REPORTS\1.15- POWER AND FUEL GAP REPORT\2026-10\GAP RPT POWER OCT-2026.xlsb` | Month is in the file and sheet names (SUMMARY-OCT) |
| PO / GRC gap | 03-Dec | `03-GAP-REPORTS\1.08-PO PAYMNET-GRC GAP REPORT\2026-11\GRC GAP REPORT  NOV 2026.xlsx` | File name changes; now one sheet, Sheet1, instead of DETAILED REPORT and OCTOBER |
| Electricity detail | 04-Dec | `04-REPORTS\03 - ELECTRICITY REPORT-2026-2027\MONTHLY BILL SUBMITTION REPORT\electricity_detail_report_2026-11 (21).xlsx` | A download, so the name changes every time |
| AC filter cleaning gap | 07-Dec | `03-GAP-REPORTS\1.1 AC GAP REPORT\1.13- FILTER CLEANING GAP REPORT\2026-12\WEEK-01\AC FILTER CLEANNING GAP REPORT.xlsx` | New folder every week |
| AC filter PMS | 23-Dec | `04-REPORTS\07- AC FILTER-REPORT\2026-12\WEEK-01\AC FILTER PMS  REPORT.xlsx` | New folder every week |

## 4. Old .xls format

The copier cannot read `.xls`.

| File | In V2Pulse | Saved on share | Path |
|---|---|---|---|
| DG master | 18-Nov | 24-Dec | `09-MASTER\1.5 DG MASTER\DG MASTER.xls` |
| Genset service tracker | 18-Dec | 28-Dec | `04-REPORTS\02 - GENSET SERVICES TRACKER\GENSET SERVICE TRACKER-PAN INDIA (Repaired).xls` |

## Before applying

1. Admin team (Dheeraj) confirms these are the right files, and answers the CCTV master question.
2. Find the PC the copier runs on. The list has to be changed there, not only in this repo.
3. Put the updated `MASTER.xlsx` on that PC and check the next 10 PM run: 17 more Admin files copied, no Admin errors.
4. Switch the V2Pulse reports one at a time, comparing row counts and headings with the current report first.
5. Then do groups 2, 3 and 4.

Checked on 28-Dec: every path exists, and all files except the two .xls ones open. Data inside the files was not compared with V2Pulse, except the Servo master's row count and headings.
