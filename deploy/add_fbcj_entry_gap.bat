@echo off
rem Run ON the V2Pulse server, AFTER the code is deployed: makes Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT >
rem Retail Finance and files FBCJ ENTRY GAP REPORT in it (Gap - Detailed). No Snowflake step needed. Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_fbcj_entry_gap.sql
pause
