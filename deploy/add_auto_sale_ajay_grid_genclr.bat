@echo off
rem AUTO SALE (AJAY) GRID + GEN-ART COLOUR LIVE (7-Dec-2026): files pln-auto-ajay-grid and pln-auto-genclr in Planning > AUTO SALE PLAN.
rem Library only - run update.bat afterwards (or before) so the server loads the new report. Output to deploy\add_auto_sale_ajay_grid_genclr.log.
cd /d "%~dp0.."
call env.bat >nul
> deploy\add_auto_sale_ajay_grid_genclr.log 2>&1 (
  pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\add_auto_sale_ajay_grid_genclr.sql -d "%PULSE_DATABASE_OWNER_URL%"
  if errorlevel 1 (echo LIBRARY FAILED) else (echo LIBRARY OK)
  echo DONE
)
type deploy\add_auto_sale_ajay_grid_genclr.log
