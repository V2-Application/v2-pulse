# PTL-REP live-SAP merge TWICE A DAY (user 23-11-2026): 14:00 (mid-shift) and 23:00 (end of day).
$py = (Get-Command python).Source
$dir = "C:\Users\anupam.singh\Desktop\PTL REPORT"
$act = New-ScheduledTaskAction -Execute $py -Argument "build_ptl_rep.py --no-xlsx" -WorkingDirectory $dir
$trg = @((New-ScheduledTaskTrigger -Daily -At 14:00), (New-ScheduledTaskTrigger -Daily -At 23:00))
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Unregister-ScheduledTask -TaskName "PTL-REP-Hourly-Live-Refresh" -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName "PTL-REP-Live-Refresh-2xDay" -Action $act -Trigger $trg -Settings $set -Force
