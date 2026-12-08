@echo off
rem 08-Dec-2026: give V21239 Gap Reports view + Excel download (role GAP_VIEWER = gap.view). Output: deploy\grant_gap_viewer_v21239.log
cd /d "%~dp0.."
call env.bat >nul
> deploy\grant_gap_viewer_v21239.log 2>&1 (
  pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\grant_gap_viewer_v21239.sql -d "%PULSE_DATABASE_OWNER_URL%"
  if errorlevel 1 (echo GRANT FAILED) else (echo GRANT OK)
  echo DONE
)
type deploy\grant_gap_viewer_v21239.log
