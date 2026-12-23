ZSTODO5 Bin-wise Picklist (local portal)
========================================
Open  : Desktop shortcut "ZSTODO5 Portal" (or http://127.0.0.1:8505). Runs in background, starts at Windows logon
        (Task Scheduler task "ZSTODO5 Picklist Portal").

Use
1. Upload the same SAP ZSTODO5 allocation file (xlsx / SAP xls / txt).
2. Build bin-wise picklist - all ZSTODO5 rules applied (stock cap in file order, 2-pass pack-size picking,
   Relevant BIN (largest qty first) or ZIG-ZAG (bin code) order, MSA section merge, 400-pc DO groups up to 150%, groups < 10 pcs dropped).
3. Download "Bin-wise picklist" (.xlsx or tab .txt) and upload it in SAP for STO / DO / TO.
   No STO or DO is created by this portal.

Picklist file columns (one row per store x article x bin):
 1-9  same as the SAP upload: Serial No | Allocation Date | Allocation Number | VENDOR | MATERIAL NO |
      QUANTITY (= qty to pick from this bin) | RECEIVING STORE | Sale/Display | Batch
 10+  STORAGE TYPE | STORAGE BIN | BIN SEQUENCE | SECTION | DO GROUP (one DO per store+allocation+DO GROUP) |
      STO PLANT (hub or store) | SOURCE SR NO (serial no in your original file)
 Sum of QUANTITY per store+article = the STO qty ZSTODO5 would create.

Data
- Stock: closing bin stock, Snowflake V2RETAIL.BRONZE.LQUA_SNAPSHOT (latest SNAP_DATE per DC) + BRONZE.LAGP.
  Movements after that closing (today's picks/putaways) are NOT included.
- Pack size: BRONZE.ET_ZMM_MARM (PAK). Hub: BRONZE.ZWMHUB01. Article checks: BRONZE.MARA / MBEW.
- Section map: msa_section.json (copy of SAP ZWM_MSA_SECTION, 07-10-2026).
- Bin sequence: BRONZE.ZWM_BIN_SORTING.SORT -> BIN SEQUENCE column; rows inside each DO group are in
  bin-sequence order (same order the HHT pick screen uses). Allocation itself does not use it (same as ZSTODO5).
- Business place: BRONZE.T001W (J_1BBRANCH must be filled).

Files: app.py (server) | engine.py (ZSTODO5 logic) | data.py (upload + Snowflake) | static\index.html (UI)
After editing files: restart the task "ZSTODO5 Picklist Portal" in Task Scheduler.

Second page: http://127.0.0.1:8505/flow  (link "How it works · Dashboard" in the header)
- How it works (#how, or #how-1 ... #how-7 to open a step): 7 animated steps for pickers/users,
  with a live 2-pass bin-pick simulator (switch Relevant BIN / ZIG-ZAG).
- Run dashboard (#dash): charts from the latest picklist run - qty funnel, not-picked reasons,
  workload per section (floor level), aisle x level heatmap, DO group sizes, store load.
  The dashboard needs a run since the portal last started (runs are kept in memory).

Run log (date-wise) - every "Build bin-wise picklist" is saved automatically:
- RUN_LOG\run_log.csv : one line per run (date, time, user, file, DC, rows, errors, stores, DO groups,
  bin lines, qty requested / on picklist / not picked, fill %, closing-stock date, options, folder). Opens in Excel.
- RUN_LOG\YYYY-MM-DD\HHMMSS_<runid>_<file>\ : UPLOAD_<your file>, BIN_WISE_PICKLIST.xlsx + .txt,
  DETAIL_REPORT.xlsx, result.json.gz (lets the dashboard reopen old runs, also after restart).
- In the portal: /flow -> "Run history" tab (filter by date, download any old picklist, open its dashboard).

Portal DO numbers
- Every DO group that will become a DO in SAP gets a unique number PDO0000001, PDO0000002, ... from a running
  range kept in RUN_LOG\do_number_range.json (never reused, continues across runs and days).
- Picklist file: column PORTAL DO NO (after DO GROUP) + sheet "DO LIST" = one row per DO SAP will create,
  with the count and range at the bottom. Also in the detailed report, the portal tabs and the run log.

MAP status (source plant)
- Picklist column MAP STATUS = AVAILABLE / NOT AVAILABLE (MBEW moving price > 0 at the VENDOR/source plant,
  from Snowflake BRONZE.MBEW). No price is shown. Sheet "MAP NOT AVAILABLE" lists source plant + article
  to maintain manually; the Validation tab also shows a warning per row.
- Snowflake MBEW can miss new extensions: an article shown NOT AVAILABLE may exist in SAP with MAP 0.00,
  which ZSTODO5/SAP rejects - maintain MAP before upload.

Masters tab (/flow#mast, or /flow#mast=<article> to check one article)
- One card per master used by the picklist: SAP table, what it is used for, the rule, Snowflake source,
  rows, last refresh and a Fresh / Getting old / Stale flag (stale = older than 10 days). "View data" searches it.
- Article check: one article + DC across MARA, MBEW (MAP) and MARM PAK.
- LQUA snapshot (closing stock) is NOT shown in the Masters tab (user decision) - it is stock, not a master;
  the picklist itself still uses it.
- Code: masters.py (catalogue / view / article), routes /api/masters and /api/masters/<key>.

Login
- Every page and API needs a login (http://127.0.0.1:8505/login). Sessions last 12 hours.
- Users: config\users.json (passwords stored hashed, never in plain text). config\secret.key signs the
  session cookie. Do not copy or share the config folder.
- Roles: admin (build picklists + manage users at /users) and user (build picklists).
- New user / password reset -> temporary password shown once to the admin; the user must change it at
  first login (8+ characters, letters and numbers). 5 wrong passwords -> that username is locked 5 minutes.
- The run log records the logged-in portal user.
- Forgotten admin password with no other admin: stop the portal, delete config\users.json, run
  python -c "import auth; print(auth.ensure_admin('anupam.singh','Anupam Singh'))" for a new temp password.

Network access (colleagues)
- The portal listens on the network (waitress server, 0.0.0.0:8505). Colleagues open:
      http://HOPC494:8505        (or http://HOPC494.v2rd.com:8505, IP today 192.168.148.250 - DHCP, may change)
  and sign in with their own portal user (admin creates it at /users).
- Firewall: inbound rule "ZSTODO5 Picklist Portal (TCP 8505)", Domain profile only. The domain firewall
  profile is currently OFF by company policy, so the rule is inactive but takes effect if IT enables it.
- portal.log has one line per request: time, client IP, user, method, path, status.
- This PC must be ON and logged in (task starts at logon). Local-only mode: run app.py --local.
- HTTP (not HTTPS): use only on the office network.

Send to SAP (STO / DO / TO)
- Run history (/flow#hist) -> "Send to SAP" per run (or "Push to SAP" on the builder page):
  Simulate = STO test run + live bin stock check, nothing posted. Post = creates one STO + one DO + one
  confirmed TO per portal DO no (10 portal DOs for a store = 10 STOs), TO from exactly the picklist bins. Re-posting never duplicates (SAP log table).
- SAP side: FM Z_PORTAL_PICKLIST_POST_V4 (FG ZPORTAL_PICK2), table ZPORTAL_DO_LOG, transport S4DK929113.
  V4 (08-10) = 1 STO per portal DO; V2/V3 superseded - delete before release.
- Connection: admin page /sap-settings (Users -> SAP connection). V2 RFC proxy sap-api.v2retail.net with X-RFC-Key
  (stored encrypted with Windows DPAPI in config\sap_push.json), system DEV / QA / PRD.
- Permissions: everyone can Simulate; Post = admins + users with "SAP posting" allowed on the Users page.
- Results: run folder SAP_SIMULATE_*.json / SAP_POST_*.json, RUN_LOG\sap_push_log.csv, Excel export in the dialog.
