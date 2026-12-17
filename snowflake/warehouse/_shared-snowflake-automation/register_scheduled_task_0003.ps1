# Registers the daily 7am 0003-STK-TRKNG report job on THIS PC, running as
# the currently logged-in user. Requires this PC to be logged in (screen can
# be locked) at 7am for the task to fire - same tradeoff as the V01 report's
# scheduled task.

$TaskName   = "0003-STK-TRKNG-Daily-Report"
$ScriptPath = "C:\Users\anupam.singh\Desktop\INVENTROY REPORT\automation\daily_0003_stk_trkng_report.py"
$PythonExe  = (Get-Command python -ErrorAction Stop).Source

$Action  = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`"" -WorkingDirectory (Split-Path $ScriptPath)
$Trigger = New-ScheduledTaskTrigger -Daily -At 7:00AM
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger `
    -Settings $Settings -Force `
    -Description "Daily 7am pull of the 0003-STK-TRKNG_REP stock report (SLOC 0003, all stores/articles) from Snowflake, written to Desktop\INVENTROY REPORT." | Out-Null

Write-Host "Registered '$TaskName' to run daily at 7:00 AM under the current user."
Write-Host "Test it now with: Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "Then check run_log_0003_stk_trkng.txt in the automation folder for the result."
