@echo off
rem Run ON the V2Pulse server. Puts the 6 unplaced Admin PAYMENT DASHBOARD reports (masters admin-payment-dashboard-*)
rem in the folder that already holds the other 2. Only adds; safe to re-run. Output also in deploy\add_admin_payment_dashboard_place.log
cd /d "%~dp0.."
call env.bat >nul
> deploy\add_admin_payment_dashboard_place.log 2>&1 (
  pgsql\bin\psql.exe -w -v ON_ERROR_STOP=1 -f deploy\add_admin_payment_dashboard_place.sql -d "%PULSE_DATABASE_OWNER_URL%"
  if errorlevel 1 (echo PLACE FAILED) else (echo PLACE OK)
)
type deploy\add_admin_payment_dashboard_place.log
pause
