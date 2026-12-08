# Runs ON THE SERVER every 5 minutes (scheduled task V2Pulse_FrontendHeal, SYSTEM). If a front-end build was deployed that does not carry the grid
# changes (scroll + fixed header, HL link, hidden _link column), it re-applies them with patch_frontend_grid.ps1. If everything is already in
# place it does nothing (no backup folders, no writes). Result lines go to logs\frontend_heal.log.
$ErrorActionPreference = 'Stop'
$root   = 'C:\nikhil-project\v2pulse'
$static = "$root\pulse\static"
$here   = Split-Path -Parent $MyInvocation.MyCommand.Path
$log    = "$root\logs\frontend_heal.log"
function Log($m) { "$(Get-Date -Format 's') $m" | Add-Content $log }
try {
    $html = [IO.File]::ReadAllText("$static\index.html")
    $entry = [regex]::Match($html, 'assets/(index-[A-Za-z0-9_-]+\.js)')
    if (-not $entry.Success) { Log 'index.html: entry script not found, skipped'; return }
    $lib = [regex]::Match([IO.File]::ReadAllText("$static\assets\$($entry.Groups[1].Value)"), 'Library-[A-Za-z0-9_-]+\.js')
    if (-not $lib.Success) { Log 'entry script: Library chunk not found, skipped'; return }
    $cssOk = ($html -match 'pulse-grid\.css') -and ($html -match 'pulse-freeze\.js')
    $jsOk  = [IO.File]::ReadAllText("$static\assets\$($lib.Value)").Contains('a._link')
    if ($cssOk -and $jsOk) { return }
    Log "front end lost the grid changes (css linked: $cssOk, $($lib.Value) patched: $jsOk): re-applying"
    $out = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$here\patch_frontend_grid.ps1" -StaticRoot $static -BackupRoot "$root\deploy" 2>&1 | Out-String
    Log ("patch result: " + $out.Trim().Replace("`r`n", ' | '))
} catch {
    Log ("FAILED: " + $_.Exception.Message)
}
