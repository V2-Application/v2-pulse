@echo off
rem AUTO SALE LIVE (AJAY) (7-Dec-2026): files the pln-auto-ajay link in the Planning folder of the existing auto sale reports.
rem Library only - run update.bat afterwards (or before) so the server loads the new report. Output to deploy\add_auto_sale_ajay.log.
cd /d "%~dp0.."
call env.bat >nul
> deploy\add_auto_sale_ajay.log 2>&1 (
  pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\add_auto_sale_ajay.sql -d "%PULSE_DATABASE_OWNER_URL%"
  if errorlevel 1 (echo LIBRARY FAILED) else (echo LIBRARY OK)
  echo DONE
)
type deploy\add_auto_sale_ajay.log
