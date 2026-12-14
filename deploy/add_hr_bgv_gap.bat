@echo off
rem Run ON the V2Pulse server after the code is deployed: Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT >
rem BGV BGT VS ACT REPORT REVIEW tree (/mis/hr-bgv-gap). Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_hr_bgv_gap.sql
pause
