@echo off
rem Run ON the V2Pulse server, AFTER the code is deployed and snowflake\hr-attrition\01_v_hr_high_attrition_store.sql has
rem created the view: registers Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > HIGH ATTRITION STORE GAP REPORT. Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_hr_attrition_gap.sql
pause
