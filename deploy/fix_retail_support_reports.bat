@echo off
rem Run ON the V2Pulse server: Retail Support - 4 HR gap masters draft -> live, HR RETAIL STORE DASHBOARD link made relative. Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\fix_retail_support_reports.sql
pause
