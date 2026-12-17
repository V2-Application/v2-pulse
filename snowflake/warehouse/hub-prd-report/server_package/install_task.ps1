# Run ONCE on 192.168.151.27 (DataCenter.v2rd.com) in an elevated PowerShell, from this folder.
# The task runs as a domain account that can write to \\file (you will be prompted for its password).
param([string]$RunAs = "$env:USERDOMAIN\$env:USERNAME")
$ErrorActionPreference = 'Stop'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
python -m pip install --quiet snowflake-connector-python xlsxwriter
$py = (Get-Command python).Source
$action  = New-ScheduledTaskAction -Execute $py -Argument "`"$dir\hub_prd_dump.py`"" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Daily -At 6:00am
$set     = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 15)
$cred = Get-Credential -UserName $RunAs -Message "Account the task runs as (needs write access to \\file)"
Register-ScheduledTask -TaskName "HUB-PRD-DAILY-DUMP" -Action $action -Trigger $trigger -Settings $set `
  -User $cred.UserName -Password $cred.GetNetworkCredential().Password -RunLevel Highest -Force
Write-Host "Registered. Test now with:  Start-ScheduledTask -TaskName HUB-PRD-DAILY-DUMP   (log: $dir\hub_prd_dump.log)"
