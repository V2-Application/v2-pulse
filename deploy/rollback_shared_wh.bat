@echo off
:: ROLLBACK for switch_to_shared_wh.bat: put V2Pulse back on PULSE_WH / AKS_WH_XS, then restart.
:: Run as Administrator over RDP. Safe to run twice.
cd /d C:\nikhil-project\v2pulse
set NSSM=D:\Mahesh\Python\tools\nssm-2.24-101-g897c7ad\win64\nssm.exe
echo === 1/2 Restoring the warehouse lines in env.bat ===
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\shared_wh_env.ps1 -Mode off
if errorlevel 1 (echo env.bat edit FAILED - copy env.bat.bak_before_shared_wh_20261107 over env.bat by hand, then rerun this. & pause & exit /b 1)
echo.
echo === 2/2 Restarting V2Pulse ===
%NSSM% stop V2PulseWorker
%NSSM% stop V2Pulse
%NSSM% start V2Pulse
%NSSM% start V2PulseWorker
%NSSM% status V2Pulse
%NSSM% status V2PulseWorker
echo.
echo ROLLED BACK. V2Pulse is on PULSE_WH again. Both lines above should say SERVICE_RUNNING.
pause
