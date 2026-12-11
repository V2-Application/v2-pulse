@echo off
rem Run ON the V2Pulse server, AFTER the code is deployed:
rem registers Reports > Retail Support > 01-PAN INDIA SUPPORT > HIERARCHY TRACKER - MANPOWER PLAN (TREE). Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_hr_manpower_tree.sql
pause
