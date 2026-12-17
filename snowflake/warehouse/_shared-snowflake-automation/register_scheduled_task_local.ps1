# Registers the daily 7am V01 report job on THIS PC, running as the
# currently logged-in user (needed for SMB write access to \\file\...,
# which the SYSTEM account would not have). Requires this PC to be
# logged in (screen can be locked) at 7am for the task to fire.

$TaskName   = "V01-Daily-Stock-Report"
$ScriptPath = "C:\Users\anupam.singh\Desktop\INVENTROY REPORT\automation\daily_v01_report.py"
$PythonExe  = (Get-Command python -ErrorAction Stop).Source

$Action  = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`"" -WorkingDirectory (Split-Path $ScriptPath)
$Trigger = New-ScheduledTaskTrigger -Daily -At 7:00AM
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger `
    -Settings $Settings -Force `
    -Description "Daily 7am pull of SAP_LQUA V01 stock (all plants/stores/hub) from Snowflake, written to the shared inventory report path." | Out-Null

Write-Host "Registered '$TaskName' to run daily at 7:00 AM under the current user."
Write-Host "Test it now with: Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "Then check run_log.txt in the automation folder for the result."
