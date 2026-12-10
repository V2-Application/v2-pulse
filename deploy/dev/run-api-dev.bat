@echo off
:: DEV server only. Service entry for V2PulseDev (NSSM runs this), or run it by hand.
:: Uses the repo folder this script lives in. Reads env.bat on every start.
:: The dev server shares the LIVE production database (pulse_dev login), so it never runs
:: migrations and never starts the background worker - production's deploy does both.
cd /d "%~dp0..\.."
call .\env.bat
if not exist logs mkdir logs
venv\Scripts\python.exe -m uvicorn pulse.app:app --host 0.0.0.0 --port %PULSE_PORT% --workers 1 --no-proxy-headers
