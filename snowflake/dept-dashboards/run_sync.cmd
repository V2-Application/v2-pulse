@echo off
rem Department-dashboard load to Snowflake (scheduled task "Dept Dashboards to Snowflake", 10:00 and 18:30).
rem Logs in as DEPTDASH_SVC (sf_connect.py). Output goes to sync_log.txt next to this file.
cd /d "%~dp0"
echo ===== %date% %time% >> sync_log.txt
rem file names with characters like a non-breaking hyphen crashed the log write (cp1252)
set PYTHONIOENCODING=utf-8
rem Skip the run when the laptop is off the office network: otherwise every file is logged as "folder not reachable".
if not exist "\\file\02-RETAIL SUPPORT\00-DEPARTMENT\31-NSO-PRE\" goto offline
if not exist "\\BD\Business Development\" goto offline
rem Python: python_path.txt next to this file (written by setup_desktop.ps1) wins; else the laptop's install.
set "PY=C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe"
if exist "%~dp0python_path.txt" set /p PY=<"%~dp0python_path.txt"
"%PY%" sync_dept_dashboards.py >> sync_log.txt 2>&1
goto :eof
:offline
echo skipped: share not reachable (not on office network) >> sync_log.txt
