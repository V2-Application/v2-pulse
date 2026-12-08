@echo off
rem Run ON the V2Pulse server: Reports > Allocation > MSA VS ALLOC REVIEW gets its 3 sub-folders and the phase 1 reports.
cd /d "%~dp0.."
call env.bat
pgsql\bin\psql.exe "%PULSE_DATABASE_OWNER_URL%" -v ON_ERROR_STOP=1 -f deploy\add_alc_review_phase1_folders.sql
pause
