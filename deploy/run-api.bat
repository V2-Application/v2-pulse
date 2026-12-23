@echo off
:: Service entry for the V2Pulse web service (NSSM runs this). Reads env.bat on every start.
cd /d C:\nikhil-project\v2pulse
call .\env.bat
:: 23-Dec-2026: 4 web processes (was 2) for the store-staff rollout; override with PULSE_WEB_WORKERS in env.bat.
if "%PULSE_WEB_WORKERS%"=="" set PULSE_WEB_WORKERS=4
set TLS=
if not "%PULSE_TLS_CERT%"=="" set TLS=--ssl-certfile "%PULSE_TLS_CERT%" --ssl-keyfile "%PULSE_TLS_KEY%"
venv\Scripts\python.exe -m uvicorn pulse.app:app --host 0.0.0.0 --port %PULSE_PORT% --workers %PULSE_WEB_WORKERS% --no-proxy-headers %TLS%
