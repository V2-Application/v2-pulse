@echo off
rem Run ON the V2Pulse server: files the DISPLAY MASTER report in Allocation > ALLOCATION > MASTER.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_alc_disp_master.sql
pause
