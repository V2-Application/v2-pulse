@echo off
rem Run ON the V2Pulse server: creates RETAIL PLANNING > LAYOUT > 3 sub-folders in Retail Operations reports.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_layout_folders.sql
pause
