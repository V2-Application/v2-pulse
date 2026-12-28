@echo off
rem BRS lines (FinanceHUB bank_reco_lines) -> Snowflake GOLD.FIN_BRS_*. Scheduled task "FIN BRS to Snowflake" (every 30 min 08:00-22:00 IST).
rem Source of truth: v2-pulse repo snowflake/fin-brs. Log: logs\fin_brs_YYYYMMDD.log
cd /d "%~dp0"
if not exist logs mkdir logs
for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd"') do set D=%%d
echo ==== %DATE% %TIME% >> "logs\fin_brs_%D%.log"
python -u fin_brs_pulse.py >> "logs\fin_brs_%D%.log" 2>&1
