# FLEET - Vehicle Online Paper Master on the Vehicle Log app (23-Dec-2026, piyush)

V2Pulse report `/reports/dynamic/a1497f6c-b646-403d-8c69-6162f645d478`, dataset `scm_fleet_vehicle_paper`.

Before: the report read only the SCM Excel (ALL-VEHICLE ONLINE PAPER MASTER REPORT-JAN 2026), loaded by hand on 06-Nov, so the
paper dates never changed. Now the online paper dates and the compliance alerts come from the Vehicle Log app
(transport.v2retail.net, Lovable project Vehicle-trip-log, Supabase `xwigicfkhqjmrwrdkfax`, schema `evlog`).

| Step | Where | What |
|---|---|---|
| 01 | Supabase `public.scm_gps_export` | new sets `vehicles` (paper nos / dates, no bank / card numbers) and `drivers` (licence fields only, no phone / Aadhaar / PAN). Rest of the function unchanged (md5 checked). |
| - | Snowflake `SRM_OPS.SP_SCM_GPS_PULL` | `RAW_SETS` += `"vehicles", "drivers"` -> `BRONZE.SCM_GPS_APP_RAW` (SRC = vehicles / drivers) at 02:30 and 12:00 IST (tasks `T_SCM_GPS_FULL`, `T_SCM_GPS_FULL_NOON`). Changed in place with `get_ddl` + replace of that one line, as ACCOUNTADMIN; its source is not kept here because it carries the app's key. |
| 02 | `PULSE.V_SCM_VEHICLE_PAPER_MASTER` | app dates first, Excel for rent / avg km / physical papers / tools / NP AUTH. `ROW_TYPE` VEHICLE (one per vehicle, `APP_STATUS`) and ALERT (the app's Compliance screen: active vehicles' insurance / road tax / fitness / pollution and active drivers' licence with under 30 days left). |
| 03 | `GOLD.SCM_VEHICLE_PAPER_DAILY`, `GOLD.SP_REFRESH_SCM_VEHICLE_PAPER_DAILY`, `PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY` | 19 new columns, insert by column name, report view recreated (grants kept). Daily copy 07:30 IST (`GOLD.TASK_SCM_FLEET_DAILY`). |
| seed | `pulse/modules/scm_fleet_compliance.py` | dataset fields + COMPLIANCE tab (one stat per paper, paper x status grid, clickable bar per box, list) + old tabs filtered to vehicle rows of active app vehicles. Once (marker `definition.fleet_comp`). |

Status rules = the app's (`AdminDashboard.tsx`): days left = expiry - today (IST); EXPIRED < 0, URGENT 0-15, SOON 16-29 (named
`WARNING 16-29 D` in the data so the three sort in that order). Checked 23-Dec-2026 against the app screen: Insurance 0/3/2,
Road Tax 2/13/0, Fitness 0/0/0, Pollution 3/4/0, Driver License 17/3/3.

`backup/` holds the views and SPs as they were before (no secrets).

## 24-Dec-2026: GPS pull timeouts (LORRY RUNNING KM had no 23-Dec)

Both pulls failed: 23-Dec 12:00 IST on `status`, 24-Dec 02:30 IST on `daily_halt`. Each time Supabase returned HTTP 500
"canceling statement due to statement timeout": the pull uses the anon key, which gets 3 s per statement. The GPS APIs
(Track360, iALERT) and the app's 23-Dec data were fine. A manual re-run loaded 23-Dec.

| Step | Where | What |
|---|---|---|
| 04 | Supabase | index `idx_location_history_reg_recorded` (vehicle_registration, recorded_at desc), built concurrently. `status` export = skip scan over vehicle numbers + latest ping per vehicle: 1.7 s -> 0.24 s, same rows (md5 checked). Rest of the function unchanged (md5). |
| - | Snowflake `SRM_OPS.SP_SCM_GPS_PULL` | on HTTP 5xx: 6 tries, waiting 30 / 60 / 90 / 120 / 150 s (was 3 tries, 5 / 10 s). Changed in place (get_ddl + replace of that block, rest checked identical). |

## 28-Dec-2026: Permit and National Permit (as on the app's Compliance screen)

The app got Permit and National Permit cards and the columns `evlog.vehicles.national_permit_no / _expiry_date / _upload_url`.

| Step | Where | What |
|---|---|---|
| - | Supabase `public.scm_gps_export` | `vehicles` set += `national_permit_no`, `national_permit_expiry_date` (migration `scm_gps_export_vehicles_national_permit`; rest of the function unchanged, md5 checked). First in Snowflake with the next full pull. |
| 02 | `PULSE.V_SCM_VEHICLE_PAPER_MASTER` (ACCOUNTADMIN, approved) | ALERT rows of paper PERMIT / NATIONAL PERMIT, same rules; vehicle rows' ON_NP_AUTH = app national permit date, else Excel NP AUTH. No new columns, so the daily SP and table are unchanged. |
| 04 | `PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY_INS` | + A_PER / A_NP from PAPER. |
| seed | `pulse/modules/scm_fleet_compliance.py` | PERMIT and NATIONAL PERMIT cards after POLLUTION CERT., the 8 cards 4 to a row (marker `fleet_permit`). |

28-Dec run of the daily SP: 123 vehicles + 26 alerts, 0 permit / national permit alerts (no active vehicle's permit within 30 days, as in the app).
