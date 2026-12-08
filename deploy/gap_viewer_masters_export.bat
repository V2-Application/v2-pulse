@echo off
rem 08-Dec-2026: add masters.export to GAP_VIEWER and grant it to V06781. Output: deploy\gap_viewer_masters_export.log
cd /d "%~dp0.."
call env.bat >nul
> deploy\gap_viewer_masters_export.log 2>&1 (
  pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\gap_viewer_masters_export.sql -d "%PULSE_DATABASE_OWNER_URL%"
  if errorlevel 1 (echo GRANT FAILED) else (echo GRANT OK)
  echo DONE
)
type deploy\gap_viewer_masters_export.log
