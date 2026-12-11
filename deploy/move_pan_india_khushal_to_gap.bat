@echo off
rem Run ON the V2Pulse server: Retail Support - moves the reports of "01-PAN INDIA SUPPORT (KHUSHAL KUMAR)"
rem into "01-PAN INDIA SUPPORT > GAP REPORT". Safe to re-run.
cd /d "%~dp0.."
call "%~dp0..\env.bat"
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\move_pan_india_khushal_to_gap.sql
pause
