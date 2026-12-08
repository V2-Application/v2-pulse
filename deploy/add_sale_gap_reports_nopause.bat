@echo off
rem Same as add_sale_gap_reports.bat but without pause, output to deploy\add_sale_gap_reports.log (for a remote start).
cd /d "%~dp0.."
call env.bat >nul
> deploy\add_sale_gap_reports.log 2>&1 (
  pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\add_sale_gap_reports.sql -d "%PULSE_DATABASE_OWNER_URL%"
  if errorlevel 1 (echo EXIT CODE 1 - FAILED) else (echo EXIT CODE 0 - OK)
)
