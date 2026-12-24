@echo off
rem Finance masters -> Snowflake (GOLD.FIN_MST_*). Scheduled task "Finance Masters to Snowflake" (09:30 and 18:30 IST).
rem Source of truth: v2-pulse repo snowflake/fin-masters. Log: logs\fin_masters_YYYYMMDD.log
cd /d "%~dp0"
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd"') do set D=%%d
echo ==== %DATE% %TIME% >> "logs\fin_masters_%D%.log"
python -u fin_masters_gold.py >> "logs\fin_masters_%D%.log" 2>&1
