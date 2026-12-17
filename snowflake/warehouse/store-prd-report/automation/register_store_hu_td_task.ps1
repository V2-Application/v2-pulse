# STORE HU created / dispatched - Snowflake closing (D-1) build, daily 07:30 IST (build_store_hu_closing.py)
$a = New-ScheduledTaskAction -Execute "C:\Python314\python.exe" -Argument '"C:\Users\anupam.singh\Desktop\STORE PRD REPORT\automation\build_store_hu_closing.py"' -WorkingDirectory "C:\Users\anupam.singh\Desktop\STORE PRD REPORT\automation"
$t = New-ScheduledTaskTrigger -Daily -At 07:30
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -MultipleInstances IgnoreNew
$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskName "Store-HU-Created-Dispatched-Closing-Daily" -Action $a -Trigger $t -Settings $s -Principal $p -Force
