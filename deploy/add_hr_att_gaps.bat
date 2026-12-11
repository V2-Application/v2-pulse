@echo off
rem Run ON the V2Pulse server, AFTER snowflake\hr-seat-gap\03_v_hr_geo_attendance.sql and 04_v_hr_punch_location_gap.sql have
rem created the views: registers Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > GEO FACING ATTENDANCE GAP REPORT
rem and BASED LOCATION VS PUNCH LOCATION GAP REPORT. Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_hr_att_gaps.sql
pause
