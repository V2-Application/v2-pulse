@echo off
rem Run ON the V2Pulse server, AFTER snowflake\hr-seat-gap\01_v_hr_seat_bgt_vs_act.sql has created the view:
rem registers Reports > Retail Support > 01-PAN INDIA SUPPORT (KHUSHAL KUMAR) > SEAT BGT VS ACT MANPOWER - GAP REPORT. Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_hr_seat_bgt_gap.sql
pause
