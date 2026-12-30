# Memory settings for V2Pulse's own Postgres (service V2PulseDB, D:\V2PulseData\pgdata, port 5435).
# Called by update.bat while V2Pulse and V2PulseWorker are stopped. Safe to run on every deploy:
#   - it writes pgdata\pulse_tune.conf, sized from this server's RAM and cores, and includes it from postgresql.conf;
#   - it restarts V2PulseDB only when that file changed;
#   - if Postgres does not come back within 90 s, it moves the file aside, restarts on the old settings and exits 0,
#     so a bad value can never keep V2Pulse down.
# 23-Dec-2026: until now the instance ran on initdb defaults plus shared_buffers 1GB (work_mem 4MB, effective_cache_size
# 4GB), so 3-16M-row Pulse Mart copies spilled sorts to disk and answered slower than Snowflake.
# The report goes to D:\V2PulseData\tune\last-run.txt, not to the Actions log (the repository is public).
$ErrorActionPreference = 'Stop'
$PgData  = 'D:\V2PulseData\pgdata'
$PgBin   = 'C:\nikhil-project\v2pulse\pgsql\bin'
$Service = 'V2PulseDB'
$Port    = 5435
$OutDir  = 'D:\V2PulseData\tune'
New-Item -ItemType Directory -Force $OutDir | Out-Null
$log = New-Object System.Collections.Generic.List[string]
function Say($m) { $script:log.Add(("{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $m)) }
function Save { $script:log | Out-File -FilePath (Join-Path $OutDir 'last-run.txt') -Encoding utf8 }

function Wait-Pg([int]$seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        & "$PgBin\pg_isready.exe" -h 127.0.0.1 -p $Port -q
        if ($LASTEXITCODE -eq 0) { return $true }
        Start-Sleep -Seconds 3
    }
    return $false
}

function Restart-Pg {
    Restart-Service -Name $Service -Force
    (Get-Service $Service).WaitForStatus('Running', [TimeSpan]::FromSeconds(60))
}

try {
    $cs    = Get-CimInstance Win32_ComputerSystem
    $os    = Get-CimInstance Win32_OperatingSystem
    $ramGB = [math]::Floor($cs.TotalPhysicalMemory / 1GB)
    $freeGB = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
    $cores = [int]$cs.NumberOfLogicalProcessors
    Say "server: $ramGB GB RAM ($freeGB GB free now), $cores logical cores, $($os.Caption)"

    # The box is shared with ~10 other apps and a large Postgres on 5433, so Pulse takes a modest slice.
    if     ($ramGB -ge 128) { $sb = 8; $ecs = 32 }
    elseif ($ramGB -ge 64)  { $sb = 4; $ecs = 16 }
    elseif ($ramGB -ge 32)  { $sb = 2; $ecs = 8 }
    else                    { $sb = 1; $ecs = 4 }
    $par = [math]::Max(4, [math]::Min(16, [math]::Floor($cores / 2)))

    $conf = @(
        "# Written by deploy\pg-tune.ps1 - do not edit by hand; change the script instead.",
        "# Sized for $ramGB GB RAM / $cores cores.",
        "shared_buffers = ${sb}GB",
        "effective_cache_size = ${ecs}GB",
        "work_mem = 32MB",
        "maintenance_work_mem = 512MB",
        "max_worker_processes = $([math]::Max(8, $par))",
        "max_parallel_workers = $par",
        "max_wal_size = 4GB",
        "checkpoint_completion_target = 0.9"
    ) -join "`r`n"

    $tunePath = Join-Path $PgData 'pulse_tune.conf'
    $old = if (Test-Path $tunePath) { Get-Content $tunePath -Raw } else { '' }
    $mainConf = Join-Path $PgData 'postgresql.conf'
    $hasInclude = Select-String -Path $mainConf -Pattern "^\s*include_if_exists\s*=\s*'pulse_tune.conf'" -Quiet

    if (($old.Trim() -eq $conf.Trim()) -and $hasInclude) {
        Say "pulse_tune.conf unchanged; no restart."
        Save; exit 0
    }

    if (-not $hasInclude) {
        Copy-Item $mainConf "$mainConf.bak_before_pulse_tune" -Force
        Add-Content -Path $mainConf -Encoding ascii -Value "`r`n# 23-Dec-2026: memory settings sized by deploy\pg-tune.ps1 (last, so they win over the lines above)`r`ninclude_if_exists = 'pulse_tune.conf'"
        Say "include added to postgresql.conf (backup postgresql.conf.bak_before_pulse_tune)"
    }
    if ($old) { Copy-Item $tunePath "$tunePath.previous" -Force }
    Set-Content -Path $tunePath -Value $conf -Encoding ascii
    Say "pulse_tune.conf written:`r`n$conf"

    Restart-Pg
    if (Wait-Pg 90) {
        Say "V2PulseDB restarted on the new settings."
    } else {
        Say "V2PulseDB did not answer within 90 s - rolling back."
        Move-Item $tunePath "$tunePath.failed" -Force
        if (Test-Path "$tunePath.previous") { Copy-Item "$tunePath.previous" $tunePath -Force }
        Restart-Pg
        if (Wait-Pg 90) { Say "rolled back; V2PulseDB is up on the previous settings." }
        else { Say "V2PulseDB still not answering after rollback - check the server." }
    }
} catch {
    Say "error: $($_.Exception.Message)"
    # never leave the database stopped
    try { if ((Get-Service $Service).Status -ne 'Running') { Start-Service $Service } } catch { Say "start failed: $($_.Exception.Message)" }
}
Save
exit 0
