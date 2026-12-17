# Run this ONCE, in an elevated PowerShell, on the reporting server itself
# (after copying this whole "automation" folder to e.g. C:\ReportAutomation
# on that server, and after snowflake_config.json has been filled in).
#
# Registers a Windows Task Scheduler job that runs daily_v01_report.py every
# day at 7:00 AM, running as SYSTEM so it doesn't depend on any one user
# being logged in.

$TaskName   = "V01-Daily-Stock-Report"
$ScriptPath = "C:\ReportAutomation\daily_v01_report.py"
$PythonExe  = (Get-Command python -ErrorAction Stop).Source

if (-not (Test-Path $ScriptPath)) {
    throw "Expected script at $ScriptPath - copy the automation folder to C:\ReportAutomation first."
}

$Action  = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`"" -WorkingDirectory (Split-Path $ScriptPath)
$Trigger = New-ScheduledTaskTrigger -Daily -At 7:00AM
$Principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger `
    -Principal $Principal -Settings $Settings -Force `
    -Description "Daily 7am pull of SAP_LQUA V01 stock (all plants/stores/hub) from Snowflake, written to the shared inventory report path."

Write-Host "Registered task '$TaskName'. Test it immediately with:"
Write-Host "  Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "Then check C:\ReportAutomation\run_log.txt for the result."
