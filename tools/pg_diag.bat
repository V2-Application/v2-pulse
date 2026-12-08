@echo off
:: Read-only Postgres diagnosis for V2Pulse (30-Nov-2026). Double-click on the DataCenter server; it changes nothing.
:: Output: C:\nikhil-project\v2pulse\logs\pg_diag.txt
setlocal
cd /d C:\nikhil-project\v2pulse
call .\env.bat
set PGPASSWORD=%PULSE_PG_SUPERPASS%
"C:\nikhil-project\v2pulse\pgsql\bin\psql.exe" -h 127.0.0.1 -p %PULSE_PG_PORT% -U postgres -d pulse -f tools\pg_diag.sql > logs\pg_diag.txt 2>&1
set PGPASSWORD=
echo Done. Output written to logs\pg_diag.txt
timeout /t 5
