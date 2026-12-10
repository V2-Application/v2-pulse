@echo off
rem Run ON the V2Pulse server: creates the Reports section "Retail Support" with its 16 folders. Safe to re-run.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_retail_support_tree.sql
pause
