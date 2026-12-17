# Registers the hourly (08:00-22:00) loader for the ZSTODO5 business-review data. Run once in PowerShell.
$py  = (Get-Command python).Source
$act = New-ScheduledTaskAction -Execute $py -Argument '"C:\Users\anupam.singh\Desktop\ZSTODO5 PORTAL\reporting\load_stodo_report.py"' -WorkingDirectory 'C:\Users\anupam.singh\Desktop\ZSTODO5 PORTAL'
$trg = New-ScheduledTaskTrigger -Daily -At 08:00
$trg.Repetition = (New-ScheduledTaskTrigger -Once -At 08:00 -RepetitionInterval (New-TimeSpan -Hours 1) -RepetitionDuration (New-TimeSpan -Hours 14)).Repetition
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'ZSTODO5-Report-Load' -Action $act -Trigger $trg -Settings $set -Description 'ZSTODO5 portal STO/DO/TO + gap -> GOLD.ZSTODO5_DO_DAILY / ZSTODO5_GAP_LINES (hourly 08-22)' | Select-Object TaskName, State
(Get-ScheduledTaskInfo -TaskName 'ZSTODO5-Report-Load').NextRunTime
