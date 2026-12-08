@echo off
rem Grid BGT SALE + DISP reports (27-Nov-2026): files the 7 pln-grid-* links in Planning > SALE PLAN, then restarts V2Pulse
rem so the new reports load. No pause; output to deploy\add_grid_sale_disp_reports.log (for a remote start).
cd /d "%~dp0.."
call env.bat >nul
set NSSM=D:\Mahesh\Python\tools\nssm-2.24-101-g897c7ad\win64\nssm.exe
> deploy\add_grid_sale_disp_reports.log 2>&1 (
  pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\add_grid_sale_disp_reports.sql -d "%PULSE_DATABASE_OWNER_URL%"
  if errorlevel 1 (echo LIBRARY FAILED) else (echo LIBRARY OK)
  %NSSM% restart V2Pulse
  ping -n 16 127.0.0.1 >nul
  %NSSM% status V2Pulse
  echo DONE
)
