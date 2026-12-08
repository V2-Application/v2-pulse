V2Pulse - master Export as formatted Excel (16-Nov-2026, requested by Pratham for PD WIP REPORT, applies to every master)

WHAT CHANGES
- GET /api/v1/masters/{code}/export now returns .xlsx by default (same rows, filters, columns, 2,00,000 cap, audit log).
  ?format=csv still gives the old CSV. The existing Export button (shown when the user has masters.export) needs no
  frontend change - it simply downloads the .xlsx.
- Layout = the departments' daily Excels (see sample_pd-wip-report.xlsx):
  row 1 "<MASTER NAME>_dd.mm.yyyy", row 3 blue wrapped headers, row 4 pink live row count (SUBTOTAL, follows filters),
  row 5 filter buttons, data from row 6 centred with borders, panes frozen, number decimals = the view's NUMBER scale
  (PROD_Q NUMBER(18,3) -> 1.000), dates DD-MM-YYYY.
- One extra metadata query per master per day (information_schema.columns for the scales, cached 24 h, no warehouse).

FILES
- masters_xlsx_export.patch   (pulse/modules/masters.py + requirements.txt)
- new/pulse/modules/masters.py, new/requirements.txt   (full patched files)

INSTALL (your normal process)
1. openpyxl is already in venv\Lib\site-packages on the server (checked 16-Nov); requirements.txt just records it.
2. back up pulse\modules\masters.py, copy pulse\modules\masters.py from this folder over it
   (live file was identical to the patch base on 16-Nov 15:45), restart the V2Pulse service.

ACCESS
- Pratham's login (V45559) does not have masters.export, so the Export button is hidden for him. Please give his login
  a role that has it (e.g. DEPT_MIS_OWNER for SOURCING) if you agree.
