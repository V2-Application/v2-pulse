@echo off
rem Run ON the V2Pulse server: files the 6 SALE PLAN gap reports (pln-gap-*) in Planning > SALE PLAN.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\add_sale_gap_reports.sql -d "%PULSE_DATABASE_OWNER_URL%"
pause
