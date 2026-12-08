# shared_wh_env.ps1 -Mode on|off
# Switches V2Pulse between PULSE_WH/AKS_WH_XS (off) and SHARED_XS_WH (on) by editing two lines of env.bat.
# Touches nothing else in env.bat; keeps every other line and its line ending exactly as it is.
# Prepared 2026-11-06 for the Saturday 07-Nov change. Called by switch_to_shared_wh.bat / rollback_shared_wh.bat.
param(
    [Parameter(Mandatory = $true)][ValidateSet('on', 'off')][string]$Mode,
    [string]$EnvFile = 'C:\nikhil-project\v2pulse\env.bat'
)
$ErrorActionPreference = 'Stop'
$backup = $EnvFile + '.bak_before_shared_wh_20261107'

$text = [IO.File]::ReadAllText($EnvFile)
$nl = if ($text -match "`r`n") { "`r`n" } else { "`n" }

if ($Mode -eq 'on') {
    if (-not (Test-Path $backup)) { Copy-Item $EnvFile $backup; Write-Host "Backup written: $backup" }
    else { Write-Host "Backup already exists (kept as is): $backup" }
    if ($text -notmatch '(?m)^set PULSE_SF_WAREHOUSE=') { throw 'PULSE_SF_WAREHOUSE line not found in env.bat - stopping, nothing changed.' }
    $text = [regex]::Replace($text, '(?m)^set PULSE_SF_WAREHOUSE=[^\r\n]*', 'set PULSE_SF_WAREHOUSE=SHARED_XS_WH')
    if ($text -match '(?m)^set PULSE_MIS_READ_WAREHOUSE=') {
        $text = [regex]::Replace($text, '(?m)^set PULSE_MIS_READ_WAREHOUSE=[^\r\n]*', 'set PULSE_MIS_READ_WAREHOUSE=SHARED_XS_WH')
    } else {
        if (-not $text.EndsWith("`n")) { $text += $nl }
        $text += "set PULSE_MIS_READ_WAREHOUSE=SHARED_XS_WH$nl"
    }
} else {
    $text = [regex]::Replace($text, '(?m)^set PULSE_SF_WAREHOUSE=[^\r\n]*', 'set PULSE_SF_WAREHOUSE=PULSE_WH')
    $text = [regex]::Replace($text, '(?m)^set PULSE_MIS_READ_WAREHOUSE=[^\r\n]*(\r?\n)?', '')
}
[IO.File]::WriteAllText($EnvFile, $text, [Text.Encoding]::ASCII)

Write-Host ''
Write-Host 'Warehouse lines in env.bat now:'
Select-String -Path $EnvFile -Pattern 'WAREHOUSE=' | ForEach-Object { Write-Host ('   ' + $_.Line) }
