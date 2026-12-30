@echo off
:: After new code is in place: install pinned packages, migrate, restart. Run as Administrator.
:: Also run automatically by the GitHub Actions deploy (.github\workflows\deploy-production.yml).
:: Exit code: 0 = ok, 1 = pip install failed, 2 = migration failed. Services are restarted either way.
setlocal
cd /d C:\nikhil-project\v2pulse
call .\env.bat
set NSSM=C:\nikhil-project\tools\nssm\nssm.exe
set RC=0
%NSSM% stop V2PulseWorker
%NSSM% stop V2Pulse
:: 23-Dec-2026: size V2PulseDB's memory settings for this server; restarts Postgres only when they change, rolls back if it fails.
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pg-tune.ps1
venv\Scripts\python.exe -m pip install -r requirements.txt -q
if errorlevel 1 set RC=1
if %RC%==0 (
    venv\Scripts\python.exe -m pulse.migrate
    if errorlevel 1 set RC=2
)
%NSSM% start V2Pulse
%NSSM% start V2PulseWorker
%NSSM% status V2Pulse
%NSSM% status V2PulseWorker
if %RC% neq 0 echo *** update.bat FAILED with code %RC% ***
:: No pause when run by CI (GitHub Actions sets CI=true), so the deploy never hangs.
if not defined CI pause
exit /b %RC%
