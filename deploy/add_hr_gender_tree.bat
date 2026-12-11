@echo off
rem Run ON the V2Pulse server, AFTER the code is deployed:
rem registers Reports > Retail Support > 01-PAN INDIA SUPPORT > GAP REPORT > Gap - Detailed > GAP-GENDER RATIO (TREE). Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_hr_gender_tree.sql
pause
