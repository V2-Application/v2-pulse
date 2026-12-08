@echo off
rem Run ON the V2Pulse server: creates Reports > Allocation > MSA VS ALLOC REVIEW with the store-view reports (one per grid tab).
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_alc_store_view_folder.sql
pause
