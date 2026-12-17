# V01 PENDING HU x article: every 2 hours 07:05-21:05, load HUs (live SAP VEKP/VEPO) of new V01 deliveries into GOLD.V01_DLV_HU
$d = "C:\Users\anupam.singh\Desktop\V01 PENDING REPORT\automation"
$a = New-ScheduledTaskAction -Execute "C:\Python314\python.exe" -Argument "`"$d\build_v01_hu.py`"" -WorkingDirectory $d
$tr = New-ScheduledTaskTrigger -Daily -At "07:05"
$tr.Repetition = (New-ScheduledTaskTrigger -Once -At "07:05" -RepetitionInterval (New-TimeSpan -Hours 2) -RepetitionDuration (New-TimeSpan -Hours 14)).Repetition
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "V01-Pending-HU-2Hourly-SAP-Load" -Action $a -Trigger $tr -Settings $s `
  -Description "V01 PENDING HU x article: live SAP VEKP/VEPO of new V01 deliveries -> GOLD.V01_DLV_HU (build_v01_hu.py)"
