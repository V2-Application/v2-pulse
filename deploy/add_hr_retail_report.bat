@echo off
rem Run ON the V2Pulse server, AFTER the Snowflake view exists (snowflake\hr-retail\01_v_hr_retail_one_liner.sql):
rem registers Reports > Retail Support > 03-RETAIL HR > Dashboard > HR RETAIL - store one-liner. Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_hr_retail_report.sql
pause
