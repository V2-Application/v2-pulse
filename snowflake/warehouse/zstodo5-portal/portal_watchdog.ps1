# ZSTODO5 portal watchdog (23-10-2026): run every 5 min by task "ZSTODO5 Portal Watchdog".
# If http://127.0.0.1:8505/login does not answer twice (30 s apart), stop every portal process (a hung one keeps the
# port) and start the portal again through task "ZSTODO5 Picklist Portal". Log: portal_watchdog.log
$log = Join-Path $PSScriptRoot "portal_watchdog.log"
function Up { try { (Invoke-WebRequest -UseBasicParsing -TimeoutSec 20 http://127.0.0.1:8505/login).StatusCode -eq 200 } catch { $false } }
# 02-12-2026: memory guard. The portal grew to 4.6 GB after 2 days (7.7 GB machine) and runs failed with
# 'zstd ... not enough memory'. If the portal process holds more than 3.5 GB, restart it (same safety checks below).
$MemLimitMB = 3584
$big = Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like '*ZSTODO5 PORTAL\app.py*' -and ($_.PrivatePageCount / 1MB) -gt $MemLimitMB }
$memRestart = [bool]$big
if (-not $memRestart) {
    if (Up) { exit 0 }
    Start-Sleep 30
    if (Up) { exit 0 }
}
$why = if ($memRestart) { "portal using $([math]::Round(@($big)[0].PrivatePageCount / 1MB)) MB" } else { "portal not answering" }
# 24-10-2026: never restart while an IST grid plan build is running (python ist_grid.py --build <id>); check again next run
$build = Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like '*ist_grid.py*--build*' }
if ($build) {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $why, grid build running (pid $(@($build)[0].ProcessId)) - not restarting" | Add-Content $log
    exit 0
}
# 27-11-2026: never restart while a Send-to-SAP job is running - a restart kills the post half way. A running job
# rewrites its RUN_LOG\<date>\<run>\SAP_*.json every ~3 s; a file left "running" by a killed job stops changing.
$push = Get-ChildItem -Path (Join-Path $PSScriptRoot "RUN_LOG") -Filter "SAP_*.json" -Recurse -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTime -gt (Get-Date).AddMinutes(-3) } |
    Where-Object { (Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue) -match '"state":\s*"running"' }
if ($push) {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $why, SAP post running ($(@($push)[0].Directory.Name)) - not restarting" | Add-Content $log
    exit 0
}
"$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $why - restarting" | Add-Content $log
Stop-ScheduledTask -TaskName "ZSTODO5 Picklist Portal" -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like '*ZSTODO5 PORTAL\app.py*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep 5
Start-ScheduledTask -TaskName "ZSTODO5 Picklist Portal"
Start-Sleep 20
"$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') after restart: up = $(Up)" | Add-Content $log
