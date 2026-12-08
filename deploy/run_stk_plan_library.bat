@echo off
rem 08-Dec-2026 V65022: applies deploy\add_current_mrst_display_gap.sql once (same script start-up runs), then the read-only check.
rem Output: deploy\run_stk_plan_library.log. Delete after use.
cd /d "%~dp0.."
call env.bat >nul
> deploy\run_stk_plan_library.log 2>&1 (
  pgsql\bin\psql.exe -w -X -v ON_ERROR_STOP=1 -f deploy\add_current_mrst_display_gap.sql -d "%PULSE_DATABASE_OWNER_URL%"
  if errorlevel 1 (echo LIBRARY FAILED) else (echo LIBRARY OK)
  pgsql\bin\psql.exe -w -X -f deploy\diag_stk_plan.sql -d "%PULSE_DATABASE_OWNER_URL%"
)
echo DONE
