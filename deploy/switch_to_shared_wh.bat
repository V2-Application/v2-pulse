@echo off
:: Saturday 07-Nov-2026: point V2Pulse at SHARED_XS_WH, then restart the two services.
:: Run as Administrator over RDP. Safe to run twice. Undo with rollback_shared_wh.bat.
cd /d C:\nikhil-project\v2pulse
call .\env.bat
set NSSM=D:\Mahesh\Python\tools\nssm-2.24-101-g897c7ad\win64\nssm.exe
echo === 1/3 Pre-check: does SHARED_XS_WH exist and can V2Pulse use it? ===
venv\Scripts\python.exe deploy\shared_wh_preflight.py
if errorlevel 1 goto :stop
echo.
echo === 2/3 Editing env.bat (backup first) ===
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\shared_wh_env.ps1 -Mode on
if errorlevel 1 goto :stop
echo.
echo === 3/3 Restarting V2Pulse ===
%NSSM% stop V2PulseWorker
%NSSM% stop V2Pulse
%NSSM% start V2Pulse
%NSSM% start V2PulseWorker
%NSSM% status V2Pulse
%NSSM% status V2PulseWorker
echo.
echo DONE. Both lines above should say SERVICE_RUNNING.
echo Next: open logs\worker.log and check new job lines end in "ok".
pause
exit /b 0
:stop
echo.
echo STOPPED - env.bat was NOT changed and nothing was restarted. V2Pulse is running as before.
pause
exit /b 1
