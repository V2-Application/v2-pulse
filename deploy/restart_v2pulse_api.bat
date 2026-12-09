@echo off
rem Restart the V2Pulse API service only (code change in pulse\modules) - output to deploy\restart_v2pulse_api.log.
set NSSM=C:\nikhil-project\tools\nssm\nssm.exe
> C:\nikhil-project\v2pulse\deploy\restart_v2pulse_api.log 2>&1 (
  %NSSM% restart V2Pulse
  ping -n 16 127.0.0.1 >nul
  %NSSM% status V2Pulse
  echo DONE
)
