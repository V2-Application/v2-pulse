@echo off
:: DEV server only. After new code is in place: install pinned packages, restart the dev web service.
:: Run automatically by .github\workflows\deploy-dev.yml on every push to the dev branch.
:: Deliberately NO "python -m pulse.migrate" and NO worker: dev shares the LIVE production database
:: (pulse_dev login), and production's own deploy (update.bat) owns migrations and the worker.
:: Exit code: 0 = ok, 1 = pip install failed. The service is restarted either way.
setlocal
cd /d "%~dp0..\.."
call .\env.bat
set NSSM=%~dp0..\..\..\tools\nssm\nssm.exe
if not exist "%NSSM%" set NSSM=D:\project\tools\nssm\nssm.exe
set RC=0
"%NSSM%" stop V2PulseDev
if not exist venv (
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" -m venv venv
)
venv\Scripts\python.exe -m pip install -r requirements.txt -q
if errorlevel 1 set RC=1
"%NSSM%" start V2PulseDev
"%NSSM%" status V2PulseDev
if %RC% neq 0 echo *** update-dev.bat FAILED with code %RC% ***
if not defined CI pause
exit /b %RC%
