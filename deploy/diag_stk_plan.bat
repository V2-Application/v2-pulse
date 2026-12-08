@echo off
rem READ ONLY diagnostics for the STK PLAN library cards (08-Dec-2026, V65022). Output: deploy\diag_stk_plan.log. Delete after use.
cd /d "%~dp0.."
call env.bat >nul
pgsql\bin\psql.exe -w -X -f deploy\diag_stk_plan.sql -d "%PULSE_DATABASE_OWNER_URL%" > deploy\diag_stk_plan.log 2>&1
echo DONE
