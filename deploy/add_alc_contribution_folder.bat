@echo off
rem Run ON the V2Pulse server: adds the empty folder Allocation > ALLOCATION > CONTRIBUTION %.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_alc_contribution_folder.sql
pause
