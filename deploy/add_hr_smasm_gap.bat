@echo off
rem Run ON the V2Pulse server, AFTER the code is deployed: files SM-ASM E-CODE RELEASE GAP REPORT in Reports > Retail Support >
rem 01-PAN INDIA SUPPORT > GAP REPORT (Gap - Detailed). No Snowflake step needed. Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_hr_smasm_gap.sql
pause
