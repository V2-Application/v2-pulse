@echo off
rem Run ON the V2Pulse server: creates Planning > OPT PR folder with the OPT PR LIVE (SEG) Detailed report.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_opt_pr_folder.sql
pause
